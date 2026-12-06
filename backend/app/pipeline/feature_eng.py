import json
import math
import time
from typing import Any


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat, dlon = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(min(1.0, a)))


async def calculate_features(event: dict[str, Any], redis: Any) -> dict[str, Any]:
    now = event["event_time"].timestamp()
    sender, device = event["sender_vpa_hash"], event.get("device_id") or "unknown"
    sender_key, device_key = f"sparc:velocity:sender:{sender}", f"sparc:velocity:device:{device}"
    txn_key = f"{now:.6f}:{event['txn_id']}"
    amount = float(event["amount"])
    pipe = redis.pipeline()
    for key in (sender_key, device_key):
        pipe.zremrangebyscore(key, "-inf", now - 3600)
    pipe.zadd(sender_key, {f"{txn_key}|{amount:.2f}": now})
    pipe.zadd(device_key, {f"{sender}:{txn_key}|{amount:.2f}": now})
    pipe.zcount(sender_key, now - 300, "+inf")
    pipe.zcount(sender_key, now - 3600, "+inf")
    pipe.zrangebyscore(sender_key, now - 300, "+inf", withscores=True)
    pipe.zrangebyscore(device_key, now - 900, "+inf")
    pipe.zrangebyscore(sender_key, now - 3600, "+inf")
    pipe.zrangebyscore(device_key, now - 3600, "+inf")
    pipe.expire(sender_key, 3700)
    pipe.expire(device_key, 3700)
    result = await pipe.execute()

    five_minute = int(result[4])
    hour_count = int(result[5])
    sender_members_5m = [member for member, _score in result[6]]
    device_members_15m = result[7]
    sender_members_60m = result[8]
    device_members_60m = result[9]
    device_senders = {member.split(":", 1)[0] for member in device_members_15m}
    recent_amounts = [
        float(member.rsplit("|", 1)[1])
        for member in sender_members_5m
        if member.rsplit("|", 1)[0] != txn_key
    ]

    sender_outflow_5m = sum(float(member.rsplit("|", 1)[1]) for member in sender_members_5m)
    sender_outflow_60m = sum(float(member.rsplit("|", 1)[1]) for member in sender_members_60m)
    device_outflow_15m = sum(float(member.rsplit("|", 1)[1]) for member in device_members_15m)
    device_outflow_60m = sum(float(member.rsplit("|", 1)[1]) for member in device_members_60m)
    baseline_mean = float(await redis.get(f"sparc:baseline:mean:{sender}") or 2500)
    baseline_std = max(1.0, float(await redis.get(f"sparc:baseline:std:{sender}") or 5000))
    last_geo_json = await redis.get(f"sparc:lastgeo:{sender}")
    prior_geo = json.loads(last_geo_json) if last_geo_json else None
    geo_distance = 0.0
    geo_speed = 0.0
    if prior_geo and event.get("latitude") is not None and event.get("longitude") is not None:
        elapsed = max(1, now - prior_geo["time"])
        actual_elapsed = now - prior_geo["time"]
        if 0 < actual_elapsed <= 3600:
            geo_distance = haversine_km(prior_geo["lat"], prior_geo["lon"], event["latitude"], event["longitude"])
            geo_speed = geo_distance / (elapsed / 3600)

    known_device = False
    if event.get("device_id"):
        known_device = bool(await redis.sismember(f"sparc:devices:{sender}", event["device_id"]))
        await redis.sadd(f"sparc:devices:{sender}", event["device_id"])
        await redis.expire(f"sparc:devices:{sender}", 86400 * 30)
    if event.get("latitude") is not None and event.get("longitude") is not None:
        await redis.set(
            f"sparc:lastgeo:{sender}",
            json.dumps({"lat": event["latitude"], "lon": event["longitude"], "time": now}),
            ex=3600,
        )
    probe_key = f"sparc:penny:{sender}:{event['receiver_vpa_hash']}"
    probe = await redis.get(probe_key)
    if amount in (1.0, 2.0):
        await redis.set(probe_key, now, ex=90)
    receiver_first_seen = await redis.get(f"sparc:receiver:firstseen:{event['receiver_vpa_hash']}")
    if receiver_first_seen is None:
        await redis.set(f"sparc:receiver:firstseen:{event['receiver_vpa_hash']}", now, nx=True)
        receiver_first_seen = str(now)
    return {
        "sender_txn_5m": five_minute,
        "sender_txn_60m": hour_count,
        "device_senders_15m": len(device_senders),
        "sender_outflow_5m": round(sender_outflow_5m, 2),
        "sender_outflow_60m": round(sender_outflow_60m, 2),
        "device_outflow_15m": round(device_outflow_15m, 2),
        "device_outflow_60m": round(device_outflow_60m, 2),
        "recent_amounts_5m": recent_amounts,
        "baseline_mean": baseline_mean,
        "baseline_std": baseline_std,
        "spend_zscore": (amount - baseline_mean) / baseline_std,
        "geo_distance_km": round(geo_distance, 2),
        "geo_speed_kmh": round(geo_speed, 2),
        "new_device": bool(hour_count > 1 and event.get("device_id") and not known_device),
        "penny_probe_followup": bool(probe and amount > 15000 and 0 <= now - float(probe) <= 90),
        "receiver_age_days": max(0.0, (now - float(receiver_first_seen)) / 86400),
        "event_epoch": now,
    }
