"""Build data/ingredients/ingredients.json (D17) from Open Food Facts, LanguaL (via BEDCA) and
manual overrides.

Run it locally when the sources change. It is not part of the API.
Open Food Facts ingredients taxonomy: © Open Food Facts contributors, ODbL.
"""

import re

from pydantic import BaseModel, Field

# Open Food Facts allergen id -> our family name (same names as FAMILY_KEYWORDS in validation.py).
OFF_ALLERGENS: dict[str, str] = {
    "gluten": "gluten",
    "crustaceans": "crustaceos",
    "eggs": "huevo",
    "fish": "pescado",
    "peanuts": "cacahuete",
    "soybeans": "soja",
    "milk": "lacteos",
    "nuts": "frutos de cascara",
    "celery": "apio",
    "mustard": "mostaza",
    "sesame-seeds": "sesamo",
    "sulphur-dioxide-and-sulphites": "sulfitos",
    "lupin": "altramuces",
    "molluscs": "moluscos",
}


class OffNode(BaseModel):
    """One ingredient of the Open Food Facts taxonomy."""

    id: str  # first English name, e.g. "shrimp"
    names_es: list[str] = Field(default_factory=list)
    parents: list[str] = Field(default_factory=list)
    # written on this node only, e.g. "crustaceans"
    allergens: list[str] = Field(default_factory=list)


def parse_entry(block: str) -> OffNode | None:
    """One taxonomy entry (the lines between two blank lines) -> OffNode.
    Returns None for blocks without an English name (e.g. the 'synonyms:' and 'stopwords:' blocks).
    """

    en_id = None
    names_es: list[str] = []
    parents: list[str] = []
    allergens: list[str] = []

    for raw_line in block.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        if line.startswith("<"):
            parents.append(line[1:].split(":", 1)[1].strip().lower())  # "< en: nut" -> "nut"
        elif line.startswith("en:") and en_id is None:
            en_id = line[3:].split(",")[0].strip().lower()  # "en: shrimp, prawn" -> "shrimp"
        elif line.startswith("es:"):
            for name in line[3:].split(","):
                if name.strip():
                    names_es.append(name.strip())
        elif line.startswith("allergens:en:"):
            for value in line.removeprefix("allergens:en:").split(","):
                allergens.append(value.strip().removeprefix("en:"))

    if en_id is None:
        return None

    return OffNode(id=en_id, names_es=names_es, parents=parents, allergens=allergens)


def parse_taxonomy(text: str) -> dict[str, OffNode]:
    """The whole ingredients.txt -> {id: OffNode}."""

    nodes: dict[str, OffNode] = {}

    for block in re.split(r"\n\s*\n", text):
        node = parse_entry(block)
        if node is not None:
            nodes[node.id] = node

    return nodes


def inherited_allergens(
    node_id: str, nodes: dict[str, OffNode], seen: list[str] | None = None
) -> list[str]:
    """Allergens of this node and all its ancestors: tiger prawn -> shrimp -> crustacean."""

    if seen is None:
        seen = []
    if node_id in seen or node_id not in nodes:
        return []
    seen.append(node_id)

    node = nodes[node_id]
    result = list(node.allergens)

    for parent in node.parents:
        for allergen in inherited_allergens(parent, nodes, seen):
            if allergen not in result:
                result.append(allergen)

    return result


def to_families(off_allergens: list[str]) -> list[str]:
    """Open Food Facts allergen ids -> our family names. Unknown ids are ignored."""

    families: list[str] = []

    for off_id in off_allergens:
        family = OFF_ALLERGENS.get(off_id)
        if family is not None and family not in families:
            families.append(family)

    return families
