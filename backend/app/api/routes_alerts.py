import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_session, redis_client
from app.db.models import FraudAlert, UserProfile
from app.security.audit_chain import append_audit

router = APIRouter()


class Resolution(BaseModel):
    action: Literal["CONFIRM_FRAUD_FREEZE", "MARK_FALSE_POSITIVE"]
    actor: str = Field(default="analyst", min_length=1, max_length=120)


@router.get("/alerts")
async def list_alerts(
    status_filter: str | None = None,
    limit: int = 100,
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    query = select(FraudAlert).order_by(FraudAlert.created_at.desc()).limit(min(max(limit, 1), 500))
    if status_filter:
        query = query.where(FraudAlert.status == status_filter.upper())
    alerts = (await session.scalars(query)).all()
    return [{
        "id": str(a.id), "txn_id": a.txn_id, "created_at": a.created_at.isoformat(),
        "sender_masked": a.sender_masked, "receiver_masked": a.receiver_masked,
        "amount": float(a.amount), "verdict": a.verdict, "risk_score": a.risk_score,
        "reason_codes": a.reason_codes, "features": a.features, "status": a.status,
    } for a in alerts]


@router.patch("/alerts/{alert_id}/resolve")
async def resolve_alert(
    alert_id: uuid.UUID,
    body: Resolution,
    session: AsyncSession = Depends(get_session),
) -> dict:
    async with session.begin():
        alert = await session.get(FraudAlert, alert_id)
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        alert.status = "CONFIRMED_FRAUD" if body.action == "CONFIRM_FRAUD_FREEZE" else "FALSE_POSITIVE"
        alert.action_by = body.actor
        if body.action == "CONFIRM_FRAUD_FREEZE":
            if not alert.sender_vpa_hash:
                raise HTTPException(status_code=409, detail="This legacy alert has no sender hash to freeze")
            profile = await session.scalar(
                select(UserProfile).where(UserProfile.vpa_hash == alert.sender_vpa_hash)
            )
            if profile:
                profile.is_frozen = True
            else:
                session.add(UserProfile(
                    vpa_hash=alert.sender_vpa_hash,
                    masked_vpa=alert.sender_masked,
                    is_frozen=True,
                ))
        await append_audit(session, alert.id, body.action, body.actor)
    if body.action == "CONFIRM_FRAUD_FREEZE":
        await redis_client.set(f"sparc:frozen:{alert.sender_vpa_hash}", "1")
    return {"id": str(alert_id), "status": alert.status}
