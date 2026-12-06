import asyncio
import random
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Awaitable

import logging

logger = logging.getLogger(__name__)


async def generate_traffic(publish: Callable[[dict[str, Any]], Awaitable[None]], stop: asyncio.Event) -> None:
    while not stop.is_set():
        cohort = random.random()
        suspicious = cohort < 0.04
        event = {
            "txn_id": str(uuid.uuid4()),
            "sender_vpa": f"user{random.randint(1, 200)}@okicici",
            "receiver_vpa": f"merchant{random.randint(1, 80)}@okaxis",
            "amount": 49500 if suspicious else round(random.uniform(20, 8000), 2),
            "currency": "INR",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "device_id": f"device-{random.randint(1, 240)}",
            "latitude": 23.96 if suspicious else random.uniform(8.0, 28.0),
            "longitude": 86.80 if suspicious else random.uniform(68.0, 97.0),
            "merchant_category": random.choice(["P2P", "GROCERY", "FOOD", "UTILITIES"]),
        }
        try:
            await publish(event)
            if 0.04 <= cohort < 0.06:
                await publish(event)
        except Exception:
            logger.exception("Synthetic traffic publishing failed")
        await asyncio.sleep(0.1)
