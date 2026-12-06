from typing import Any


def evaluate_rules(event: dict[str, Any], features: dict[str, Any], graph: dict[str, Any]) -> dict[str, Any]:
    reasons: list[str] = []
    amount = float(event["amount"])
    if features["geo_distance_km"] > 500 and features["new_device"] and features["event_epoch"]:
        reasons.append("IMPOSSIBLE_TRAVEL")
    near_threshold = [v for v in features["recent_amounts_5m"] if 45000 <= v <= 49999]
    if 45000 <= amount <= 49999 and len(near_threshold) >= 2:
        reasons.append("STRUCTURING")
    if features["penny_probe_followup"]:
        reasons.append("PENNY_DROP")
    reasons.extend(graph["graph_reasons"])
    if features["spend_zscore"] >= 8:
        reasons.append("SPEND_DEVIATION")
    score = 0
    weights = {
        "IMPOSSIBLE_TRAVEL": 100, "STRUCTURING": 100, "MULE_FAN_IN": 90,
        "CIRCULAR_LAYERING": 100, "SHARED_DEVICE_RING": 75, "PENNY_DROP": 100,
        "SPEND_DEVIATION": 55, "FROZEN_ACCOUNT": 100,
    }
    if reasons:
        score = max(weights[reason] for reason in reasons)
    return {"rule_score": score, "reason_codes": list(dict.fromkeys(reasons))}
