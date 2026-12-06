import asyncio
import json
import logging
import time
import uuid
from decimal import Decimal
from typing import Any, Awaitable, Callable

from aiokafka import AIOKafkaConsumer, TopicPartition
from pydantic import ValidationError
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy import select

from app.config import settings
from app.db.database import SessionLocal, redis_client
from app.db.models import FraudAlert, Transaction
from app.pipeline.cleaner import clean_event
from app.pipeline.feature_eng import calculate_features
from app.pipeline.graph_engine import graph_engine
from app.pipeline.ml_scorer import ml_scorer
from app.pipeline.rules_engine import evaluate_rules
from app.security.audit_chain import append_audit
from app.stream.producer import producer

logger = logging.getLogger(__name__)
AlertCallback = Callable[[dict[str, Any]], Awaitable[None]]


def _verdict(score: int) -> str:
    if score >= settings.block_threshold:
        return "BLOCK"
    if score >= settings.step_up_threshold:
        return "STEP_UP_AUTH"
    return "ALLOW"


async def process_event(raw: dict[str, Any], alert_callback: AlertCallback) -> dict[str, Any] | None:
    started = time.perf_counter()
    event = await clean_event(raw, redis_client)
    if event is None:
        return None

    features = await calculate_features(event, redis_client)
    event["receiver_age_days"] = features["receiver_age_days"]
    graph = graph_engine.evaluate(event, features["event_epoch"])
    rules = evaluate_rules(event, features, graph)
    frozen = bool(await redis_client.get(f"sparc:frozen:{event['sender_vpa_hash']}"))
    if frozen:
        rules["reason_codes"].append("FROZEN_ACCOUNT")
        rules["rule_score"] = 100
    ml_score, contributors = ml_scorer.score({**features, "amount": event["amount"]})
    score = min(100, int(0.50 * rules["rule_score"] + 0.30 * ml_score + 0.20 * graph["graph_score"]))
    verdict = "BLOCK" if frozen else _verdict(score)
    feature_snapshot = {
        **features,
        **graph,
        "account_frozen": frozen,
        "ml_score": ml_score,
        "ml_contributors": contributors,
        "rule_score": rules["rule_score"],
        "scoring_latency_ms": round((time.perf_counter() - started) * 1000, 2),
    }

    alert_data: dict[str, Any] | None = None
    async with SessionLocal() as session:
        async with session.begin():
            statement = insert(Transaction).values(
                txn_id=event["txn_id"],
                event_time=event["event_time"],
                sender_vpa_hash=event["sender_vpa_hash"],
                receiver_vpa_hash=event["receiver_vpa_hash"],
                sender_masked=event["sender_masked"],
                receiver_masked=event["receiver_masked"],
                amount=Decimal(str(event["amount"])),
                currency=event["currency"],
                device_id=event.get("device_id"),
                latitude=event.get("latitude"),
                longitude=event.get("longitude"),
                merchant_category=event["merchant_category"],
                verdict=verdict,
                risk_score=score,
                feature_json=feature_snapshot,
            ).on_conflict_do_nothing(index_elements=["txn_id", "event_time"])
            await session.execute(statement)

            if verdict != "ALLOW":
                alert_id = uuid.uuid4()
                reasons = rules["reason_codes"] or ["ML_ANOMALY"]
                created_alert_id = await session.scalar(
                    insert(FraudAlert).values(
                        id=alert_id,
                        txn_id=event["txn_id"],
                        sender_vpa_hash=event["sender_vpa_hash"],
                        sender_masked=event["sender_masked"],
                        receiver_masked=event["receiver_masked"],
                        amount=Decimal(str(event["amount"])),
                        verdict=verdict,
                        risk_score=score,
                        reason_codes=reasons,
                        features=feature_snapshot,
                    ).on_conflict_do_nothing(index_elements=["txn_id"]).returning(FraudAlert.id)
                )
                alert = await session.get(FraudAlert, created_alert_id) if created_alert_id else await session.scalar(
                    select(FraudAlert).where(FraudAlert.txn_id == event["txn_id"])
                )
                if alert is None:
                    raise RuntimeError("Alert insert conflicted but existing alert was not found")
                if created_alert_id:
                    await append_audit(session, alert.id, "ALERT_CREATED")
                alert_data = {
                    "id": str(alert.id),
                    "txn_id": event["txn_id"],
                    "created_at": alert.created_at.isoformat() if alert.created_at else event["event_time"].isoformat(),
                    "sender_masked": alert.sender_masked,
                    "receiver_masked": alert.receiver_masked,
                    "amount": float(alert.amount),
                    "verdict": alert.verdict,
                    "risk_score": alert.risk_score,
                    "reason_codes": alert.reason_codes,
                    "features": alert.features,
                    "status": alert.status,
                }

    if alert_data:
        await producer.publish_alert(alert_data)
        await alert_callback(alert_data)
    scoring_latency = round((time.perf_counter() - started) * 1000, 2)
    await redis_client.incr("sparc:metrics:processed")
    metrics_pipe = redis_client.pipeline()
    metrics_pipe.set("sparc:metrics:last_latency_ms", scoring_latency)
    metrics_pipe.lpush("sparc:metrics:latencies", scoring_latency)
    metrics_pipe.ltrim("sparc:metrics:latencies", 0, 999)
    await metrics_pipe.execute()
    return alert_data


async def consume_forever(alert_callback: AlertCallback) -> None:
    consumer = AIOKafkaConsumer(
        settings.raw_topic,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id="sparc-risk-workers",
        enable_auto_commit=False,
        auto_offset_reset="earliest",
        value_deserializer=lambda value: json.loads(value.decode()),
        max_poll_records=200,
    )
    await consumer.start()
    try:
        async for message in consumer:
            try:
                await process_event(message.value, alert_callback)
                await consumer.commit()
            except ValidationError as exc:
                logger.warning("Dropping invalid transaction payload (%d validation errors)", len(exc.errors()))
                await redis_client.incr("sparc:metrics:invalid_events")
                await consumer.commit()
            except Exception:
                logger.exception("Failed processing transaction event; offset will be retried")
                await redis_client.delete(f"sparc:dedup:{message.value.get('txn_id', '')}")
                consumer.seek(TopicPartition(message.topic, message.partition), message.offset)
                await asyncio.sleep(0.5)
    finally:
        await consumer.stop()
