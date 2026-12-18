import unicodedata
from typing import Literal

from pydantic import BaseModel

from app.domain.models import MealOption, Profile

# Provisional keyword safety net (see D17).
# The ingredient table replaces it as the main check in phase 2.
# Everything is normalized: lowercase, no accents.

# The 14 EU allergen families (Reg. 1169/2011, Annex II) and their keywords.
FAMILY_KEYWORDS: dict[str, list[str]] = {
    "gluten": [
        "gluten",
        "trigo",
        "espelta",
        "kamut",
        "cebada",
        "centeno",
        "avena",
        "pan",
        "pasta",
        "harina",
        "semola",
        "cuscus",
        "bulgur",
        "seitan",
        "galleta",
        "bizcocho",
        "rebozado",
        "empanado",
        "escanda",
        "khorasan",
        "couscous",
    ],
    "crustaceos": [
        "marisco",
        "gamba",
        "langostino",
        "cigala",
        "bogavante",
        "langosta",
        "cangrejo",
        "necora",
        "centollo",
        "carabinero",
        "percebe",
        "camaron",
    ],
    "moluscos": [
        "marisco",
        "mejillon",
        "almeja",
        "berberecho",
        "calamar",
        "chipiron",
        "pulpo",
        "sepia",
        "ostra",
        "vieira",
        "navaja",
        "caracol",
    ],
    "huevo": [
        "huevo",
        "clara",
        "yema",
        "mayonesa",
        "tortilla",
        "alioli",
        "merengue",
        "flan",
        "ovoalbumina",
    ],
    "pescado": [
        "pescado",
        "merluza",
        "salmon",
        "atun",
        "bacalao",
        "sardina",
        "boqueron",
        "anchoa",
        "caballa",
        "lubina",
        "dorada",
        "rape",
        "trucha",
        "bonito",
        "surimi",
        "pez",
        "peces",
    ],
    "cacahuete": ["cacahuete", "cacahuate", "mani"],
    "soja": ["soja", "soya", "tofu", "tempeh", "edamame", "miso", "tamari"],
    "lacteos": [
        "leche",
        "lacteo",
        "yogur",
        "queso",
        "nata",
        "mantequilla",
        "kefir",
        "requeson",
        "cuajada",
        "bechamel",
        "natillas",
        "helado",
        "caseina",
        "caseinato",
        "lactosuero",
        "whey",
    ],
    "frutos de cascara": [
        "frutos secos",
        "nuez",
        "nueces",
        "almendra",
        "avellana",
        "anacardo",
        "pistacho",
        "pinon",
        "macadamia",
        "pecana",
        "mazapan",
        "turron",
        "fruto seco",
        "fruto de cascara",
        "frutos de cascara",
        "pacana",
        "maranon",
    ],
    "apio": ["apio"],
    "mostaza": ["mostaza", "mustard"],
    "sesamo": ["sesamo", "tahini", "tahin", "hummus", "ajonjoli"],
    "sulfitos": ["sulfito", "vino", "vinagre", "dioxido de azufre", "anhidrido sulfuroso"],
    "altramuces": ["altramuz", "altramuces", "lupino", "lupin"],
}

# How a person may write an allergy -> which families it covers.
ALLERGY_ALIASES: dict[str, list[str]] = {
    "gluten": ["gluten"],
    "celiaquia": ["gluten"],
    "trigo": ["gluten"],
    "crustaceos": ["crustaceos"],
    "moluscos": ["moluscos"],
    "marisco": ["crustaceos", "moluscos"],
    "huevo": ["huevo"],
    "huevos": ["huevo"],
    "pescado": ["pescado"],
    "cacahuete": ["cacahuete"],
    "cacahuetes": ["cacahuete"],
    "mani": ["cacahuete"],
    "soja": ["soja"],
    "soya": ["soja"],
    "lacteos": ["lacteos"],
    "leche": ["lacteos"],
    "lactosa": ["lacteos"],
    "frutos secos": ["frutos de cascara", "cacahuete"],
    "frutos de cascara": ["frutos de cascara"],
    "apio": ["apio"],
    "mostaza": ["mostaza"],
    "sesamo": ["sesamo"],
    "sulfitos": ["sulfitos"],
    "altramuces": ["altramuces"],
    "altramuz": ["altramuces"],
    "ajonjoli": ["sesamo"],
    "fruto seco": ["frutos de cascara", "cacahuete"],
    "nuez": ["frutos de cascara"],
    "nueces": ["frutos de cascara"],
    "lupino": ["altramuces"],
    "camaron": ["crustaceos"],
    "camarones": ["crustaceos"],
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
    """Allergy label -> keywords of every family it covers. Unknown label -> the word itself."""

    label = normalize(allergy)
    families = ALLERGY_ALIASES.get(label)

    if families is None:
        return [label]

    keywords: list[str] = []
    for family in families:
        for keyword in FAMILY_KEYWORDS[family]:
            if keyword not in keywords:
                keywords.append(keyword)

    return keywords


def dislike_variants(dislike: str) -> list[str]:
    """The dislike as written plus likely singular/plural forms: 'nueces' -> nueces, nuez, nuec."""

    word = normalize(dislike)
    candidates = [word]

    if word.endswith("ces"):
        candidates.append(word[:-3] + "z")  # nueces -> nuez
    if word.endswith("es"):
        candidates.append(word[:-2])  # champinones -> champinon
    if word.endswith("s"):
        candidates.append(word[:-1])  # uvas -> uva
    if word.endswith("z") and len(word) >= 4:
        candidates.append(word[:-1] + "c")  # nuez -> nuec (finds 'nueces') not 'pez' -> 'pec'

    variants: list[str] = []
    for candidate in candidates:
        if len(candidate) >= 3 and candidate not in variants:
            variants.append(candidate)

    return variants


def option_text(option: MealOption) -> str:
    """Everything we check in an option: title and ingredient names, normalized"""

    parts = [option.title]
    for ingredient in option.ingredients:
        parts.append(ingredient.name)
    return normalize(" ".join(parts))


def find_violations_in_text(text: str, title: str, profile: Profile) -> list[Violation]:
    """Return every allergy or dislike rule broken by a piece of text (option or menu example)."""

    normalized = normalize(text)
    violations: list[Violation] = []

    for allergy in profile.allergies:
        for keyword in keywords_for_allergy(allergy):
            if keyword in normalized:
                violations.append(
                    Violation(option_title=title, kind="allergy", rule=allergy, matched=keyword)
                )
                break

    for dislike in profile.dislikes:
        for variant in dislike_variants(dislike):
            if variant in normalized:
                violations.append(
                    Violation(option_title=title, kind="dislike", rule=dislike, matched=variant)
                )
                break

    return violations


def find_violations(option: MealOption, profile: Profile) -> list[Violation]:
    """Return every allergy or dislike rule that this option breaks."""

    return find_violations_in_text(option_text(option), option.title, profile)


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
