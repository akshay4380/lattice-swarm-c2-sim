import numpy as np

from src.fusion import FusionEngine, covariance_ellipse


def test_fusion_creates_and_updates_track() -> None:
    engine = FusionEngine(seed=7)
    unassociated = engine.update([[100.0, 200.0]])
    assert len(unassociated) == 1
    assert len(engine.tracks) == 1
    engine.update([[102.0, 198.0]])
    assert len(engine.tracks) == 1


def test_covariance_ellipse_is_positive() -> None:
    ellipse = covariance_ellipse(np.diag([16.0, 9.0]))
    assert ellipse[0] > 0
    assert ellipse[1] > 0
