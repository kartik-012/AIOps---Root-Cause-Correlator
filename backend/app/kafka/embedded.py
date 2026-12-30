"""Single-node Kafka for disposable interview data only."""
import asyncio
import os
from pathlib import Path
import tempfile
import uuid
import base64
from contextlib import asynccontextmanager

BINARY = "/opt/kafka/kafka.Kafka"
PROPERTIES = """process.roles=broker,controller
node.id=1
controller.quorum.voters=1@127.0.0.1:9093
listeners=PLAINTEXT://127.0.0.1:9092,CONTROLLER://127.0.0.1:9093
advertised.listeners=PLAINTEXT://127.0.0.1:9092
inter.broker.listener.name=PLAINTEXT
controller.listener.names=CONTROLLER
listener.security.protocol.map=CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT
num.network.threads=1
num.io.threads=2
num.partitions=1
num.recovery.threads.per.data.dir=1
offsets.topic.num.partitions=1
offsets.topic.replication.factor=1
transaction.state.log.replication.factor=1
transaction.state.log.min.isr=1
group.initial.rebalance.delay.ms=0
log.cleaner.dedupe.buffer.size=2097152
log.segment.bytes=1048576
log.retention.bytes=4194304
log.retention.minutes=15
log.retention.check.interval.ms=60000
socket.request.max.bytes=4194304
"""


@asynccontextmanager
async def broker():
    if os.getenv("KAFKA_BOOTSTRAP_SERVERS") != "127.0.0.1:9092":
        raise RuntimeError("Embedded Kafka requires the loopback broker")
    with tempfile.TemporaryDirectory(prefix="aiops-broker-") as tmp:
        root = Path(tmp)
        for folder in ("defaults", "mounted", "config"):
            (root / folder).mkdir()
        for file in Path("/opt/kafka").glob("*.yaml"):
            (root / "defaults" / file.name).write_bytes(file.read_bytes())
        (root / "defaults/server.properties").write_text(PROPERTIES + f"log.dirs={tmp}/logs\n")
        # Keep application credentials out of both subprocesses.
        env = {"PATH": "/usr/bin:/bin", "HOME": tmp,
               "CLUSTER_ID": base64.urlsafe_b64encode(uuid.uuid4().bytes).decode().rstrip("=")}
        setup = await asyncio.create_subprocess_exec(
            BINARY, "setup", "--default-configs-dir", str(root / "defaults"),
            "--mounted-configs-dir", str(root / "mounted"),
            "--final-configs-dir", str(root / "config"), "-Xmx80m", env=env, cwd=tmp)
        if await setup.wait():
            raise RuntimeError("Kafka storage initialization failed")
        process = await asyncio.create_subprocess_exec(
            BINARY, "start", "--config", str(root / "config/server.properties"),
            "-Xmx96m", f"-Dkafka.logs.dir={tmp}", env=env, cwd=tmp)
        try:
            for _ in range(480):
                if process.returncode is not None:
                    raise RuntimeError("Kafka exited during startup")
                try:
                    _, writer = await asyncio.open_connection("127.0.0.1", 9092)
                    writer.close()
                    await writer.wait_closed()
                    break
                except OSError:
                    await asyncio.sleep(.25)
            else:
                raise RuntimeError("Kafka startup timed out")
            yield process
        finally:
            if process.returncode is None:
                process.terminate()
                try:
                    await asyncio.wait_for(process.wait(), 8)
                except TimeoutError:
                    process.kill()
                    await process.wait()
