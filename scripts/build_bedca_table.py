"""Build data/bedca/foods.json from the raw BEDCA XML files.

Run it locally when the sources change. It is not part of the API.
Source: AESAN/BEDCA Base de Datos Española de Composición de Alimentos (cite it when reusing).
"""

import argparse
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from pydantic import BaseModel

DEFAULT_OUT = Path(__file__).parent.parent / "data" / "bedca" / "foods.json"

# BEDCA component id -> our field name. Values are per 100 g of edible portion.
NUTRIENT_IDS: dict[str, str] = {
    "409": "energy_kj",
    "416": "protein_g",
    "410": "fat_g",
    "53": "carbs_g",
    "446": "sugars_g",
    "307": "fiber_g",
    "323": "sodium_mg",
    "317": "calcium_mg",
    "319": "iron_mg",
}

# LanguaL terms end with their own code, e.g. "SOYBEAN [B1452]". We remove that part.
CODE_SUFFIX = re.compile(r"\s*\[[A-Z0-9]+\]\s*$")


class Nutrients(BaseModel):
    """Per 100 g of edible portion. None means BEDCA has no value (not zero)."""

    energy_kcal: float | None = None
    protein_g: float | None = None
    fat_g: float | None = None
    carbs_g: float | None = None
    sugars_g: float | None = None
    fiber_g: float | None = None
    sodium_mg: float | None = None
    calcium_mg: float | None = None
    iron_mg: float | None = None


class BedcaFood(BaseModel):
    id: str
    name_es: str
    name_en: str | None
    scientific_name: str | None
    group: str | None
    source_code: str | None
    source: str | None
    part_code: str | None
    part: str | None
    langual: list[str]
    nutrients: Nutrients


def load_langual_terms(path: Path) -> dict[str, str]:
    """LanguaL numerical index file -> {code: description}."""
    terms: dict[str, str] = {}
    with path.open(encoding="latin-1") as file:
        next(file)  # skip the header line ("code  term")
        for line in file:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2:
                terms[parts[0].strip()] = CODE_SUFFIX.sub("", parts[1]).strip()
    return terms


def text(food: ET.Element, tag: str) -> str | None:
    """Text of a child tag, or None if it is missing or empty."""
    value = (food.findtext(tag) or "").strip()
    return value or None


def first_code(codes: list[str], facet: str) -> str | None:
    """First LanguaL code of a facet (e.g. 'B' = food source)."""
    for code in codes:
        if code.startswith(facet):
            return code
    return None


def parse_nutrients(food: ET.Element) -> Nutrients:
    values: dict[str, float] = {}
    for item in food.findall("foodvalue"):
        field = NUTRIENT_IDS.get(item.findtext("c_id") or "")
        raw = (item.findtext("best_location") or "").strip()
        if field is None or not raw:
            continue
        try:
            values[field] = float(raw)
        except ValueError:
            continue

    energy_kj = values.pop("energy_kj", None)
    if energy_kj is not None:
        values["energy_kcal"] = round(energy_kj / 4.184, 1)

    return Nutrients(**values)


def parse_food(root: ET.Element, terms: dict[str, str]) -> BedcaFood:
    food = root.find(".//food")
    if food is None:
        raise ValueError("XML has no <food> element")

    codes = (food.findtext("langual") or "").split()
    source_code = first_code(codes, "B")
    part_code = first_code(codes, "C")

    return BedcaFood(
        id=text(food, "f_id") or "",
        name_es=text(food, "f_ori_name") or "",
        name_en=text(food, "f_eng_name"),
        scientific_name=text(food, "sci_name"),
        group=text(food, "namelevel1"),
        source_code=source_code,
        source=terms.get(source_code) if source_code else None,
        part_code=part_code,
        part=terms.get(part_code) if part_code else None,
        langual=codes,
        nutrients=parse_nutrients(food),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build data/bedca/foods.json from BEDCA XML.")
    parser.add_argument(
        "--raw-dir", type=Path, required=True, help="Folder with BEDCA <id>.xml files"
    )
    parser.add_argument(
        "--langual-index", type=Path, required=True, help="LanguaL2017NumericalIndex.txt"
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output JSON file")
    args = parser.parse_args()

    terms = load_langual_terms(args.langual_index)

    foods = []
    for xml_path in sorted(args.raw_dir.glob("*.xml")):
        root = ET.parse(xml_path).getroot()
        foods.append(parse_food(root, terms))

    data = []
    for food in foods:
        data.append(food.model_dump())

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    with_source = 0
    without_energy = 0
    for food in foods:
        if food.source_code:
            with_source += 1
        if food.nutrients.energy_kcal is None:
            without_energy += 1

    print(
        f"Foods: {len(foods)} | with LanguaL source: {with_source} | "
        f"without energy: {without_energy}"
    )
    print(f"Written to {args.out}")


if __name__ == "__main__":
    main()
