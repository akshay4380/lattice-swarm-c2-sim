"""Synthetic terrain, sensing, clutter, and maneuver environment."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import numpy as np


class ManeuverProfile(str, Enum):
    """Synthetic target motion model."""

    CONSTANT_VELOCITY = "constant_velocity"
    TURN = "turn"
    EVASIVE = "evasive"


@dataclass(frozen=True)
class ClutterZone:
    """A rectangular region with multiplicative clutter intensity."""

    x0: float
    y0: float
    x1: float
    y1: float
    intensity: float

    def contains(self, position: np.ndarray) -> bool:
        """Return whether a two-dimensional position is inside the zone."""
        x, y = float(position[0]), float(position[1])
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1


@dataclass(frozen=True)
class TerrainMask:
    """A terrain mask defined as a vertical cutoff plane."""

    x0: float
    y0: float
    x1: float
    y1: float
    height_m: float


@dataclass(frozen=True)
class SensorCone:
    """A circular sector sensor field of view."""

    position: tuple[float, float]
    heading_rad: float
    half_angle_rad: float
    range_m: float


@dataclass
class Target:
    """A maneuvering synthetic target."""

    target_id: str
    position: np.ndarray
    velocity: np.ndarray
    profile: ManeuverProfile
    phase: float = 0.0


@dataclass
class World:
    """Self-contained two-dimensional synthetic battlespace."""

    width_m: float = 10000.0
    height_m: float = 10000.0
    terrain: tuple[TerrainMask, ...] = ()
    clutter_zones: tuple[ClutterZone, ...] = ()
    rf_cones: tuple[SensorCone, ...] = ()
    radar_cones: tuple[SensorCone, ...] = ()
    eo_cones: tuple[SensorCone, ...] = ()

    def clutter_at(self, position: np.ndarray) -> float:
        """Return clutter intensity at a position."""
        value = 1.0
        for zone in self.clutter_zones:
            if zone.contains(position):
                value *= zone.intensity
        return value

    def line_of_sight(self, source: np.ndarray, destination: np.ndarray) -> bool:
        """Apply a conservative terrain segment-height mask."""
        source = np.asarray(source, dtype=float)
        destination = np.asarray(destination, dtype=float)
        for mask in self.terrain:
            p1 = np.array([mask.x0, mask.y0])
            p2 = np.array([mask.x1, mask.y1])
            segment = p2 - p1
            denom = float(np.dot(segment, segment))
            if denom == 0:
                continue
            t = float(np.dot(destination - p1, segment) / denom)
            if 0.0 <= t <= 1.0:
                foot = p1 + t * segment
                path_t = float(
                    np.dot(foot - source, destination - source)
                    / max(np.dot(destination - source, destination - source), 1e-9)
                )
                if 0.0 <= path_t <= 1.0:
                    return False
        return True

    def in_cone(self, source: SensorCone, destination: np.ndarray) -> bool:
        """Test a position against a sensor cone."""
        dx, dy = destination - np.asarray(source.position)
        distance = float(np.hypot(dx, dy))
        if distance > source.range_m:
            return False
        bearing = float(np.arctan2(dy, dx))
        delta = (bearing - source.heading_rad + np.pi) % (2 * np.pi) - np.pi
        return abs(delta) <= source.half_angle_rad

    def can_observe(self, cone_kind: str, source_index: int, destination: np.ndarray) -> bool:
        """Test whether a named sensor can observe a destination."""
        cones = getattr(self, f"{cone_kind}_cones")
        if source_index >= len(cones):
            return False
        cone = cones[source_index]
        source = np.asarray(cone.position)
        return self.in_cone(cone, destination) and self.line_of_sight(source, destination)

    def step_target(self, target: Target, dt: float) -> Target:
        """Advance a target by one synthetic motion step."""
        target.phase += dt
        if target.profile == ManeuverProfile.TURN:
            angle = 0.12 * dt
            rotation = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
            target.velocity = rotation @ target.velocity
        elif target.profile == ManeuverProfile.EVASIVE:
            acceleration = np.array(
                [
                    0.55 * np.sin(0.35 * target.phase),
                    0.55 * np.cos(0.22 * target.phase),
                ]
            )
            target.velocity = target.velocity + acceleration * dt
        target.position = target.position + target.velocity * dt
        target.position = np.clip(target.position, [0.0, 0.0], [self.width_m, self.height_m])
        return target


def make_world(seed: int = 42) -> World:
    """Build a deterministic representative defense scenario."""
    del seed
    return World(
        clutter_zones=(
            ClutterZone(3000, 2500, 4700, 4300, 2.2),
            ClutterZone(6500, 6200, 7800, 7600, 1.6),
        ),
        terrain=(
            TerrainMask(4200, 1000, 4200, 9000, 900),
            TerrainMask(7000, 1500, 7000, 8500, 650),
        ),
        rf_cones=(SensorCone((600, 800), np.deg2rad(35), np.deg2rad(32), 9000),),
        radar_cones=(
            SensorCone((1000, 500), np.deg2rad(20), np.deg2rad(45), 8500),
            SensorCone((9300, 9200), np.deg2rad(210), np.deg2rad(38), 8500),
        ),
        eo_cones=(SensorCone((5000, 700), np.deg2rad(75), np.deg2rad(28), 7500),),
    )
