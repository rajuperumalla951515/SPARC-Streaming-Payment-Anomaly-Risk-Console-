import hashlib
import logging
import re
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import polars as pl
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.config import settings

logger = logging.getLogger(__name__)


class PaymentEvent(BaseModel):
    model_config = ConfigDict(extra="ignore")

    txn_id: str = Field(min_length=1, max_length=128)
    sender_vpa: str = Field(min_length=3, max_length=160)
    receiver_vpa: str = Field(min_length=3, max_length=160)
    amount: float = Field(ge=0, le=100_000_000)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    timestamp: str | int | float
    device_id: str | None = Field(default=None, max_length=160)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    merchant_category: str | None = Field(default=None, max_length=80)

    @field_validator("sender_vpa", "receiver_vpa")
    @classmethod
    def normalize_vpa(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not re.fullmatch(r"[a-z0-9._-]{1,100}@[a-z0-9.-]{2,50}", normalized):
            raise ValueError("VPA format is invalid")
        return normalized

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        normalized = value.upper()
        if normalized != "INR":
            raise ValueError("Only INR transactions are currently supported")
        return normalized

    @field_validator("amount")
    @classmethod
    def validate_paise_precision(cls, value: float) -> float:
        if Decimal(str(value)) != Decimal(str(value)).quantize(Decimal("0.01")):
            raise ValueError("Amount cannot have precision smaller than one paise")
        return value


def parse_event_time(value: str | int | float) -> datetime:
    if isinstance(value, (int, float)):
        epoch = float(value)
        if epoch > 10_000_000_000:
            epoch /= 1000
        return datetime.fromtimestamp(epoch, tz=timezone.utc)
    text = value.strip()
    try:
        epoch = float(text)
        return parse_event_time(epoch)
    except ValueError:
        pass
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _hash_vpa(value: str) -> str:
    return hashlib.sha256(f"{settings.vpa_hash_salt}|{value}".encode()).hexdigest()


def mask_vpa(value: str) -> str:
    local, domain = value.split("@", 1)
    return f"{local[:3]}***@{domain}"


async def clean_event(raw: dict[str, Any], redis: Any) -> dict[str, Any] | None:
    event = PaymentEvent.model_validate(raw)
    accepted = await redis.set(f"sparc:dedup:{event.txn_id}", "1", nx=True, ex=86400)
    if not accepted:
        await redis.incr("sparc:metrics:duplicates_dropped")
        return None

    # Keep Polars in the normalization path so batches share schema/type enforcement.
    frame = pl.DataFrame([{
        "txn_id": event.txn_id,
        "amount": event.amount,
        "currency": event.currency,
        "merchant_category": event.merchant_category or "P2P_UNCLASSIFIED",
    }]).with_columns(
        pl.col("amount").cast(pl.Float64),
        pl.col("merchant_category").fill_null("P2P_UNCLASSIFIED").cast(pl.Utf8),
    )
    normalized = frame.row(0, named=True)
    try:
        event_time = parse_event_time(event.timestamp)
        timestamp_repaired = False
    except (ValueError, OverflowError, OSError):
        logger.warning("Invalid event timestamp normalized to ingestion time: txn_id=%s", event.txn_id)
        event_time = datetime.now(timezone.utc)
        timestamp_repaired = True
        await redis.incr("sparc:metrics:timestamps_repaired")
    return {
        **event.model_dump(),
        **normalized,
        "event_time": event_time,
        "timestamp_repaired": timestamp_repaired,
        "sender_vpa_hash": _hash_vpa(event.sender_vpa),
        "receiver_vpa_hash": _hash_vpa(event.receiver_vpa),
        "device_id": _hash_vpa(event.device_id) if event.device_id else None,
        "sender_masked": mask_vpa(event.sender_vpa),
        "receiver_masked": mask_vpa(event.receiver_vpa),
        "merchant_category": normalized["merchant_category"],
    }
