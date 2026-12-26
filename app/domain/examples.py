"""Real menu examples (CAG): the nutritionist's dishes, shown to the LLM as a style reference."""

import json
from pathlib import Path

from pydantic import BaseModel

from app.domain.models import MealType, Profile
from app.domain.text import normalize
from app.domain.validation import find_violations_in_text

EXAMPLES_DIR = Path(__file__).resolve().parents[2] / "data" / "examples"

# Allergy -> plan tag that guarantees it. Plan tags were checked against each menu with the
# nutritionist (D20): every dish of a 'gluten' plan is gluten-free, even 'Tostada s/g'.
# A 'lactosa' plan can have lactose-free cheese, so it never covers a milk allergy.
SAFE_PLAN_TAGS: dict[str, str] = {
    "gluten": "gluten",
    "celiaquia": "gluten",
    "lactosa": "lactosa",
    "frutos secos": "frutos_secos",
    "frutos de cascara": "frutos_secos",
}


class MenuExample(BaseModel):
    """One dish from a real plan, with where it comes from (used later for citations)."""

    plan_id: str
    day: str
    text: str
    plan_tags: list[str] = []


def load_examples(meal_type: MealType, examples_dir: Path = EXAMPLES_DIR) -> list[MenuExample]:
    """Every dish of this meal type in the example plans."""

    examples: list[MenuExample] = []

    for path in sorted(examples_dir.glob("*.json")):
        plan = json.loads(path.read_text(encoding="utf-8"))

        for day in plan["days"]:
            for meal in day["meals"]:
                if meal["meal_type"] == meal_type:
                    example = MenuExample(
                        plan_id=plan["plan_id"],
                        day=day["day"],
                        text=meal["text"],
                        plan_tags=plan.get("tags", []),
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
        if find_violations_in_text(example.text, title, uncovered_profile(profile, example)):
            continue

        seen_texts.append(example.text)
        result.append(example)

    return result


def uncovered_profile(profile: Profile, example: MenuExample) -> Profile:
    """The profile without the allergies that the example's plan tags already guarantee.

    A gluten allergy and a dish from a 'gluten' plan: the gluten check is skipped (the plan was
    reviewed), but other allergies and every dislike are still checked with keywords.
    """

    allergies: list[str] = []

    for allergy in profile.allergies:
        tag = SAFE_PLAN_TAGS.get(normalize(allergy))
        if tag is None or tag not in example.plan_tags:
            allergies.append(allergy)

    return profile.model_copy(update={"allergies": allergies})
