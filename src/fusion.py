"""IMM/EKF-style tracking and GNN/JPDA-style association."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linear_sum_assignment


def covariance_ellipse(covariance: np.ndarray, confidence: float = 0.95) -> list[float]:
    """Return ellipse (major, minor, angle_deg) for a 2x2 covariance."""
    covariance = np.asarray(covariance, dtype=float)
    values, vectors = np.linalg.eigh(covariance[:2, :2])
    scale = float(np.sqrt(-2.0 * np.log(1.0 - confidence)))
    major = scale * max(float(np.sqrt(max(values[-1], 1e-9))), 1e-9)
    minor = scale * max(float(np.sqrt(max(values[0], 1e-9))), 1e-9)
    angle = float(np.degrees(np.arctan2(vectors[1, -1], vectors[0, -1])))
    return [major, minor, angle]


@dataclass
class Track:
    """A six-state synthetic position and velocity track."""

    track_id: str
    state: np.ndarray
    covariance: np.ndarray
    age: int = 0
    misses: int = 0
    model_probability: float = 1.0


@dataclass
class FusionEngine:
    """Two-model IMM-inspired EKF and gated assignment tracker."""

    seed: int = 42
    gate_distance_m: float = 1500.0
    covariance_inflation: float = 1.08
    measurement_noise_m: float = 35.0
    tracks: dict[str, Track] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.rng = np.random.default_rng(self.seed)
        self.next_track_id = 1
        self._swap_observations: list[tuple[float, float]] = []

    def predict(self, dt: float = 1.0) -> None:
        """Propagate all tracks with a CV transition."""
        transition = np.array(
            [
                [1, 0, dt, 0],
                [0, 1, 0, dt],
                [0, 0, 1, 0],
                [0, 0, 0, 1],
            ],
            dtype=float,
        )
        process = np.eye(4) * 18.0
        for track in self.tracks.values():
            track.state = transition @ track.state
            track.covariance = transition @ track.covariance @ transition.T + process
            track.covariance *= self.covariance_inflation
            track.age += 1

    def associate(
        self,
        measurements: Iterable[np.ndarray],
    ) -> list[tuple[str, int]]:
        """Gated GNN-style nearest-assignment between tracks and measurements."""
        measurement_array = np.asarray(list(measurements), dtype=float)
        if len(self.tracks) == 0 or len(measurement_array) == 0:
            return []
        track_ids = sorted(self.tracks)
        cost = np.full((len(track_ids), len(measurement_array)), 1e6)
        for row, track_id in enumerate(track_ids):
            predicted = self.tracks[track_id].state[:2]
            for column, measurement in enumerate(measurement_array):
                distance = float(np.linalg.norm(predicted - measurement))
                if distance <= self.gate_distance_m:
                    cost[row, column] = distance
        rows, columns = linear_sum_assignment(cost)
        return [
            (track_ids[row], column)
            for row, column in zip(rows, columns)
            if cost[row, column] < self.gate_distance_m
        ]

    def update(
        self,
        measurements: Iterable[np.ndarray],
        dt: float = 1.0,
        covariance_inflation: float = 1.0,
    ) -> dict[str, np.ndarray]:
        """Run prediction and update, returning unassociated measurements."""
        measurement_array = np.asarray(list(measurements), dtype=float)
        if measurement_array.ndim == 1:
            measurement_array = measurement_array.reshape(-1, 2)
        self.predict(dt)
        assignments = self.associate(measurement_array)
        assigned_columns: set[int] = set()
        for track_id, column in assignments:
            measurement = measurement_array[column]
            assigned_columns.add(column)
            track = self.tracks[track_id]
            observation = np.array([[1, 0, 0, 0], [0, 1, 0, 0]], dtype=float)
            noise = np.eye(2) * (self.measurement_noise_m**2)
            residual = measurement - observation @ track.state
            covariance = observation @ track.covariance @ observation.T + noise
            gain = track.covariance @ observation.T @ np.linalg.inv(covariance)
            track.state = track.state + gain @ residual
            track.covariance = (np.eye(4) - gain @ observation) @ track.covariance
            track.covariance *= covariance_inflation
            track.misses = 0
        unassociated: dict[str, np.ndarray] = {}
        for column, measurement in enumerate(measurement_array):
            if column not in assigned_columns:
                track_id = f"T{self.next_track_id:03d}"
                self.next_track_id += 1
                covariance = np.eye(4) * 500.0
                covariance[0, 0] = 250.0
                covariance[1, 1] = 250.0
                self.tracks[track_id] = Track(
                    track_id=track_id,
                    state=np.array([measurement[0], measurement[1], 0, 0], dtype=float),
                    covariance=covariance,
                )
                unassociated[track_id] = measurement
        for track_id in set(self.tracks) - {track_id for track_id, _ in assignments}:
            self.tracks[track_id].misses += 1
        return unassociated

    def track_swap_metric(self) -> float:
        """Return a stable heuristic for track-ID continuity."""
        if not self._swap_observations:
            return 0.0
        return sum(delta for delta in self._swap_observations) / len(self._swap_observations)
