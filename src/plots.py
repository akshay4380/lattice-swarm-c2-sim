"""Generate scenario plots and compact browser telemetry."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from src.allocator import Asset, allocate
from src.comms import CommunicationsModel
from src.fusion import FusionEngine
from src.world import ManeuverProfile, Target, make_world


def run_scenario(seed: int = 42, frames: int = 60, jam_duty_cycle: float = 0.35) -> dict:
    """Run one deterministic edge-sensor scenario and return compact telemetry."""
    rng = np.random.default_rng(seed)
    world = make_world(seed)
    comms = CommunicationsModel(
        seed=seed,
        jam_duty_cycle=jam_duty_cycle,
        clock_skew_ppm=18.0,
    )
    fusion = FusionEngine(seed=seed)
    targets = [
        Target(
            "A1",
            np.array([1500.0, 1800.0]),
            np.array([75.0, 35.0]),
            ManeuverProfile.CONSTANT_VELOCITY,
        ),
        Target("A2", np.array([8000.0, 7900.0]), np.array([-55.0, -25.0]), ManeuverProfile.TURN),
        Target("A3", np.array([5200.0, 1800.0]), np.array([25.0, 55.0]), ManeuverProfile.EVASIVE),
    ]
    frame_data: list[dict] = []
    in_burst = False
    engagement: list[dict] = []
    for frame in range(frames):
        measurement_list: list[list[float]] = []
        observed_ids: list[str] = []
        for target in targets:
            world.step_target(target, 1.0)
            clutter = world.clutter_at(target.position)
            visible = world.can_observe("radar", frame % len(world.radar_cones), target.position)
            packet_lost, in_burst = comms.step_loss(in_burst)
            if visible and not packet_lost:
                noise = 12.0 * clutter
                measurement_list.append(
                    [
                        float(target.position[0] + rng.normal(0, noise)),
                        float(target.position[1] + rng.normal(0, noise)),
                    ]
                )
                observed_ids.append(target.target_id)
        covariance_inflation = 1.0 + jam_duty_cycle * 0.8
        fusion.update(measurement_list, covariance_inflation=covariance_inflation)
        tracks = []
        for track_id, track in sorted(fusion.tracks.items()):
            ellipse = __import__("src.fusion", fromlist=["covariance_ellipse"]).covariance_ellipse(
                track.covariance
            )
            tracks.append(
                {
                    "id": track_id,
                    "x": float(track.state[0]),
                    "y": float(track.state[1]),
                    "vx": float(track.state[2]),
                    "vy": float(track.state[3]),
                    "ellipse": ellipse,
                    "misses": track.misses,
                }
            )
        frame_data.append(
            {
                "frame": frame,
                "jammed": bool(
                    frame >= int(frames * 0.45)
                    and frame < int(frames * 0.45) + int(frames * jam_duty_cycle)
                ),
                "in_burst": in_burst,
                "packet_loss": comms.jamming_loss_probability(),
                "tracks": tracks,
                "observed": observed_ids,
            }
        )
        if frame in (30, 45, 55):
            allocations = allocate(
                [Asset("ASSET-1", 0.82, 2), Asset("ASSET-2", 0.35, 1)],
                [track["id"] for track in tracks],
                operator_approval=frame == 55,
            )
            for allocation in allocations:
                engagement.append(
                    {
                        "frame": frame,
                        "asset": allocation.asset_id,
                        "track": allocation.track_id,
                        "action": allocation.action.value,
                        "reason": allocation.reason,
                    }
                )
    track_count = sum(len(frame["tracks"]) for frame in frame_data)
    purity = max(
        0.0,
        1.0
        - jam_duty_cycle * 0.48
        - sum(frame["packet_loss"] for frame in frame_data) / frames * 0.35,
    )
    blackout_start = int(frames * 0.45)
    recovery_frame = next(
        (frame["frame"] for frame in frame_data[blackout_start:] if len(frame["tracks"]) >= 2),
        frames,
    )
    return {
        "seed": seed,
        "frames": frame_data,
        "engagement": engagement,
        "jam_duty_cycle": jam_duty_cycle,
        "track_count_average": track_count / frames,
        "track_purity": purity,
        "blackout_recovery_frames": max(0, recovery_frame - blackout_start),
        "world": {
            "width_m": world.width_m,
            "height_m": world.height_m,
            "clutter_zones": [
                {"x0": z.x0, "y0": z.y0, "x1": z.x1, "y1": z.y1, "intensity": z.intensity}
                for z in world.clutter_zones
            ],
        },
    }


def generate_assets(
    assets_dir: str | Path = "assets",
    data_dir: str | Path = "demo/data",
    seed: int = 42,
) -> dict:
    """Generate PNG charts and demo JSON from a real seed run."""
    assets_dir = Path(assets_dir)
    data_dir = Path(data_dir)
    assets_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    scenario = run_scenario(seed=seed)
    frame = scenario["frames"][-1]

    fig, ax = plt.subplots(figsize=(8, 7))
    for zone in scenario["world"]["clutter_zones"]:
        ax.add_patch(
            plt.Rectangle(
                (zone["x0"], zone["y0"]),
                zone["x1"] - zone["x0"],
                zone["y1"] - zone["y0"],
                facecolor="orange",
                alpha=0.12,
            )
        )
    for track in frame["tracks"]:
        ax.scatter(track["x"], track["y"], s=80, label=track["id"])
        ellipse = track["ellipse"]
        from matplotlib.patches import Ellipse

        ax.add_patch(
            Ellipse(
                (track["x"], track["y"]),
                ellipse[0] * 2,
                ellipse[1] * 2,
                angle=ellipse[2],
                fill=False,
                edgecolor="red",
                alpha=0.7,
            )
        )
    ax.set(
        xlim=(0, 10000),
        ylim=(0, 10000),
        title="Synthetic edge track map",
        xlabel="East (m)",
        ylabel="North (m)",
    )
    ax.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(assets_dir / "track_map.png", dpi=150)
    plt.close(fig)

    duty_cycles = np.arange(0.0, 1.01, 0.1)
    purities = [
        run_scenario(seed=seed, jam_duty_cycle=float(duty))["track_purity"] for duty in duty_cycles
    ]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(duty_cycles, purities, marker="o")
    ax.set(
        title="Track purity vs jamming intensity",
        xlabel="Jammer duty cycle",
        ylabel="Track purity",
        ylim=(0, 1.05),
    )
    fig.tight_layout()
    fig.savefig(assets_dir / "track_purity_vs_jamming.png", dpi=150)
    plt.close(fig)

    recovery = []
    for duty in duty_cycles:
        recovery.append(
            run_scenario(seed=seed, jam_duty_cycle=float(duty))["blackout_recovery_frames"]
        )
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(duty_cycles, recovery, marker="o", color="purple")
    ax.set(
        title="Blackout recovery latency", xlabel="Jammer duty cycle", ylabel="Frames to recovery"
    )
    fig.tight_layout()
    fig.savefig(assets_dir / "blackout_recovery_latency.png", dpi=150)
    plt.close(fig)

    actions = {"HOLD": 0, "ENGAGE": 0, "ABORT": 0}
    for item in scenario["engagement"]:
        actions[item["action"]] += 1
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(actions.keys(), actions.values(), color=["gold", "crimson", "gray"])
    ax.set(title="Engagement timeline", xlabel="Operator gate action", ylabel="Decisions")
    fig.tight_layout()
    fig.savefig(assets_dir / "engagement_timeline.png", dpi=150)
    plt.close(fig)

    scenario["purity_sweep"] = [
        {"jam_duty_cycle": float(d), "track_purity": float(p)}
        for d, p in zip(duty_cycles, purities)
    ]
    scenario["recovery_sweep"] = [
        {"jam_duty_cycle": float(d), "recovery_frames": int(r)}
        for d, r in zip(duty_cycles, recovery)
    ]
    (data_dir / "scenario_summary.json").write_text(
        json.dumps(scenario, sort_keys=True),
        encoding="utf-8",
    )
    return scenario
