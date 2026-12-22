from scripts.build_ingredients import (
    inherited_allergens,
    parse_taxonomy,
    rows_from_off,
    to_families,
)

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
