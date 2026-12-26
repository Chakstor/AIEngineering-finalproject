from typing import Literal

from pydantic import BaseModel

from app.domain.ingredients import find_ingredient
from app.domain.models import Ingredient, MealOption, Profile
from app.domain.text import normalize, word_variants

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
        "tostada",
        "biscote",
        "bocadillo",
        "sandwich",
        "wasa",
        "pizza",
        "picatoste",
        "croissant",
        "magdalena",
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
    "lupino": ["altramuces"],
    "camaron": ["crustaceos"],
    "camarones": ["crustaceos"],
}

# Words for a whole family. A dish with "frutos secos" may contain any tree nut, so a specific
# allergy (pistacho) must also reject them (the nutritionist's rule: allergic to pistachio only
# can still eat almonds, but not an unspecified mix).
GENERIC_TERMS: dict[str, list[str]] = {
    "frutos de cascara": ["frutos secos", "fruto seco", "frutos de cascara", "fruto de cascara"],
    "crustaceos": ["marisco"],
    "moluscos": ["marisco"],
    "pescado": ["pescado", "pez", "peces"],
}

# A "free from" version only satisfies some allergies: lactose-free dairy is fine for lactose
# intolerance, never for a milk allergy; gluten-free is not wheat-free (D21).
FREE_FROM_ALLERGIES: dict[str, list[str]] = {
    "gluten": ["gluten", "celiaquia"],
    "lactosa": ["lactosa"],
}

# How a "free from" version may be written inside the name ('pan sin gluten').
FREE_FROM_PHRASES: dict[str, list[str]] = {
    "gluten": ["sin gluten", "s/g", "libre de gluten"],
    "lactosa": ["sin lactosa", "s/l", "libre de lactosa", "deslactosada", "deslactosado"],
}


def free_from_allowed(profile: Profile) -> list[str]:
    """'Free from' versions that are safe for this profile: ['gluten'] for a gluten allergy.

    Used by the prompt to tell the model which adapted foods it may propose.
    """

    allowed: list[str] = []

    for value, allergies in FREE_FROM_ALLERGIES.items():
        for allergy in profile.allergies:
            if normalize(allergy) in allergies and value not in allowed:
                allowed.append(value)

    return allowed


class Violation(BaseModel):
    """A rule from the profile that an option breaks."""

    option_title: str
    kind: Literal["allergy", "dislike"]
    rule: str
    matched: str


def families_of_food(food: str) -> list[str]:
    """Families whose keyword list has this food or one of its forms: 'pistachos' -> nuts."""

    variants = word_variants(food)
    families: list[str] = []

    for family, keywords in FAMILY_KEYWORDS.items():
        for variant in variants:
            if variant in keywords and family not in families:
                families.append(family)

    return families


def keywords_for_allergy(allergy: str) -> list[str]:
    """What to look for in a dish for one allergy.

    Family allergy ('frutos secos', 'marisco'): every keyword of its families.
    Specific food ('pistacho', 'gamba'): the food in singular and plural, plus the generic terms
    of its family ('frutos secos', 'marisco'), which may contain it. Not the rest of the family.
    """

    label = normalize(allergy)
    families = ALLERGY_ALIASES.get(label)

    keywords: list[str] = []

    if families is not None:
        for family in families:
            for keyword in FAMILY_KEYWORDS[family]:
                if keyword not in keywords:
                    keywords.append(keyword)
        return keywords

    for variant in word_variants(label):
        keywords.append(variant)

    for family in families_of_food(label):
        for term in GENERIC_TERMS.get(family, []):
            if term not in keywords:
                keywords.append(term)

    return keywords


def option_text(option: MealOption) -> str:
    """Everything we check in an option: title and ingredient names, normalized"""

    parts = [option.title]
    for ingredient in option.ingredients:
        parts.append(ingredient.name)
    return normalize(" ".join(parts))


def first_keyword(keywords: list[str], text: str) -> str | None:
    """The first keyword that appears in an already normalized text, or None."""

    for keyword in keywords:
        if keyword in text:
            return keyword

    return None


def dislike_violations(text: str, title: str, profile: Profile) -> list[Violation]:
    """Dislikes are checked on the whole text, with singular and plural forms."""

    normalized = normalize(text)
    violations: list[Violation] = []

    for dislike in profile.dislikes:
        matched = first_keyword(word_variants(dislike), normalized)
        if matched:
            violations.append(
                Violation(option_title=title, kind="dislike", rule=dislike, matched=matched)
            )

    return violations


