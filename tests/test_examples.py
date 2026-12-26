import json
from pathlib import Path

from app.domain.examples import load_examples, safe_examples
from app.domain.models import MealType, Profile


def write_plan(folder: Path) -> None:
    """A tiny fake plan: 2 days, a repeated breakfast and one dinner with walnuts."""

    plan = {
        "plan_id": "T001",
        "tags": [],
        "season": "winter",
        "days": [
            {
                "day": "lunes",
                "meals": [
                    {"meal_type": "breakfast", "text": "Avena con leche y canela"},
                    {"meal_type": "dinner", "text": "Gazpacho con 3 nueces + pescado blanco"},
                ],
            },
            {
                "day": "martes",
                "meals": [
                    {"meal_type": "breakfast", "text": "Avena con leche y canela"},
                    {"meal_type": "dinner", "text": "Tortilla de calabacín"},
                ],
            },
        ],
    }
    (folder / "T001.json").write_text(json.dumps(plan), encoding="utf-8")


def test_load_examples_returns_only_the_requested_meal_type(tmp_path: Path) -> None:
    write_plan(tmp_path)

    examples = load_examples(MealType.DINNER, tmp_path)

    texts = []
    for example in examples:
        texts.append(example.text)
    assert texts == ["Gazpacho con 3 nueces + pescado blanco", "Tortilla de calabacín"]


def test_safe_examples_removes_dishes_that_break_an_allergy(tmp_path: Path) -> None:
    write_plan(tmp_path)

    examples = safe_examples(MealType.DINNER, Profile(allergies=["frutos secos"]), tmp_path)

    assert len(examples) == 1
    assert examples[0].text == "Tortilla de calabacín"
    assert examples[0].day == "martes"


def test_safe_examples_removes_repeated_dishes(tmp_path: Path) -> None:
    write_plan(tmp_path)

    examples = safe_examples(MealType.BREAKFAST, Profile(), tmp_path)

    assert len(examples) == 1


def test_real_examples_have_dishes_for_every_meal_type() -> None:
    for meal_type in [MealType.BREAKFAST, MealType.LUNCH, MealType.DINNER]:
        assert load_examples(meal_type), f"no {meal_type} examples in data/examples/"


def write_tagged_plan(folder: Path, plan_id: str, tags: list[str], text: str) -> None:
    """A one-dish plan with tags, like the reviewed plans in data/examples/."""

    plan = {
        "plan_id": plan_id,
        "tags": tags,
        "season": "winter",
        "days": [{"day": "lunes", "meals": [{"meal_type": "breakfast", "text": text}]}],
    }
    (folder / f"{plan_id}.json").write_text(json.dumps(plan), encoding="utf-8")


def test_dish_from_a_plan_tagged_for_the_allergy_is_kept(tmp_path: Path) -> None:
    write_tagged_plan(tmp_path, "T010", ["gluten"], "Tostada s/g con tomate")
    write_tagged_plan(tmp_path, "T011", [], "Tostada integral con tomate")

    examples = safe_examples(MealType.BREAKFAST, Profile(allergies=["gluten"]), tmp_path)

    assert [e.plan_id for e in examples] == ["T010"]


def test_lactose_free_plan_does_not_cover_a_milk_allergy(tmp_path: Path) -> None:
    write_tagged_plan(tmp_path, "T012", ["lactosa"], "Tostada con queso s/l")

    assert safe_examples(MealType.BREAKFAST, Profile(allergies=["leche"]), tmp_path) == []
    assert safe_examples(MealType.BREAKFAST, Profile(allergies=["lactosa"]), tmp_path) != []


def test_tag_skips_only_its_allergy_not_others_or_dislikes(tmp_path: Path) -> None:
    write_tagged_plan(tmp_path, "T013", ["gluten"], "Tostada s/g con nueces y tomate")

    nuts = Profile(allergies=["gluten", "frutos secos"])
    tomato = Profile(allergies=["gluten"], dislikes=["tomate"])

    assert safe_examples(MealType.BREAKFAST, nuts, tmp_path) == []
    assert safe_examples(MealType.BREAKFAST, tomato, tmp_path) == []
