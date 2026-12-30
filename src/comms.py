"""Communications loss, clock-skew, and decentralized reconciliation models."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

import numpy as np


@dataclass
class CommunicationsModel:
    """Generate burst packet loss and jamming effects."""

    seed: int = 42
    loss_probability: float = 0.08
    burst_probability: float = 0.12
    jam_duty_cycle: float = 0.0
    clock_skew_ppm: float = 0.0

    def __post_init__(self) -> None:
        self.rng = np.random.default_rng(self.seed)

    def step_loss(self, in_burst: bool = False) -> tuple[bool, bool]:
        """Return (packet_lost, in_burst) for one packet."""
        if in_burst:
            lost = self.rng.random() < (0.55 + 0.35 * self.jam_duty_cycle)
            return lost, self.rng.random() < 0.35
        if self.rng.random() < self.burst_probability:
            lost = self.rng.random() < (0.7 + 0.25 * self.jam_duty_cycle)
            return lost, True
        return self.rng.random() < self.loss_probability, False

    def jamming_loss_probability(self) -> float:
        """Return effective packet loss probability for telemetry reporting."""
        return min(1.0, self.loss_probability + self.jam_duty_cycle * 0.65)

    def corrected_timestamp(self, timestamp_s: float, node_id: str) -> float:
        """Apply deterministic clock-skew correction for a node."""
        node_hash = sum((index + 1) * ord(char) for index, char in enumerate(node_id))
        offset = (node_hash % 101 - 50) * self.clock_skew_ppm * 1e-6
        return timestamp_s - offset * timestamp_s


def deterministic_merge(
    local: Mapping[str, dict],
    remote: Mapping[str, dict],
) -> dict[str, dict]:
    """Deterministically reconcile local and remote track dictionaries."""
    merged: dict[str, dict] = {}
    for track_id in sorted(set(local) | set(remote)):
        left = dict(local.get(track_id, {}))
        right = dict(remote.get(track_id, {}))
        candidates = [left, right]
        candidates = [candidate for candidate in candidates if candidate]
        if not candidates:
            continue
        chosen = max(
            candidates,
            key=lambda item: (
                float(item.get("timestamp_s", item.get("time", -1e300))),
                str(item.get("node_id", "")),
            ),
        )
        merged[track_id] = chosen
    return merged


def reconcile_nodes(
    nodes: Iterable[Mapping[str, dict]],
) -> dict[str, dict]:
    """Repeatedly merge node state until no entry-level value differs."""
    result: dict[str, dict] = {}
    for node in nodes:
        result = deterministic_merge(result, node)
    return result
