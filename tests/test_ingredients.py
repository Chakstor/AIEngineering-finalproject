from app.domain.ingredients import IngredientEntry, build_index, find_ingredient

BISCUIT = IngredientEntry(
    id="biscuit", names_es=["galleta"], families=["gluten"], allowed_free_from=["gluten"]
)
SHRIMP = IngredientEntry(id="shrimp", names_es=["gamba", "langostino"], families=["crustaceos"])
TEA = IngredientEntry(id="tea", names_es=["té"])

FAKE_INDEX = build_index([BISCUIT, SHRIMP, TEA])


def test_exact_name_is_found() -> None:
    match = find_ingredient("galleta", FAKE_INDEX)

    assert match.status == "found"
    assert match.entries[0].id == "biscuit"


def test_plural_and_accents_and_case_are_handled() -> None:
    match = find_ingredient("Langostinos", FAKE_INDEX)

    assert match.status == "found"
    assert match.matched_name == "langostino"
    assert match.entries[0].families == ["crustaceos"]


def test_short_names_are_found() -> None:
    assert find_ingredient("Té", FAKE_INDEX).status == "found"


def test_unknown_name_is_reported_not_guessed() -> None:
    match = find_ingredient("bolsa de verduras del Mercadona", FAKE_INDEX)

    assert match.status == "unknown"
    assert match.entries == []


def test_real_table_answers_the_cases_we_care_about() -> None:
    assert find_ingredient("galletas").entries[0].allowed_free_from == ["gluten"]
    assert "crustaceos" in find_ingredient("langostinos").entries[0].families
    assert "sesamo" in find_ingredient("tahina").entries[0].families
    assert find_ingredient("nuez moscada").entries[0].families == []
    assert "sesamo" in find_ingredient("hummus").entries[0].families
