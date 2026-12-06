from typing import Any

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import TypeAdapter, ValidationError

from app.pipeline.cleaner import PaymentEvent

router = APIRouter()
event_adapter = TypeAdapter(PaymentEvent | list[PaymentEvent])


@router.post("/transactions/ingest", status_code=status.HTTP_202_ACCEPTED)
async def ingest(payload: Any, request: Request) -> dict[str, Any]:
    try:
        events = event_adapter.validate_python(payload)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc
    batch = events if isinstance(events, list) else [events]
    for event in batch:
        await request.app.state.producer.publish(event.model_dump(mode="json"))
    return {"accepted": len(batch), "topic": request.app.state.raw_topic}
