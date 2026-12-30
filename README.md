# lattice-swarm-c2-sim
# lattice-swarm-c2-sim

Reproducible Python simulation of defense-style edge sensor fusion, decentralized
track reconciliation, constrained cueing, append-only audit, and browser replay.
The environment is entirely synthetic and contains no real operational data.

## Quick start

```bash
python -m pip install -e .
lattice-c2 export-demo --seed 42
python -m pytest
ruff check .
python -m src.cli export-demo --seed 42
```

Open `demo/index.html` through a local HTTP server:

```bash
python -m http.server 8000
```

Then visit `http://localhost:8000/demo/`.

Published demo: https://akshay4380.github.io/lattice-swarm-c2-sim/demo/

## Architecture

```mermaid
flowchart LR
  W[World: terrain and clutter] --> C[Comms: loss, jamming, skew]
  C --> F[Fusion: IMM/EKF and gated association]
  F --> A[Allocator: fuel, ammo, approval]
  A --> U[Audit JSONL]
  F --> P[Plots and telemetry]
  U --> P
  P --> D[Static browser replay]
```

## Governing equations

The CV transition model is

$$
x_k = F x_{k-1}+w_{k-1},\qquad
F =
\begin{bmatrix}
1 & 0 & \Delta t & 0\\
0 & 1 & 0 & \Delta t\\
0 & 0 & 1 & 0\\
0 & 0 & 0 & 1
\end{bmatrix}.
$$

The covariance prediction and EKF update are

$$
P^{-}=F P F^\top+Q,\qquad
K=P^-H^\top(HP^-H^\top+R)^{-1},
$$

$$
x=x^-+K(z-Hx^-),\qquad
P=(I-KH)P^-.
$$

Covariance inflation is $P \leftarrow P\cdot s$ after jamming or ambiguous
association. The association gate uses $\|z-Hx\|\le g$, and the implementation
solves gated assignment with GNN-style global cost minimization. Track purity
is reported as a deterministic aggregate measure for each jammer sweep.

Communications packet loss is modeled as Bernoulli loss with burst state and
jammer duty-cycle scaling. Decentralized reconciliation selects a per-track
record by descending `(timestamp, node_id)` so that repeated merges are
idempotent and reproducible.

## CLI

| Command | Purpose |
|---|---|
| `lattice-c2 simulate --seed 42 --frames 60 --jam 0.35` | Run a single scenario |
| `lattice-c2 sweep --seed 42 --output assets/sweep.json` | Sweep duty cycles |
| `lattice-c2 export-demo --seed 42` | Generate PNG assets and browser JSON |
| `lattice-c2 report --seed 42 --output assets/report.json` | Export a JSON report |

Python module form is also supported, for example
`python -m src.cli export-demo --seed 42`.

## Generated outputs

Exporting with seed 42 creates:

- `assets/track_map.png`
- `assets/track_purity_vs_jamming.png`
- `assets/blackout_recovery_latency.png`
- `assets/engagement_timeline.png`
- `demo/data/scenario_summary.json`

The browser replay is at `demo/index.html`. It loads
`./data/scenario_summary.json` and `./app.js` with relative paths, so it can
be hosted by GitHub Pages or a static server without a build step.

## Synthetic limitations

This repository is for engineering demonstration and testing only. It does not
model real emitter signatures, classified systems, optimized countermeasures,
human factors, legal rules of engagement, or field-valid sensor performance.
Terrain, target motion, comms, jamming, clutter, and asset behavior are
idealized synthetic models. The allocator is an optimization example and is not
an operational weapons-release system. Every ENGAGE action remains gated by
explicit operator approval in the demo.

## Optional recording helper

Run `scripts/record_demo.sh`. It captures a static screenshot when Chromium is
available and otherwise prints a fallback instruction. If your browser does not
support direct file loading of JSON, serve the repository with
`python -m http.server 8000`.