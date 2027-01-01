"""Base Kafka consumer."""

import abc
import json
import logging
import asyncio
from typing import List
from aiokafka import AIOKafkaConsumer

from .config import KafkaConfig, get_kafka_config

logger = logging.getLogger(__name__)

class BaseKafkaConsumer(abc.ABC):
    """Abstract base class for Kafka consumers."""
    
    def __init__(self, topics: List[str], group_id: str, config: KafkaConfig = None):
        self.topics = topics
        self.group_id = group_id
        self.config = config or get_kafka_config()
        self.consumer = None
        self._running = False
        self._task = None
        self.processed = 0
        self.skipped = 0

    @property
    def running(self):
        return self._running and self._task is not None and not self._task.done()
        
    async def start(self):
        """Start the consumer and begin listening to topics."""
        try:
            self.consumer = AIOKafkaConsumer(
                *self.topics,
                bootstrap_servers=self.config.BOOTSTRAP_SERVERS,
                group_id=self.group_id,
                value_deserializer=lambda m: json.loads(m.decode('utf-8')),
                auto_offset_reset="earliest"
            )
            await self.consumer.start()
            self._running = True
            logger.info(f"Kafka Consumer {self.__class__.__name__} started for topics {self.topics}")
            self._task = asyncio.create_task(self._consume_loop())
        except Exception as e:
            logger.error(f"Failed to start consumer {self.__class__.__name__}: {e}")
            self.consumer = None
            
    async def stop(self):
        """Stop the consumer and clean up background task and client state."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            finally:
                self._task = None
        if self.consumer:
            try:
                await self.consumer.stop()
                logger.info(f"Kafka Consumer {self.__class__.__name__} stopped.")
            finally:
                self.consumer = None
            
    async def _consume_loop(self):
        """Internal loop to consume messages."""
        try:
            async for msg in self.consumer:
                if not self._running:
                    break
                claim = None
                try:
                    from app.config import get_settings
                    key = None
                    if get_settings().KAFKA_JOURNAL:
                        from .journal import completed, mark_completed
                        headers = dict(msg.headers or [])
                        key = int(headers["record"])
                        if get_settings().REPLICA_MODE and not headers.get("restored-handled"):
                            from .journal import acquire
                            claim = await asyncio.to_thread(acquire, key)
                        if headers.get("restored-handled") or await asyncio.to_thread(completed, key, msg.topic):
                            self.skipped += 1
                            continue
                    if await self.handle_message(msg.topic, msg.value) is not False:
                        if key is not None:
                            await asyncio.to_thread(mark_completed, key, msg.topic)
                        self.processed += 1
                except Exception as e:
                    logger.error(f"Error handling message from {msg.topic} in {self.__class__.__name__}: {e}")
                finally:
                    if claim is not None:
                        await asyncio.to_thread(claim.close)
        except Exception as e:
            logger.error(f"Consumer loop error in {self.__class__.__name__}: {e}")
        finally:
            self._running = False

    @abc.abstractmethod
    async def handle_message(self, topic: str, value: dict):
        """Handle an incoming message."""
        pass
