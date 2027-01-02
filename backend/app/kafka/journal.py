"""Write-ahead record history for a single, replaceable loopback broker."""
import asyncio
import json
import logging
from sqlalchemy import text

from app.dependencies import get_session_factory
from .config import get_kafka_config

log = logging.getLogger(__name__)
LIMIT = 1500
BYTE_LIMIT = 8 * 1024 * 1024
config = get_kafka_config()
TRACKED = [config.TOPIC_TELEMETRY, config.TOPIC_AUDIT_EVENTS]


def query(statement, **values):
    with get_session_factory()() as db, db.begin():
        result = db.execute(text(statement), values)
        return result.mappings().all() if result.returns_rows else []


def append(topic, value):
    with get_session_factory()() as db, db.begin():
        db.execute(text("SELECT pg_advisory_xact_lock(9850017)"))
        # Only evict fully acknowledged records. Backpressure protects the free database.
        db.execute(text("""
            DELETE FROM kafka_records WHERE id IN (
              SELECT id FROM (
                SELECT id, topic, published_at, handled_at, created_at,
                  row_number() OVER (ORDER BY id DESC) AS n,
                  sum(octet_length(payload::text)) OVER (ORDER BY id DESC) AS bytes
                FROM kafka_records
              ) r WHERE (n >= :limit OR bytes > :cap OR created_at < now() - interval '7 days')
                AND published_at IS NOT NULL AND (topic <> ALL(:tracked) OR handled_at IS NOT NULL)
            )"""), dict(limit=LIMIT, cap=BYTE_LIMIT-65536, tracked=TRACKED))
        count, size = db.execute(text(
            "SELECT count(*),coalesce(sum(octet_length(payload::text)),0) FROM kafka_records")).one()
        if count >= LIMIT or size > BYTE_LIMIT-65536:
            raise RuntimeError("Kafka backlog at capacity")
        return db.scalar(text("""INSERT INTO kafka_records(topic,payload)
            VALUES (:topic,CAST(:value AS jsonb)) RETURNING id"""),
            dict(topic=topic, value=json.dumps(value, allow_nan=False)))


class Journal:
    def __init__(self, producer):
        self.producer = producer
        self.lock = asyncio.Lock()
        self.restored = 0

    async def send(self, key, topic, value, handled=False):
        headers = [("record", str(key).encode())]
        if handled:
            headers.append(("restored-handled", b"1"))
        await self.producer.send_and_wait(topic, value, headers=headers)

    async def publish(self, topic, value):
        async with self.lock:
            key = await asyncio.to_thread(append, topic, value)
            await self.send(key, topic, value)
            await asyncio.to_thread(query, "UPDATE kafka_records SET published_at=now() WHERE id=:id", id=key)
            return key

    async def restore(self):
        # Run once, before accepting requests. Retain order within each topic.
        async with self.lock:
            rows = await asyncio.to_thread(query,
                "SELECT id, topic, payload, published_at, handled_at FROM kafka_records ORDER BY id")
            pending = []
            for row in rows:
                await self.send(row["id"], row["topic"], row["payload"], bool(row["handled_at"]))
                self.restored += 1
                if row["published_at"] is None:
                    pending.append(row["id"])
            if pending:
                await asyncio.to_thread(query,
                    "UPDATE kafka_records SET published_at=now() WHERE id=ANY(:ids)", ids=pending)
            log.info("Restored %s records to the replacement broker", self.restored)


def stats():
    row = dict(query("""
        SELECT count(*) AS retained, count(*) FILTER (WHERE published_at IS NULL) AS pending,
            count(*) FILTER (WHERE handled_at IS NOT NULL) AS handled, max(id) AS last_record,
            coalesce(sum(octet_length(payload::text)),0) AS used_bytes,
            count(*) FILTER (WHERE topic=ANY(:tracked) AND handled_at IS NULL) AS awaiting_consumer,
            count(*) FILTER (WHERE topic=:dlq) AS dead_letters,
            max(id) FILTER (WHERE topic=:dlq) AS latest_dead_letter,
            greatest(0,extract(epoch FROM now()-min(created_at)
                FILTER (WHERE topic=ANY(:tracked) AND handled_at IS NULL)))::bigint AS oldest_seconds
        FROM kafka_records""", tracked=TRACKED, dlq=config.TOPIC_TELEMETRY_DLQ)[0])
    row.update(record_limit=LIMIT, byte_limit=BYTE_LIMIT,
               pressure=max(row["retained"] / LIMIT, row["used_bytes"] / BYTE_LIMIT) >= .8)
    return row


def acquire(key):
    """Serialize duplicate deliveries from two local brokers on the active database."""
    db = get_session_factory()()
    try:
        db.execute(text("SELECT pg_advisory_xact_lock(:record)"), {"record": -int(key)})
        return db
    except Exception:
        db.close()
        raise


def completed(key, topic):
    rows = query("SELECT handled_at FROM kafka_records WHERE id=:key AND topic=:topic", key=key, topic=topic)
    return not rows or rows[0]["handled_at"] is not None


def mark_completed(key, topic):
    query("UPDATE kafka_records SET handled_at=now() WHERE id=:key AND topic=:topic", key=key, topic=topic)
