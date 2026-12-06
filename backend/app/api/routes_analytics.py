from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_session, redis_client
from app.db.models import FraudAlert, Transaction
from app.pipeline.graph_engine import graph_engine
from app.security.audit_chain import verify_audit_chain

router = APIRouter()


@router.get("/analytics/summary")
async def summary(session: AsyncSession = Depends(get_session)) -> dict:
    volume = await session.scalar(select(func.coalesce(func.sum(Transaction.amount), 0)))
    blocked = await session.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(Transaction.verdict == "BLOCK")
    )
    active = await session.scalar(select(func.count()).select_from(FraudAlert).where(FraudAlert.status == "OPEN"))
    processed = int(await redis_client.get("sparc:metrics:processed") or 0)
    duplicates = int(await redis_client.get("sparc:metrics:duplicates_dropped") or 0)
    samples = sorted(float(value) for value in await redis_client.lrange("sparc:metrics:latencies", 0, -1))
    latency = samples[min(len(samples) - 1, int((len(samples) - 1) * 0.99))] if samples else 0
    return {
        "gross_volume": float(volume or 0),
        "blocked_volume": float(blocked or 0),
        "active_alerts": int(active or 0),
        "processed": processed,
        "duplicates_dropped": duplicates,
        "p99_latency_ms": latency,
    }


@router.get("/analytics/hourly")
async def hourly(session: AsyncSession = Depends(get_session)) -> list[dict]:
    hour = func.date_trunc("hour", Transaction.event_time).label("hour")
    rows = (await session.execute(
        select(
            hour,
            func.count().label("transactions"),
            func.count().filter(Transaction.verdict != "ALLOW").label("alert_count"),
        )
        .where(Transaction.event_time >= func.now() - text("INTERVAL '24 hours'"))
        .group_by(hour).order_by(hour)
    )).all()
    return [{"hour": row.hour.isoformat(), "transactions": row.transactions, "alert_count": row.alert_count} for row in rows]


@router.get("/analytics/graph")
async def graph_summary() -> dict:
    hubs = sorted(graph_engine.graph.in_degree(), key=lambda item: item[1], reverse=True)[:10]
    return {"nodes": graph_engine.graph.number_of_nodes(), "edges": graph_engine.graph.number_of_edges(),
            "hubs": [{"entity": node[:12], "in_degree": degree} for node, degree in hubs]}


@router.get("/analytics/audit/verify")
async def verify_audit(session: AsyncSession = Depends(get_session)) -> dict:
    return await verify_audit_chain(session)
