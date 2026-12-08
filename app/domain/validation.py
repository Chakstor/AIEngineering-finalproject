import unicodedata
from typing import Literal

from pydantic import BaseModel

from app.domain.models import MealOption, Profile

# Temporary keyword map. Will be replaced by BEDCA allergen families (see D17).
# Keys and keywords are normalized: lowercase, no accents.
ALLERGEN_KEYWORDS: dict[str, list[str]] = {
    "frutos secos": [
        "nuez",
        "nueces",
        "almendra",
        "avellana",
        "anacardo",
        "pistacho",
        "cacahuete",
        "mani",
        "pinon",
        "macadamia",
        "pecana",
    ],
    "lacteos": ["leche", "yogur", "queso", "nata", "mantequilla", "kefir", "requeson"],
    "marisco": [
        "marisco",
        "gamba",
        "langostino",
        "mejillon",
        "almeja",
        "calamar",
        "pulpo",
        "sepia",
        "cangrejo",
        "berberecho",
    ],
    "pescado": ["pescado", "merluza", "salmon", "atun", "bacalao", "sardina", "boqueron"],
    "huevo": ["huevo", "clara", "yema", "mayonesa", "tortilla"],
    "gluten": [
        "gluten",
        "trigo",
        "pan",
        "pasta",
        "harina",
        "cebada",
        "centeno",
        "cuscus",
        "seitan",
    ],
}


class Violation(BaseModel):
    """A rule from the profile that an option breaks."""

    option_title: str
    kind: Literal["allergy", "dislike"]
    rule: str
    matched: str


def normalize(text: str) -> str:
    """Lowercase and remove accents: 'Lácteos' -> 'lacteos'."""
    decomposed = unicodedata.normalize("NFD", text.lower().strip())
    return "".join(char for char in decomposed if unicodedata.category(char) != "Mn")


def keywords_for_allergy(allergy: str) -> list[str]:
    """Known allergy -> its keywords. Unknown allergy -> the word itself."""
    key = normalize(allergy)
    return ALLERGEN_KEYWORDS.get(key, [key])


def singular(term: str) -> str:
    """Naive singular for spanish dislikes: 'caldos' -> 'caldo'."""
    word = normalize(term)
    return word[:-1] if word.endswith("s") else word


def option_text(option: MealOption) -> str:
    """Everything we check in an option: title and ingredient names, normalized"""
    parts = [option.title]
    for ingredient in option.ingredients:
        parts.append(ingredient.name)
    return normalize(" ".join(parts))


def find_violations(option: MealOption, profile: Profile) -> list[Violation]:
    """Return every allergy or dislike rule that this option breaks."""
    text = option_text(option)
    violations: list[Violation] = []

    for allergy in profile.allergies:
        for keyword in keywords_for_allergy(allergy):
            if keyword in text:
                violations.append(
                    Violation(
                        option_title=option.title, kind="allergy", rule=allergy, matched=keyword
                    )
                )
                break

    for dislike in profile.dislikes:
        term = singular(dislike)
        if term in text:
            violations.append(
                Violation(option_title=option.title, kind="dislike", rule=dislike, matched=term)
            )

    return violations


def split_valid(
    options: list[MealOption], profile: Profile
) -> tuple[list[MealOption], list[Violation]]:
    """Separate options that pass every rule from the violations of those that don't."""
    valid: list[MealOption] = []
    rejected: list[Violation] = []

    for option in options:
        violations = find_violations(option, profile)
        if violations:
            rejected.extend(violations)
        else:
            valid.append(option)

    return valid, rejected
