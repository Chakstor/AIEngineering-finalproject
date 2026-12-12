from app.domain.models import Goal
from evals.personas import load_personas


def test_personas_file_loads_and_validates() -> None:
    personas = load_personas()
    assert len(personas) == 15


def test_personas_ids_are_unique() -> None:
    ids = []

    for persona in load_personas():
        ids.append(persona.id)

    assert len(ids) == len(set(ids))


def test_every_goal_is_covered() -> None:
    goals = set()

    for persona in load_personas():
        goals.add(persona.profile.goal)

    assert goals == set(Goal)
