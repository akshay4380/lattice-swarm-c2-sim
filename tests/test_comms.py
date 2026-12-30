from src.comms import CommunicationsModel, deterministic_merge, reconcile_nodes


def test_packet_loss_is_seed_reproducible() -> None:
    left = CommunicationsModel(seed=42)
    right = CommunicationsModel(seed=42)
    assert [left.step_loss() for _ in range(20)] == [right.step_loss() for _ in range(20)]


def test_deterministic_merge_uses_latest_then_node() -> None:
    local = {"T1": {"timestamp_s": 10.0, "node_id": "alpha", "x": 1}}
    remote = {"T1": {"timestamp_s": 11.0, "node_id": "beta", "x": 2}}
    result = deterministic_merge(local, remote)
    assert result["T1"]["x"] == 2
    assert reconcile_nodes([local, remote]) == result