def find_violations_in_text(text: str, title: str, profile: Profile) -> list[Violation]:
    """Keywords only, for free text with no ingredient list (menu examples)."""

    normalized = normalize(text)
    violations: list[Violation] = []

    for allergy in profile.allergies:
        matched = first_keyword(keywords_for_allergy(allergy), normalized)
        if matched:
            violations.append(
                Violation(option_title=title, kind="allergy", rule=allergy, matched=matched)
            )

    violations.extend(dislike_violations(text, title, profile))
    return violations


def base_name(ingredient: Ingredient) -> str:
    """The food without its 'free from' words, only for the versions the model declared:
    'pan sin gluten' with free_from=['gluten'] -> 'pan'."""

    name = normalize(ingredient.name)
    for value in ingredient.free_from:
        for phrase in FREE_FROM_PHRASES.get(value, []):
            name = name.replace(phrase, "")

    return " ".join(name.split())


def is_safe_free_from(allergy: str, free_from: list[str], entries: list) -> bool:
    """True if a declared 'free from' version covers this allergy and the table says it exists."""

    label = normalize(allergy)

    for value in free_from:
        if label not in FREE_FROM_ALLERGIES.get(value, []):
            continue
        for entry in entries:
            if value in entry.allowed_free_from:
                return True

    return False


def allergy_in_ingredient(allergy: str, ingredient: Ingredient) -> str | None:
    """Why this ingredient breaks this allergy (the matched word), or None if it does not."""

    name = base_name(ingredient)
    match = find_ingredient(name)

    # Not in the table: keywords are the safety net (free_from cannot be checked).
    if match.status == "unknown":
        return first_keyword(keywords_for_allergy(allergy), normalize(ingredient.name))

    # A declared 'free from' version that the table allows ('pan' + ['gluten']).
    if is_safe_free_from(allergy, ingredient.free_from, match.entries):
        return None

    label = normalize(allergy)
    allergy_families = ALLERGY_ALIASES.get(label)

    # Family allergy ('frutos secos'): does any row of the ingredient belong to that family?
    if allergy_families is not None:
        for entry in match.entries:
            for family in entry.families:
                if family in allergy_families:
                    return match.matched_name
        return None

    # Specific food ('pistacho'): the same food, or a generic term of its family.
    food = find_ingredient(allergy)
    food_families = families_of_food(label)

    if food.status == "found":
        food_ids: list[str] = []
        for entry in food.entries:
            food_ids.append(entry.id)
            for family in entry.families:
                if family not in food_families:
                    food_families.append(family)
        for entry in match.entries:
            if entry.id in food_ids:
                return match.matched_name
    else:
        matched = first_keyword(word_variants(label), name)
        if matched:
            return matched

    for family in food_families:
        matched = first_keyword(GENERIC_TERMS.get(family, []), name)
        if matched:
            return matched

    return None


def title_violation(allergy: str, option: MealOption) -> str | None:
    """An allergy keyword in the title that no listed ingredient explains: the model may have
    left an ingredient out ('Ensalada con nueces' with no nuts in the list).

    An ingredient explains its own name and every synonym of its row in the table:
    'Tostada s/g con aguacate' with 'pan' in the list is fine, because 'tostada' is a synonym
    of 'pan'. The ingredient itself is then checked with the table as usual.
    """

    title = normalize(option.title)
    names: list[str] = []
    for ingredient in option.ingredients:
        names.append(normalize(ingredient.name))
        match = find_ingredient(base_name(ingredient))
        for entry in match.entries:
            for synonym in entry.names_es:
                names.append(normalize(synonym))
        # 'Porridge de avena sin gluten': drop the words of a version an ingredient declares
        for value in ingredient.free_from:
            for phrase in FREE_FROM_PHRASES.get(value, []):
                title = title.replace(phrase, "")

    for keyword in keywords_for_allergy(allergy):
        if keyword not in title:
            continue
        explained = False
        for name in names:
            if keyword in name:
                explained = True
        if not explained:
            return keyword

    return None


def find_violations(option: MealOption, profile: Profile) -> list[Violation]:
    """Allergies: the title with keywords (safety net) and each ingredient with the table.
    Dislikes: the whole text."""

    violations: list[Violation] = []

    for allergy in profile.allergies:
        matched = title_violation(allergy, option)
        if matched is None:
            for ingredient in option.ingredients:
                matched = allergy_in_ingredient(allergy, ingredient)
                if matched:
                    break
        if matched:
            violations.append(
                Violation(option_title=option.title, kind="allergy", rule=allergy, matched=matched)
            )

    violations.extend(dislike_violations(option_text(option), option.title, profile))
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
