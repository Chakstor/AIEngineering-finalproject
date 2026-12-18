"""Real menu examples (CAG): the nutritionist's dishes, shown to the LLM as a style reference."""

import json
from pathlib import Path

from pydantic import BaseModel

from app.domain.models import MealType, Profile
from app.domain.validation import find_violations_in_text

EXAMPLES_DIR = Path(__file__).resolve().parents[2] / "data" / "examples"


class MenuExample(BaseModel):
    """One dish from a real plan, with where it comes from (used later for citations)."""

    plan_id: str
    day: str
    text: str


def load_examples(meal_type: MealType, examples_dir: Path = EXAMPLES_DIR) -> list[MenuExample]:
    """Every dish of this meal type in the example plans."""

    examples: list[MenuExample] = []

    for path in sorted(examples_dir.glob("*.json")):
        plan = json.loads(path.read_text(encoding="utf-8"))

        for day in plan["days"]:
            for meal in day["meals"]:
                if meal["meal_type"] == meal_type:
                    example = MenuExample(
                        plan_id=plan["plan_id"], day=day["day"], text=meal["text"]
                    )
                    examples.append(example)

    return examples


def safe_examples(
    meal_type: MealType, profile: Profile, examples_dir: Path = EXAMPLES_DIR
) -> list[MenuExample]:
    """Examples of this meal type that break none of the profile's rules, without repeats."""

    result: list[MenuExample] = []
    seen_texts: list[str] = []

    for example in load_examples(meal_type, examples_dir):
        if example.text in seen_texts:
            continue

        title = f"{example.plan_id} {example.day}"
        if find_violations_in_text(example.text, title, profile):
            continue

        seen_texts.append(example.text)
        result.append(example)

    return result
