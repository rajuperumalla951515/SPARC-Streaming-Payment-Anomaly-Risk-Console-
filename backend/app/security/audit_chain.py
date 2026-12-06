import hashlib
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditLog


async def append_audit(
    session: AsyncSession,
    alert_id: uuid.UUID | None,
    action: str,
    actor: str = "sparc-stream-worker",
) -> AuditLog:
    # Serialize writers using a transaction-scoped PostgreSQL advisory lock.
    await session.execute(text("SELECT pg_advisory_xact_lock(86124001)"))
    previous = await session.scalar(select(AuditLog).order_by(AuditLog.id.desc()).limit(1))
    previous_hash = previous.entry_hash if previous else "0" * 64
    timestamp = datetime.now(timezone.utc)
    material = f"{previous_hash}|{alert_id or ''}|{action}|{actor}|{timestamp.isoformat()}"
    entry = AuditLog(
        alert_id=alert_id,
        action=action,
        actor=actor,
        timestamp=timestamp,
        prev_hash=previous_hash,
        entry_hash=hashlib.sha256(material.encode()).hexdigest(),
    )
    session.add(entry)
    await session.flush()
    return entry


async def verify_audit_chain(session: AsyncSession) -> dict[str, int | bool]:
    records = (await session.scalars(select(AuditLog).order_by(AuditLog.id))).all()
    previous_hash = "0" * 64
    for record in records:
        material = (
            f"{previous_hash}|{record.alert_id or ''}|{record.action}|{record.actor}|"
            f"{record.timestamp.isoformat()}"
        )
        expected = hashlib.sha256(material.encode()).hexdigest()
        if record.prev_hash != previous_hash or record.entry_hash != expected:
            return {"valid": False, "verified_records": 0}
        previous_hash = record.entry_hash
    return {"valid": True, "verified_records": len(records)}
