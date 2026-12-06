import json
from typing import Any

from aiokafka import AIOKafkaProducer

from app.config import settings


class EventProducer:
    def __init__(self) -> None:
        self.client: AIOKafkaProducer | None = None

    async def start(self) -> None:
        self.client = AIOKafkaProducer(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            value_serializer=lambda value: json.dumps(value, separators=(",", ":")).encode(),
            acks="all",
            enable_idempotence=True,
        )
        await self.client.start()

    async def stop(self) -> None:
        if self.client:
            await self.client.stop()
            self.client = None

    async def publish(self, event: dict[str, Any]) -> None:
        if not self.client:
            raise RuntimeError("Redpanda producer is not started")
        await self.client.send_and_wait(settings.raw_topic, event, key=str(event["txn_id"]).encode())

    async def publish_alert(self, alert: dict[str, Any]) -> None:
        if not self.client:
            raise RuntimeError("Redpanda producer is not started")
        await self.client.send_and_wait(settings.alert_topic, alert, key=str(alert["id"]).encode())


producer = EventProducer()
