"""Build data/ingredients/ingredients.json (D17) from Open Food Facts, LanguaL (via BEDCA) and
manual overrides.

Run it locally when the sources change. It is not part of the API.
Open Food Facts ingredients taxonomy: © Open Food Facts contributors, ODbL.
"""

import argparse
import csv
import json
import re
from pathlib import Path

from pydantic import BaseModel, Field

from app.domain.validation import dislike_variants, normalize

DATA_DIR = Path(__file__).parent.parent / "data"
DEFAULT_BEDCA = DATA_DIR / "bedca" / "foods.json"
DEFAULT_LANGUAL_MAP = DATA_DIR / "ingredients" / "langual_allergens.json"
DEFAULT_OVERRIDES = DATA_DIR / "ingredients" / "overrides.json"
DEFAULT_OUT = DATA_DIR / "ingredients" / "ingredients.json"
DEFAULT_REVIEW = DATA_DIR / "ingredients" / "needs_review.csv"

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


class AllergenSource(BaseModel):
    """One allergen of an ingredient and where we got it from."""

    family: str  # our family name, e.g. "crustaceos"
    source: str  # "off" (Open Food Facts), "langual" (BEDCA) or "manual"


class IngredientRow(BaseModel):
    """One row of data/ingredients/ingredients.json."""

    id: str
    names_es: list[str]
    allergens: list[AllergenSource] = Field(default_factory=list)
    bedca_id: str | None = None
    review_status: str = "auto"  # "auto", "needs_review" or "manual"
    # "free from" versions that exist for this food, e.g. ["gluten"] for galleta (galleta sin
    # gluten). Set by manual overrides; used by the validator's free_from check (phase 2).
    allowed_free_from: list[str] = Field(default_factory=list)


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


def rows_from_off(nodes: dict[str, OffNode]) -> list[IngredientRow]:
    """Open Food Facts nodes with a Spanish name -> table rows with their inherited allergens."""

    rows: list[IngredientRow] = []

    for node in nodes.values():
        if not node.names_es:
            continue

        allergens: list[AllergenSource] = []
        for family in to_families(inherited_allergens(node.id, nodes)):
            allergens.append(AllergenSource(family=family, source="off"))

        rows.append(IngredientRow(id=node.id, names_es=node.names_es, allergens=allergens))

    return rows


def name_key(name: str) -> str:
    """Lowercase, no accents, single spaces: 'Leche  de Cabra' -> 'leche de cabra'."""

    return " ".join(normalize(name).split())


def add_allergen(row: IngredientRow, family: str, source: str) -> None:
    """Add one allergen to a row unless the same family from the same source is already there."""

    for allergen in row.allergens:
        if allergen.family == family and allergen.source == source:
            return

    row.allergens.append(AllergenSource(family=family, source=source))


def families_from(row: IngredientRow, source: str) -> list[str]:
    """The families a single source gives to a row, e.g. only the 'langual' ones."""

    families: list[str] = []

    for allergen in row.allergens:
        if allergen.source == source and allergen.family not in families:
            families.append(allergen.family)

    return families


def langual_families(food: dict, mapping: dict) -> list[str]:
    """Allergen families of one BEDCA food from its LanguaL codes.

    The source code (facet B) gives most families: wheat -> gluten, tuna -> fish.
    Milk and egg depend on the part (facet C): cow + MILK -> dairy, but cow meat is not an allergen,
    and coconut + MILK (coconut milk) is not dairy.
    """

    families: list[str] = []
    source_code = food.get("source_code") or ""
    part_code = food.get("part_code") or ""

    source = mapping["by_source"].get(source_code)
    if source is not None:
        for family in source["families"]:
            if family not in families:
                families.append(family)

    if part_code in mapping["milk_parts"] and source_code in mapping["mammal_sources"]:
        if "lacteos" not in families:
            families.append("lacteos")

    if part_code in mapping["egg_parts"] and "huevo" not in families:
        families.append("huevo")

    return families


