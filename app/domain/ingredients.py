"""Ingredient table (D17): find an ingredient name in data/ingredients/ingredients.json."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from app.domain.validation import dislike_variants, normalize

TABLE_PATH = Path(__file__).resolve().parents[2] / "data" / "ingredients" / "ingredients.json"


class IngredientEntry(BaseModel):
    """One row of the ingredient table, with only what the app needs."""

    id: str
    names_es: list[str]
    families: list[str] = Field(default_factory=list)  # e.g. ["gluten"]
    allowed_free_from: list[str] = Field(default_factory=list)  # e.g. ["gluten"]
    review_status: str = "auto"


class IngredientMatch(BaseModel):
    """The answer to 'what is this ingredient?'."""

    query: str
    status: Literal["found", "unknown"]
    matched_name: str | None = None
    entries: list[IngredientEntry] = Field(default_factory=list)


def name_key(name: str) -> str:
    """Lowercase, no accents, single spaces: 'Leche  de Cabra' -> 'leche de cabra'."""

    return " ".join(normalize(name).split())


def load_entries(path: Path) -> list[IngredientEntry]:
    """Read the table file. Allergen sources are collapsed into a plain list of families."""

    data = json.loads(path.read_text(encoding="utf-8"))
    entries: list[IngredientEntry] = []

    for row in data["rows"]:
        families: list[str] = []
        for allergen in row["allergens"]:
            if allergen["family"] not in families:
                families.append(allergen["family"])

        entry = IngredientEntry(
            id=row["id"],
            names_es=row["names_es"],
            families=families,
            allowed_free_from=row.get("allowed_free_from", []),
            review_status=row["review_status"],
        )
        entries.append(entry)

    return entries


def build_index(entries: list[IngredientEntry]) -> dict[str, list[IngredientEntry]]:
    """name -> rows with that name. A list, because two rows can share a name."""

    index: dict[str, list[IngredientEntry]] = {}

    for entry in entries:
        for name in entry.names_es:
            key = name_key(name)
            if key not in index:
                index[key] = []
            if entry not in index[key]:
                index[key].append(entry)

    return index


@lru_cache
def default_index() -> dict[str, list[IngredientEntry]]:
    """The real table, read once and kept in memory."""

    return build_index(load_entries(TABLE_PATH))


def find_ingredient(
    name: str, index: dict[str, list[IngredientEntry]] | None = None
) -> IngredientMatch:
    """Find a name in the table: as written first, then its singular forms (galletas -> galleta)."""

    if index is None:
        index = default_index()

    candidates = [name_key(name)]
    for variant in dislike_variants(name):
        if variant not in candidates:
            candidates.append(variant)

    for candidate in candidates:
        entries = index.get(candidate)
        if entries:
            return IngredientMatch(
                query=name, status="found", matched_name=candidate, entries=list(entries)
            )

    return IngredientMatch(query=name, status="unknown")
