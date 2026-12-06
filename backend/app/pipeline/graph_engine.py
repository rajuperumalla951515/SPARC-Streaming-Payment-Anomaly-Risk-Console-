from collections import defaultdict, deque
from typing import Any

import networkx as nx


class GraphRiskEngine:
    def __init__(self) -> None:
        self.graph = nx.DiGraph()
        self.events: deque[tuple[float, str, str, str | None]] = deque()
        self.device_senders: dict[str, set[str]] = defaultdict(set)
        self.device_sender_counts: dict[tuple[str, str], int] = defaultdict(int)

    def evaluate(self, event: dict[str, Any], now: float) -> dict[str, Any]:
        cutoff = now - 3600
        retained = deque()
        for timestamp, sender, receiver, device in self.events:
            if timestamp >= cutoff:
                retained.append((timestamp, sender, receiver, device))
                continue
            if self.graph.has_edge(sender, receiver):
                edge = self.graph[sender][receiver]
                edge["count"] -= 1
                if edge["count"] <= 0:
                    self.graph.remove_edge(sender, receiver)
                    for node in (sender, receiver):
                        if self.graph.degree(node) == 0:
                            self.graph.remove_node(node)
            if device:
                pair = (device, sender)
                self.device_sender_counts[pair] -= 1
                if self.device_sender_counts[pair] <= 0:
                    del self.device_sender_counts[pair]
                    self.device_senders[device].discard(sender)
                    if not self.device_senders[device]:
                        del self.device_senders[device]
        self.events = retained

        sender, receiver = event["sender_vpa_hash"], event["receiver_vpa_hash"]
        device = event.get("device_id")
        self.events.append((now, sender, receiver, device))
        if self.graph.has_edge(sender, receiver):
            self.graph[sender][receiver]["count"] += 1
        else:
            self.graph.add_edge(sender, receiver, count=1)
        if device:
            self.device_senders[device].add(sender)
            self.device_sender_counts[(device, sender)] += 1

        recent_inflows = {src for ts, src, dst, _ in self.events if dst == receiver and ts >= now - 900}
        shared_senders = self.device_senders.get(device or "", set())
        recent_graph = nx.DiGraph()
        for ts, src, dst, _device in self.events:
            if ts >= now - 1800:
                recent_graph.add_edge(src, dst)
        cycles = [cycle for cycle in nx.simple_cycles(recent_graph, length_bound=5) if 3 <= len(cycle) <= 5]
        reasons: list[str] = []
        if len(recent_inflows) >= 10 and float(event.get("receiver_age_days", 0)) <= 7:
            reasons.append("MULE_FAN_IN")
        if cycles:
            reasons.append("CIRCULAR_LAYERING")
        if len(shared_senders) >= 4:
            reasons.append("SHARED_DEVICE_RING")
        graph_score = 100 if any(reason in reasons for reason in ("MULE_FAN_IN", "CIRCULAR_LAYERING")) else (
            75 if reasons else 0
        )
        return {
            "graph_score": graph_score,
            "graph_reasons": reasons,
            "fan_in_degree": len(recent_inflows),
            "shared_device_senders": len(shared_senders),
            "cycle_count": len(cycles),
        }


graph_engine = GraphRiskEngine()
