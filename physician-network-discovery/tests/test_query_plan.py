from collections import Counter

from physician_network_discovery.config import load_categories
from physician_network_discovery.search.query_plan import build_query_plan


def test_production_query_plan_is_state_interleaved_and_expanded() -> None:
    plan = build_query_plan(list(load_categories().values()), expand_markets=True)

    assert [task.state for task in plan[:3]] == ["California", "Tennessee", "Texas"]
    counts = Counter(task.state for task in plan)
    assert counts == {"California": 66, "Tennessee": 66, "Texas": 66}
    assert any("semaglutide OR tirzepatide" in task.query for task in plan)


def test_query_offset_rotates_each_state_independently() -> None:
    categories = list(load_categories().values())

    first = build_query_plan(categories, expand_markets=True, offset=0)
    rotated = build_query_plan(categories, expand_markets=True, offset=1)

    assert first[3].state == "California"
    assert rotated[0] == first[3]
