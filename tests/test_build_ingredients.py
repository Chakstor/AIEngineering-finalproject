import json

from scripts.build_ingredients import (
    DEFAULT_LANGUAL_MAP,
    AllergenSource,
    IngredientRow,
    apply_overrides,
    families_from,
    inherited_allergens,
    langual_families,
    mark_review,
    merge_bedca,
    parse_taxonomy,
    rows_from_off,
    to_families,
)

MAPPING = json.loads(DEFAULT_LANGUAL_MAP.read_text(encoding="utf-8"))

# A tiny made-up taxonomy with the same format as Open Food Facts' ingredients.txt.
FAKE_TAXONOMY = """
synonyms:en: foo, bar

en: crustacean, crustaceans
es: crustáceo
allergens:en: en:crustaceans

< en: crustacean
en: shrimp, prawn
es: gamba, langostino

< en: shrimp
en: tiger prawn
es: langostino tigre

en: nutmeg nut
es: nuez moscada
"""


def test_parse_taxonomy_reads_entries_and_skips_other_blocks() -> None:
    nodes = parse_taxonomy(FAKE_TAXONOMY)

    assert list(nodes) == ["crustacean", "shrimp", "tiger prawn", "nutmeg nut"]
    assert nodes["shrimp"].names_es == ["gamba", "langostino"]
    assert nodes["shrimp"].parents == ["crustacean"]
    assert nodes["crustacean"].allergens == ["crustaceans"]


def test_allergens_are_inherited_through_several_levels() -> None:
    nodes = parse_taxonomy(FAKE_TAXONOMY)

    assert inherited_allergens("tiger prawn", nodes) == ["crustaceans"]


def test_ingredient_without_allergens_in_its_chain_has_none() -> None:
    nodes = parse_taxonomy(FAKE_TAXONOMY)

    assert inherited_allergens("nutmeg nut", nodes) == []


def test_cycle_in_parents_does_not_loop_forever() -> None:
    nodes = parse_taxonomy("< en: b\nen: a\n\n< en: a\nen: b\n")

    assert inherited_allergens("a", nodes) == []


def test_off_allergens_are_translated_to_our_families() -> None:
    assert to_families(["crustaceans", "sesame-seeds", "unknown-thing"]) == ["crustaceos", "sesamo"]


def test_rows_keep_only_spanish_names_and_carry_inherited_allergens() -> None:
    nodes = parse_taxonomy(FAKE_TAXONOMY + "\nen: only english\n")

    rows = rows_from_off(nodes)

    ids = []
    for row in rows:
        ids.append(row.id)
    assert "only english" not in ids

    tiger = rows[ids.index("tiger prawn")]
    assert tiger.allergens[0].family == "crustaceos"
    assert tiger.allergens[0].source == "off"


def food(food_id: str, name: str, source_code: str, part_code: str) -> dict:
    """A BEDCA food with only the fields the build script reads."""
    return {"id": food_id, "name_es": name, "source_code": source_code, "part_code": part_code}


def test_langual_milk_needs_a_mammal_and_egg_needs_an_egg_part() -> None:
    assert langual_families(food("1", "Leche de vaca", "B1201", "C0235"), MAPPING) == ["lacteos"]
    assert langual_families(food("2", "Ternera", "B1201", "C0268"), MAPPING) == []
    assert langual_families(food("3", "Leche de coco", "B1536", "C0235"), MAPPING) == []
    assert langual_families(food("4", "Huevo de gallina", "B1713", "C0225"), MAPPING) == ["huevo"]
    assert langual_families(food("5", "Pollo", "B1457", "C0268"), MAPPING) == []


def test_langual_source_codes_give_families() -> None:
    assert langual_families(food("1", "Tofu", "B1452", "C0155"), MAPPING) == ["soja"]
    assert langual_families(food("2", "Atún", "B1269", "C0268"), MAPPING) == ["pescado"]
    assert langual_families(food("3", "Pan", "B1312", "C0208"), MAPPING) == ["gluten"]
    assert langual_families(food("4", "Nuez moscada", "B1214", "C0155"), MAPPING) == []


def test_bedca_food_joins_the_off_row_by_base_name_and_disagreement_is_flagged() -> None:
    rows = [IngredientRow(id="bread", names_es=["pan"])]

    rows = merge_bedca(rows, [food("10", "Pan, blanco", "B1312", "C0208")], MAPPING)
    mark_review(rows)

    assert len(rows) == 1
    assert rows[0].bedca_id == "10"
    assert families_from(rows[0], "langual") == ["gluten"]
    assert rows[0].review_status == "needs_review"


def test_sources_that_agree_stay_auto() -> None:
    shrimp = IngredientRow(
        id="shrimp",
        names_es=["gamba"],
        allergens=[AllergenSource(family="crustaceos", source="off")],
    )

    rows = merge_bedca([shrimp], [food("20", "Gamba, cruda", "B1237", "C0125")], MAPPING)
    mark_review(rows)

    assert rows[0].review_status == "auto"


def test_bedca_food_without_match_becomes_its_own_row() -> None:
    rows = merge_bedca([], [food("30", "Gofio, de trigo", "B1312", "C0155")], MAPPING)

    assert rows[0].id == "bedca:30"
    assert rows[0].names_es == ["Gofio", "Gofio, de trigo"]
    assert families_from(rows[0], "langual") == ["gluten"]


def test_override_replaces_allergens_and_empty_list_means_none() -> None:
    nutmeg = IngredientRow(
        id="nutmeg nut",
        names_es=["nuez moscada"],
        allergens=[AllergenSource(family="frutos de cascara", source="langual")],
    )
    overrides = [{"names_es": ["nuez moscada"], "allergens": []}]

    rows = apply_overrides([nutmeg], overrides)

    assert rows[0].allergens == []
    assert rows[0].review_status == "manual"


def test_override_without_matching_row_creates_one() -> None:
    rows = apply_overrides([], [{"names_es": ["Hummus", "humus"], "allergens": ["sesamo"]}])

    assert rows[0].id == "manual:hummus"
    assert families_from(rows[0], "manual") == ["sesamo"]


def test_override_names_are_added_as_synonyms() -> None:
    paste = IngredientRow(id="sesame paste", names_es=["pasta de sésamo"])
    overrides = [{"names_es": ["pasta de sésamo", "tahina"], "allergens": ["sesamo"]}]

    rows = apply_overrides([paste], overrides)

    assert rows[0].names_es == ["pasta de sésamo", "tahina"]


def test_override_with_only_free_from_keeps_allergens_and_status() -> None:
    biscuit = IngredientRow(
        id="biscuit",
        names_es=["galleta"],
        allergens=[AllergenSource(family="gluten", source="langual")],
        review_status="needs_review",
    )

    rows = apply_overrides([biscuit], [{"names_es": ["galleta"], "allowed_free_from": ["gluten"]}])

    assert rows[0].allowed_free_from == ["gluten"]
    assert families_from(rows[0], "langual") == ["gluten"]
    assert rows[0].review_status == "needs_review"


def test_free_from_only_override_without_row_creates_nothing() -> None:
    rows = apply_overrides([], [{"names_es": ["galleta"], "allowed_free_from": ["gluten"]}])

    assert rows == []


def test_plural_bedca_name_joins_the_singular_off_row() -> None:
    rows = [IngredientRow(id="biscuit", names_es=["galleta"])]

    rows = merge_bedca(rows, [food("40", "Galletas, con chocolate", "B1312", "C0208")], MAPPING)

    assert len(rows) == 1
    assert rows[0].bedca_id == "40"
