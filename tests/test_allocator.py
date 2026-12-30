from src.allocator import AllocationAction, Asset, allocate


def test_allocator_holds_without_approval() -> None:
    allocations = allocate(
        [Asset("A1", 0.8, 2)],
        ["T1"],
        operator_approval=False,
    )
    assert allocations[0].action == AllocationAction.HOLD


def test_allocator_engages_with_resources_and_approval() -> None:
    allocations = allocate(
        [Asset("A1", 0.8, 2)],
        ["T1"],
        operator_approval=True,
    )
    assert allocations[0].action == AllocationAction.ENGAGE


def test_allocator_holds_resource_failure() -> None:
    allocations = allocate(
        [Asset("A1", 0.05, 0)],
        ["T1"],
        operator_approval=True,
    )
    assert allocations[0].action == AllocationAction.HOLD
