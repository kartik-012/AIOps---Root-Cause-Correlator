"""Local disposable PostgreSQL replication drill. Never accepts network targets."""
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
import json
import time

from check_release import docker, isolated_database
from verify_failover import cleanup, sql, standby, wait_for


def now():
    return datetime.now(timezone.utc).isoformat()


def signature(host):
    # Reconcile every row in sequence, plus its generated key and current value.
    return sql(host, """SELECT count(*),count(DISTINCT op),max(seq),
      md5(string_agg(seq::text || ':' || op || ':' || md5(data),',' ORDER BY seq))
      FROM continuity_lab""")


def exercise(run):
    with isolated_database() as (_, primary, _, _), ExitStack() as stack:
        assert primary.startswith("aiops-check-") and primary.endswith("-pg")
        follower = primary[:-3] + "-standby"
        stack.callback(cleanup, follower)
        standby(primary[:-3], primary, follower)
        sql(primary, """CREATE TABLE continuity_lab(
          seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, op text UNIQUE, data text NOT NULL)""")
        # 2304 x 16 KiB of synthetic values. Check logical size, independent of compression.
        sql(primary, """INSERT INTO continuity_lab(op,data)
          SELECT 'seed-'||i,repeat(md5(i::text),512) FROM generate_series(1,2304) i""")
        size = int(sql(primary, "SELECT sum(octet_length(data)) FROM continuity_lab"))
        assert size > 32 * 1024 * 1024
        # Acknowledged, individually committed writes with duplicate submissions.
        started = now()
        write_start = time.perf_counter()
        commands = []
        for i in range(128):
            statement = f"""INSERT INTO continuity_lab(op,data) VALUES ('run-{i}','change-{i}')
              ON CONFLICT(op) DO NOTHING RETURNING seq;"""
            commands.append(statement)
            if i % 4 == 0:
                commands.append(statement)
        commands.extend(["UPDATE continuity_lab SET data='amended' WHERE op='seed-11';",
                         "DELETE FROM continuity_lab WHERE op='seed-17';"])
        receipts = sql(primary, "\n".join(commands)).splitlines()
        elapsed = time.perf_counter() - write_start
        assert len(set(receipts)) == len(receipts) == 128
        expected = signature(primary)
        assert signature(follower) == expected
        # Fence the old writer by removing this disposable container before promotion.
        stopped = now()
        start = time.perf_counter()
        docker("kill", primary)
        wait_for(lambda: primary not in docker("ps", "-a", "--format", "{{.Names}}").splitlines(),
                 "fixture removal")
        assert sql(follower, "SELECT pg_is_in_recovery()") == "t"
        assert sql(follower, "SELECT pg_promote(true,20)") == "t"
        key = int(sql(follower, """INSERT INTO continuity_lab(op,data) VALUES('promoted','ok')
                                   RETURNING seq"""))
        ready = now()
        duration = time.perf_counter() - start
        assert key > max(map(int, receipts))
        assert sql(follower, "SELECT count(*) FROM continuity_lab WHERE op LIKE 'run-%'") == "128"
        sql(follower, "DELETE FROM continuity_lab WHERE op='promoted'")
        assert signature(follower) == expected
        return dict(run=run, logical_bytes=size, stream_start=started, writes_seconds=round(elapsed,3),
                    attempts=160, acknowledged=128, duplicate_submissions=32,
                    primary_stop=stopped, first_confirmed_write=ready, seconds_to_write=round(duration,3),
                    missing_acknowledged=0, duplicate_rows=0, reconciled=True)


if __name__ == "__main__":
    results = []
    for n in range(3):
        results.append(exercise(n+1))
        print(json.dumps(results[-1]), flush=True)
    report = dict(scope="Disposable Docker, PostgreSQL synchronous TLS physical streaming. "
                        "Prewarmed standby, forced primary removal, scripted promotion. "
                        "Synthetic writes stop before removal. Excludes app routing and cloud recovery.",
                  runs=results)
    Path(__file__).resolve().parents[1].joinpath("docs","recovery-objectives.json").write_text(
        json.dumps(report, indent=2)+"\n", encoding="utf8")
