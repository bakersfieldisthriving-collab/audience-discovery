from __future__ import annotations

from dataclasses import dataclass

from physician_network_discovery.config import CategoryConfig


STATE_CITIES = {
    "California": [
        "Los Angeles CA",
        "San Diego CA",
        "San Francisco CA",
        "San Jose CA",
        "Sacramento CA",
        "Orange County CA",
        "Riverside CA",
        "Palm Springs CA",
        "Santa Barbara CA",
        "Fresno CA",
    ],
    "Texas": [
        "Houston TX",
        "Dallas TX",
        "Austin TX",
        "San Antonio TX",
        "Fort Worth TX",
        "Plano TX",
        "Frisco TX",
        "The Woodlands TX",
        "Katy TX",
        "El Paso TX",
    ],
    "Tennessee": [
        "Nashville TN",
        "Memphis TN",
        "Knoxville TN",
        "Chattanooga TN",
        "Franklin TN",
        "Brentwood TN",
        "Murfreesboro TN",
        "Johnson City TN",
        "Clarksville TN",
        "Hendersonville TN",
    ],
}

STATE_ORDER = ("California", "Tennessee", "Texas")
HIGH_INTENT_SIGNALS = '(semaglutide OR tirzepatide OR "peptide therapy" OR TRT OR "hormone optimization")'


@dataclass(frozen=True)
class QueryTask:
    query: str
    category: str
    state: str


def build_query_plan(
    categories: list[CategoryConfig],
    *,
    expand_markets: bool = False,
    offset: int = 0,
) -> list[QueryTask]:
    by_state: dict[str, list[QueryTask]] = {state: [] for state in STATE_ORDER}
    for category in categories:
        state = _state_for_category(category)
        tasks = by_state.setdefault(state, [])
        tasks.extend(QueryTask(query=query, category=category.key, state=state) for query in category.seed_queries)
        if expand_markets and state in STATE_CITIES:
            topic = _topic_for_category(category, state)
            tasks.extend(
                QueryTask(
                    query=f'"{city}" {topic} {HIGH_INTENT_SIGNALS}',
                    category=category.key,
                    state=state,
                )
                for city in STATE_CITIES[state]
            )

    rotated: dict[str, list[QueryTask]] = {}
    for state, tasks in by_state.items():
        if not tasks:
            rotated[state] = []
            continue
        start = offset % len(tasks)
        rotated[state] = tasks[start:] + tasks[:start]

    plan: list[QueryTask] = []
    max_tasks = max((len(tasks) for tasks in rotated.values()), default=0)
    ordered_states = [*STATE_ORDER, *(state for state in rotated if state not in STATE_ORDER)]
    for index in range(max_tasks):
        for state in ordered_states:
            tasks = rotated.get(state, [])
            if index < len(tasks):
                plan.append(tasks[index])
    return plan


def _state_for_category(category: CategoryConfig) -> str:
    normalized = category.key.lower()
    for state in STATE_ORDER:
        if normalized.startswith(state.lower()):
            return state
    return "unknown"


def _topic_for_category(category: CategoryConfig, state: str) -> str:
    label = category.label.strip()
    if label.lower().startswith(state.lower()):
        label = label[len(state) :].strip()
    return label or "clinic"
