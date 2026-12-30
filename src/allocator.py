"""Constrained cueing and operator approval allocation."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

import numpy as np
from scipy.optimize import linear_sum_assignment


class AllocationAction(str, Enum):
    """Human override and engagement state."""

    HOLD = "HOLD"
    ENGAGE = "ENGAGE"
    ABORT = "ABORT"


@dataclass(frozen=True)
class Asset:
    """Interceptor or sensor asset."""

    asset_id: str
    fuel: float
    ammo: int
    cost: float = 1.0


@dataclass(frozen=True)
class Allocation:
    """A deterministic assignment and operator gate result."""

    asset_id: str
    track_id: str
    action: AllocationAction
    reason: str


def allocate(
    assets: Iterable[Asset],
    track_ids: Iterable[str],
    priority: dict[str, float] | None = None,
    operator_approval: bool = False,
    fuel_minimum: float = 0.15,
) -> list[Allocation]:
    """Solve a one-to-one fuel/ammo-constrained assignment."""
    assets = list(assets)
    track_ids = list(track_ids)
    priority = priority or {}
    if not assets or not track_ids:
        return []
    cost = np.zeros((len(assets), len(track_ids)), dtype=float)
    feasible = np.ones_like(cost, dtype=bool)
    for row, asset in enumerate(assets):
        for column, track_id in enumerate(track_ids):
            feasible[row, column] = asset.fuel >= fuel_minimum and asset.ammo > 0
            cost[row, column] = -priority.get(track_id, 1.0) + asset.cost
    rows, columns = linear_sum_assignment(cost)
    allocations: list[Allocation] = []
    for row, column in zip(rows, columns):
        asset = assets[row]
        track_id = track_ids[column]
        if not feasible[row, column]:
            action = AllocationAction.HOLD
            reason = "Asset fails fuel or ammunition constraint"
        elif not operator_approval:
            action = AllocationAction.HOLD
            reason = "Awaiting operator approval"
        else:
            action = AllocationAction.ENGAGE
            reason = "Approved, feasible, and one-to-one assigned"
        allocations.append(Allocation(asset.asset_id, track_id, action, reason))
    return allocations
