import asyncio
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app.simulator.traffic_gen import generate_traffic

router = APIRouter()
SCENARIOS = {"impossible_travel", "mule_ring", "smurfing_burst", "dirty_etl_storm"}


def event(sender: str, receiver: str, amount: float, device: str, lat: float = 17.385, lon: float = 78.4867,
          timestamp: str | None = None) -> dict[str, Any]:
    return {
        "txn_id": str(uuid.uuid4()),
        "sender_vpa": sender,
        "receiver_vpa": receiver,
        "amount": amount,
        "currency": "INR",
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
        "device_id": device,
        "latitude": lat,
        "longitude": lon,
        "merchant_category": "P2P",
    }


@router.post("/simulate/{scenario}")
async def simulate(scenario: str, request: Request) -> dict[str, Any]:
    if scenario not in SCENARIOS:
        raise HTTPException(status_code=404, detail=f"Unknown scenario. Choose one of {sorted(SCENARIOS)}")
    events: list[dict[str, Any]] = []
    now = time.time()
    if scenario == "impossible_travel":
        sender = "travel.demo@okicici"
        events = [
            event(sender, "cafe.demo@okaxis", 120, "hyderabad-device", timestamp=str(now - 240)),
            event(sender, "mule.demo@okaxis", 49000, "new-jamtara-device", 23.96, 86.80),
        ]
    elif scenario == "mule_ring":
        events = [
            event(f"funnel{i}@okicici", "newmule.demo@okaxis", 18000, f"device-{i}")
            for i in range(12)
        ]
    elif scenario == "smurfing_burst":
        events = [
            event("smurf.demo@okicici", f"target{i}@okaxis", 49500, "smurf-device", timestamp=str(now + i * 0.1))
            for i in range(4)
        ]
    else:
        events = []
        for i in range(60):
            payload = event("dirty.demo@okicici", "dirty.merchant@okaxis", 220 + i, "dirty-device")
            payload["txn_id"] = f"dirty-storm-{i - 40}" if i >= 40 else f"dirty-storm-{i}"
            if i % 4 == 0:
                payload["timestamp"] = "2024-01-03 14:25:99+05:30"
            if i % 5 == 0:
                payload.pop("merchant_category")
            events.append(payload)

    accepted = 0
    for payload in events:
        try:
            await request.app.state.producer.publish(payload)
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Failed to publish simulation events") from exc
        accepted += 1
    return {"scenario": scenario, "accepted": accepted}


@router.post("/simulate/traffic/{action}")
async def toggle_traffic(action: str, request: Request) -> dict[str, str]:
    if action == "start":
        task = getattr(request.app.state, "traffic_task", None)
        if task and not task.done():
            return {"status": "already_running"}
        stop = asyncio.Event()
        request.app.state.traffic_stop = stop
        request.app.state.traffic_task = asyncio.create_task(
            generate_traffic(request.app.state.producer.publish, stop),
            name="sparc-synthetic-traffic",
        )
        return {"status": "started"}
    if action == "stop":
        stop = getattr(request.app.state, "traffic_stop", None)
        task = getattr(request.app.state, "traffic_task", None)
        if stop:
            stop.set()
        if task:
            await task
        return {"status": "stopped"}
    raise HTTPException(status_code=404, detail="Traffic action must be start or stop")