def merge_bedca(rows: list[IngredientRow], foods: list[dict], mapping: dict) -> list[IngredientRow]:
    """Add the LanguaL allergens of each BEDCA food to the row with the same Spanish name.

    A food matches a row when its full name, or the part before the first comma
    ('Bacalao, salado, crudo' -> 'bacalao'), is one of the row's names. Singular forms of that
    part are tried too ('Galletas' -> 'galleta').
    Foods without a match become rows of their own ('bedca:<id>').
    """

    by_name: dict[str, IngredientRow] = {}
    for row in rows:
        for name in row.names_es:
            by_name.setdefault(name_key(name), row)

    result = list(rows)

    for food in foods:
        full = name_key(food["name_es"])
        base = name_key(food["name_es"].split(",")[0])

        row = by_name.get(full) or by_name.get(base)
        if row is None:
            # 'Galletas, con chocolate' -> try 'galleta' too, so plurals join the singular row
            for variant in dislike_variants(base):
                if variant in by_name:
                    row = by_name[variant]
                    break
        if row is None:
            names = [food["name_es"].split(",")[0].strip()]
            if food["name_es"] != names[0]:
                names.append(food["name_es"])
            row = IngredientRow(id=f"bedca:{food['id']}", names_es=names, bedca_id=food["id"])
            result.append(row)
            by_name[full] = row
            by_name[base] = row
        elif row.bedca_id is None:
            row.bedca_id = food["id"]

        for family in langual_families(food, mapping):
            add_allergen(row, family, "langual")

    return result


def mark_review(rows: list[IngredientRow]) -> None:
    """needs_review when Open Food Facts and LanguaL both know an ingredient but disagree.

    Example: bread -> Open Food Facts gives no allergen, LanguaL gives gluten (wheat).
    The row keeps the union of both (safe side); the nutritionist confirms it.
    """

    for row in rows:
        known_by_off = not row.id.startswith(("bedca:", "manual:"))
        known_by_langual = row.bedca_id is not None
        if not (known_by_off and known_by_langual):
            continue

        if sorted(families_from(row, "off")) != sorted(families_from(row, "langual")):
            row.review_status = "needs_review"


def apply_overrides(rows: list[IngredientRow], overrides: list[dict]) -> list[IngredientRow]:
    """Manual corrections win over Open Food Facts and LanguaL.

    Each correction finds every row that has one of its names, and then:
    - "allergens" (optional): replaces the row's allergens. An empty list is a real decision
      ('nutmeg: no allergen'), not missing data.
    - "allowed_free_from" (optional): the 'free from' versions that exist ('galleta' -> ['gluten']).
    - its names are added to the row as synonyms ('tahina' joins the sesame paste row).
    A correction with allergens that matches no row becomes a new row ('manual:<name>').
    One with only allowed_free_from that matches no row is reported and skipped: creating a row
    without allergens would wrongly say the food has none.
    """

    result = list(rows)

    for override in overrides:
        keys: list[str] = []
        for name in override["names_es"]:
            keys.append(name_key(name))

        has_allergens = "allergens" in override
        manual: list[AllergenSource] = []
        for family in override.get("allergens", []):
            manual.append(AllergenSource(family=family, source="manual"))
        free_from = list(override.get("allowed_free_from", []))

        matched = False
        for row in result:
            row_keys: list[str] = []
            for name in row.names_es:
                row_keys.append(name_key(name))

            if not any(key in row_keys for key in keys):
                continue

            matched = True
            if has_allergens:
                row.allergens = list(manual)
                row.review_status = "manual"
            for family in free_from:
                if family not in row.allowed_free_from:
                    row.allowed_free_from.append(family)
            for name in override["names_es"]:
                if name_key(name) not in row_keys:
                    row.names_es.append(name)
                    row_keys.append(name_key(name))

        if matched:
            continue

        if not has_allergens:
            print(f"Override skipped, no row named {override['names_es']}")
            continue

        new_row = IngredientRow(
            id=f"manual:{keys[0]}",
            names_es=list(override["names_es"]),
            allergens=list(manual),
            review_status="manual",
            allowed_free_from=free_from,
        )
        result.append(new_row)

    return result


