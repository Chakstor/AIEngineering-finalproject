import xml.etree.ElementTree as ET
from pathlib import Path

from scripts.build_bedca_table import load_langual_terms, parse_food

# A tiny made-up food with the same structure as a BEDCA file.
FAKE_XML = """<?xml version="1.0" encoding="utf-8"?>
<foodresponse><food>
  <f_id>9999</f_id>
  <f_ori_name>Tofu de prueba</f_ori_name>
  <f_eng_name>Test tofu</f_eng_name>
  <sci_name></sci_name>
  <namelevel1></namelevel1>
  <langual>A0152 B1452 C0134</langual>
  <foodvalue><c_id>409</c_id><best_location>418.4</best_location></foodvalue>
  <foodvalue><c_id>416</c_id><best_location>8.1</best_location></foodvalue>
  <foodvalue><c_id>307</c_id><best_location></best_location></foodvalue>
</food></foodresponse>"""

TERMS = {"B1452": "SOYBEAN", "C0134": "SEED, SKIN REMOVED"}


def test_parse_food_reads_names_and_langual_codes() -> None:
    food = parse_food(ET.fromstring(FAKE_XML), TERMS)
    assert food.id == "9999"
    assert food.name_es == "Tofu de prueba"
    assert food.source_code == "B1452"
    assert food.source == "SOYBEAN"
    assert food.part == "SEED, SKIN REMOVED"


def test_empty_fields_become_none() -> None:
    food = parse_food(ET.fromstring(FAKE_XML), TERMS)
    assert food.scientific_name is None
    assert food.group is None


def test_energy_is_converted_from_kj_to_kcal() -> None:
    food = parse_food(ET.fromstring(FAKE_XML), TERMS)
    assert food.nutrients.energy_kcal == 100.0
    assert food.nutrients.protein_g == 8.1


def test_missing_nutrient_is_none_not_zero() -> None:
    food = parse_food(ET.fromstring(FAKE_XML), TERMS)
    assert food.nutrients.fiber_g is None


def test_langual_terms_drop_the_code_suffix(tmp_path: Path) -> None:
    index = tmp_path / "index.txt"
    index.write_text("code\tterm\nB1452\tSOYBEAN [B1452]\n", encoding="latin-1")
    assert load_langual_terms(index) == {"B1452": "SOYBEAN"}