def write_table(rows: list[IngredientRow], out: Path) -> None:
    """data/ingredients/ingredients.json, rows sorted by id so diffs stay small."""

    data = []
    for row in sorted(rows, key=lambda r: r.id):
        data.append(row.model_dump())

    document = {
        "_about": "Ingredient -> allergen families (D17). Built by scripts/build_ingredients.py "
        "from Open Food Facts, LanguaL codes in BEDCA and manual overrides. Do not edit by hand.",
        "_license": "Derived from the Open Food Facts ingredients taxonomy (© Open Food Facts "
        "contributors), published under the Open Database License (ODbL). BEDCA data: "
        "AESAN/BEDCA Base de Datos Española de Composición de Alimentos.",
        "rows": data,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def write_review_list(rows: list[IngredientRow], out: Path) -> int:
    """CSV for the nutritionist: rows where the sources disagree. Returns how many rows."""

    count = 0
    with out.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            ["id", "nombres", "según Open Food Facts", "según BEDCA (LanguaL)", "comentario"]
        )
        for row in sorted(rows, key=lambda r: r.id):
            if row.review_status != "needs_review":
                continue
            writer.writerow(
                [
                    row.id,
                    ", ".join(row.names_es[:4]),
                    ", ".join(families_from(row, "off")) or "ninguno",
                    ", ".join(families_from(row, "langual")) or "ninguno",
                    "",
                ]
            )
            count += 1

    return count


def print_summary(rows: list[IngredientRow]) -> None:
    """Counts only: rows by review status and by source, rows per family."""

    per_status: dict[str, int] = {}
    per_source: dict[str, int] = {}
    per_family: dict[str, int] = {}
    with_allergens = 0

    for row in rows:
        per_status[row.review_status] = per_status.get(row.review_status, 0) + 1
        origin = row.id.split(":")[0] if ":" in row.id else "off"
        per_source[origin] = per_source.get(origin, 0) + 1
        families: list[str] = []
        for allergen in row.allergens:
            if allergen.family not in families:
                families.append(allergen.family)
        if families:
            with_allergens += 1
        for family in families:
            per_family[family] = per_family.get(family, 0) + 1

    print(f"Rows: {len(rows)}  (by origin: {per_source})")
    print(f"Review status: {per_status}")
    print(f"Rows with at least one allergen: {with_allergens}")
    for family in sorted(per_family):
        print(f"  {family}: {per_family[family]}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--off-ingredients", type=Path, required=True, help="Open Food Facts ingredients.txt"
    )
    parser.add_argument("--bedca", type=Path, default=DEFAULT_BEDCA, help="data/bedca/foods.json")
    parser.add_argument("--langual-map", type=Path, default=DEFAULT_LANGUAL_MAP)
    parser.add_argument("--overrides", type=Path, default=DEFAULT_OVERRIDES)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--review-out", type=Path, default=DEFAULT_REVIEW)
    args = parser.parse_args()

    nodes = parse_taxonomy(args.off_ingredients.read_text(encoding="utf-8"))
    foods = json.loads(args.bedca.read_text(encoding="utf-8"))
    mapping = json.loads(args.langual_map.read_text(encoding="utf-8"))
    overrides = json.loads(args.overrides.read_text(encoding="utf-8"))["rows"]

    rows = rows_from_off(nodes)
    rows = merge_bedca(rows, foods, mapping)
    mark_review(rows)
    rows = apply_overrides(rows, overrides)

    write_table(rows, args.out)
    review_count = write_review_list(rows, args.review_out)
    print_summary(rows)
    print(f"Wrote {args.out} and {args.review_out} ({review_count} rows to review)")


if __name__ == "__main__":
    main()
