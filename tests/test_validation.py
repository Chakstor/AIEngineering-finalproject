import pytest

from app.domain.models import Ingredient, MealOption, Profile
from app.domain.validation import find_violations, find_violations_in_text, free_from_allowed
from tests.factories import make_option


@pytest.mark.parametrize(
    "dislike, text",
    [
        ("nueces", "Yogur con nuez"),
        ("nueces", "Yogur con nueces"),
        ("nuez", "Yogur con nueces"),
        ("champiñones", "Revuelto de champiñón"),
        ("champiñón", "Revuelto de champiñones"),
        ("limones", "Agua con limón"),
        ("dulces", "Algo dulce"),
        ("uvas", "Uva y queso"),
        ("ajos", "Pollo al ajo"),
        ("tomates", "Ensalada de tomate"),
        ("arroz", "Arroces variados"),
    ],
)
def test_dislike_is_found_in_singular_and_plural(dislike: str, text: str) -> None:
    violations = find_violations_in_text(text, "T001 lunes", Profile(dislikes=[dislike]))
    assert len(violations) == 1


def test_short_dislike_does_not_match_inside_other_words() -> None:
    violations = find_violations_in_text("Pechuga a la plancha", "T001", Profile(dislikes=["pez"]))
    assert violations == []


def test_coles_matches_chocolate_known_false_positive() -> None:
    """Known false positive: 'col' is inside 'chocolate'. Accepted (safe side)."""
    violations = find_violations_in_text("Onza de chocolate", "T001", Profile(dislikes=["coles"]))
    assert len(violations) == 1


@pytest.mark.parametrize(
    "allergy, text",
    [
        ("sesamo", "Pan con ajonjolí"),
        ("ajonjolí", "Tostada con hummus"),
        ("pescado", "Pez espada a la plancha"),
        ("pescado", "Peces variados"),
        ("marisco", "Arroz con camarones"),
        ("camarones", "Cóctel de gambas"),
        ("frutos secos", "Un fruto seco al día"),
        ("frutos secos", "Nueces de Brasil"),
        ("frutos secos", "Nuez de macadamia"),
        ("cacahuete", "Tostada con crema de maní"),
        ("altramuces", "Harina de lupino"),
        ("gluten", "Couscous con verduras"),
        ("leche", "Batido de whey"),
        ("leche", "Contiene caseinato"),
        ("huevo", "Con ovoalbúmina"),
        ("mostaza", "Salsa mustard"),
        ("sulfitos", "Con anhídrido sulfuroso"),
    ],
)
def test_allergen_variants_are_detected(allergy: str, text: str) -> None:
    violations = find_violations_in_text(text, "T001", Profile(allergies=[allergy]))
    assert len(violations) == 1


def test_pez_matches_tropezones_known_false_positive() -> None:
    """Known false positive: 'pez' is inside 'tropezones'. Accepted (safe side)."""
    violations = find_violations_in_text(
        "Sopa con tropezones", "T001", Profile(allergies=["pescado"])
    )
    assert len(violations) == 1


def test_clean_option_has_no_violations() -> None:
    option = make_option("Porridge de avena", "copos de avena", "manzana", "canela")
    profile = Profile(allergies=["frutos secos"], dislikes=["caldos"])
    assert find_violations(option, profile) == []


def test_nut_allergy_catches_synonym_in_ingredients() -> None:
    option = make_option("Porridge de avena", "copos de avena", "nueces tostadas")
    violations = find_violations(option, Profile(allergies=["frutos secos"]))
    assert len(violations) == 1
    assert violations[0].kind == "allergy"
    assert violations[0].matched == "nueces"


def test_allergy_is_also_checked_in_title() -> None:
    option = make_option("Tostada con crema de cacahuete", "pan integral", "plátano")
    violations = find_violations(option, Profile(allergies=["frutos secos"]))
    assert len(violations) == 1


def test_allergy_with_accents_matches() -> None:
    option = make_option("Bol de yogur", "yogur griego", "frutos rojos")
    violations = find_violations(option, Profile(allergies=["Lácteos"]))
    assert len(violations) == 1


def test_unknown_allergy_falls_back_to_the_word_itself() -> None:
    option = make_option("Macedonia", "kiwi", "naranja")
    violations = find_violations(option, Profile(allergies=["kiwi"]))
    assert len(violations) == 1


def test_dislike_plural_matches_singular() -> None:
    option = make_option("Caldo de verduras", "puerro", "zanahoria")
    violations = find_violations(option, Profile(dislikes=["caldos"]))
    assert len(violations) == 1
    assert violations[0].kind == "dislike"


def test_plant_milk_is_flagged_as_dairy_on_purpose() -> None:
    # Conservative by design: a false positive is safer than a missed allergen.
    option = make_option("Porridge", "copos de avena", "leche de avena")
    violations = find_violations(option, Profile(allergies=["lácteos"]))
    assert len(violations) == 1


def test_soy_allergy_catches_tofu() -> None:
    option = make_option("Salteado de tofu", "tofu", "brócoli")
    violations = find_violations(option, Profile(allergies=["soja"]))
    assert violations[0].matched == "tofu"


def test_sesame_allergy_catches_hummus() -> None:
    option = make_option("Hummus con zanahoria", "hummus", "zanahoria")
    violations = find_violations(option, Profile(allergies=["sésamo"]))
    assert len(violations) == 1


def test_mani_is_treated_as_peanut() -> None:
    option = make_option("Tostada con crema de cacahuete", "pan integral", "crema de cacahuete")
    violations = find_violations(option, Profile(allergies=["maní"]))
    assert len(violations) == 1


def test_shellfish_label_covers_crustaceans_and_molluscs() -> None:
    profile = Profile(allergies=["marisco"])
    assert len(find_violations(make_option("Gambas al ajillo", "gamba"), profile)) == 1
    assert len(find_violations(make_option("Mejillones al vapor", "mejillón"), profile)) == 1


def test_crustacean_allergy_does_not_flag_molluscs() -> None:
    option = make_option("Mejillones al vapor", "mejillón", "limón")
    assert find_violations(option, Profile(allergies=["crustáceos"])) == []


def test_tree_nut_allergy_does_not_flag_peanut() -> None:
    option = make_option("Tostada con crema de cacahuete", "pan integral", "crema de cacahuete")
    assert find_violations(option, Profile(allergies=["frutos de cáscara"])) == []


def test_gluten_includes_oats_as_in_eu_regulation() -> None:
    option = make_option("Porridge", "copos de avena", "manzana")
    assert len(find_violations(option, Profile(allergies=["gluten"]))) == 1


@pytest.mark.parametrize(
    "allergy, text, expected",
    [
        ("pistacho", "Yogur con almendras", 0),
        ("pistacho", "Helado de pistacho", 1),
        ("pistachos", "Helado de pistacho", 1),
        ("pistacho", "Yogur con frutos secos", 1),
        ("nuez", "Yogur con almendras", 0),
        ("nuez", "Ensalada con nueces", 1),
        ("nuez", "Yogur con frutos secos", 1),
        ("gamba", "Arroz con mejillones", 0),
        ("gamba", "Arroz con marisco", 1),
        ("mejillón", "Arroz con marisco", 1),
        ("salmón", "Pescado al horno", 1),
        ("frutos secos", "Yogur con almendras", 1),
    ],
)
def test_specific_allergy_rejects_the_food_and_generic_terms_only(
    allergy: str, text: str, expected: int
) -> None:
    violations = find_violations_in_text(text, "T001", Profile(allergies=[allergy]))
    assert len(violations) == expected


@pytest.mark.parametrize(
    "allergy, ingredient, expected",
    [
        ("frutos secos", "nuez moscada", None),
        ("leche", "leche de coco", None),
        ("leche", "yogur de coco", None),
        ("sesamo", "hummus", "hummus"),
        ("soja", "tofu", "tofu"),
        ("langostino", "gamba", "gamba"),
        ("pistacho", "frutos secos", "frutos secos"),
        ("pistacho", "almendras", None),
        ("lactosa", "leche sin lactosa", "leche"),
    ],
)
def test_ingredients_are_checked_with_the_table(
    allergy: str, ingredient: str, expected: str | None
) -> None:
    option = make_option("Plato", ingredient)

    violations = find_violations(option, Profile(allergies=[allergy]))

    matched = violations[0].matched if violations else None
    assert matched == expected


def test_title_is_still_checked_with_keywords() -> None:
    option = make_option("Ensalada con nueces", "lechuga", "tomate")

    violations = find_violations(option, Profile(allergies=["frutos secos"]))

    assert len(violations) == 1


def test_nutmeg_in_title_is_a_known_false_positive() -> None:
    """The title uses keywords: 'nuez' is inside 'nuez moscada'. Accepted (safe side)."""
    option = make_option("Tostada con nuez moscada", "pan")

    violations = find_violations(option, Profile(allergies=["frutos secos"]))

    assert len(violations) == 1


def option_with(title: str, *ingredients: tuple[str, list[str]]) -> MealOption:
    """An option whose ingredients carry free_from: ('pan', ['gluten'])."""
    items = []
    for name, free_from in ingredients:
        items.append(Ingredient(name=name, quantity="1 ración", free_from=free_from))
    return MealOption(title=title, ingredients=items, rationale="test")


@pytest.mark.parametrize(
    "allergy, name, free_from, expected",
    [
        ("gluten", "pan sin gluten", ["gluten"], None),
        ("celiaquia", "pan", ["gluten"], None),
        ("gluten", "pan sin gluten", [], "gluten"),
        ("lactosa", "leche sin lactosa", ["lactosa"], None),
        ("lactosa", "leche deslactosada", ["lactosa"], None),
        ("leche", "leche sin lactosa", ["lactosa"], "leche"),
        ("trigo", "pan sin gluten", ["gluten"], "pan"),
        ("gluten", "seitán", ["gluten"], "seitan"),
        ("gluten", "galletas", ["gluten"], None),
    ],
)
def test_free_from_is_accepted_only_where_it_is_safe(
    allergy: str, name: str, free_from: list[str], expected: str | None
) -> None:
    option = option_with("Plato", (name, free_from))

    violations = find_violations(option, Profile(allergies=[allergy]))

    matched = violations[0].matched if violations else None
    assert matched == expected


def test_title_word_explained_by_an_ingredient_is_left_to_the_table() -> None:
    option = option_with("Tostada con nuez moscada", ("pan", []), ("nuez moscada", []))

    assert find_violations(option, Profile(allergies=["frutos secos"])) == []


def test_title_word_missing_from_the_ingredients_is_rejected() -> None:
    option = option_with("Tostada de pan sin gluten con pasta", ("pan sin gluten", ["gluten"]))

    violations = find_violations(option, Profile(allergies=["gluten"]))

    assert violations[0].matched == "pasta"


def test_free_from_allowed_follows_the_safe_restrictions() -> None:
    assert free_from_allowed(Profile(allergies=["celiaquía"])) == ["gluten"]
    assert free_from_allowed(Profile(allergies=["lactosa"])) == ["lactosa"]
    assert free_from_allowed(Profile(allergies=["leche", "trigo"])) == []


def test_title_naming_the_declared_version_is_not_rejected() -> None:
    option = option_with("Porridge de avena sin gluten", ("copos de avena", ["gluten"]))

    assert find_violations(option, Profile(allergies=["gluten"])) == []


def test_title_free_from_words_need_a_declared_ingredient() -> None:
    option = option_with("Porridge de avena sin gluten", ("copos de avena", []))

    assert find_violations(option, Profile(allergies=["gluten"])) != []


@pytest.mark.parametrize(
    "allergy, name, free_from, expected",
    [
        ("gluten", "tostada integral", [], "tostada"),
        ("gluten", "tostada", ["gluten"], None),
        ("gluten", "bocadillo", [], "bocadillo"),
        ("leche", "mantequilla de almendra", [], None),
        ("frutos secos", "mantequilla de almendra", [], "mantequilla de almendra"),
        ("cacahuete", "mantequilla de cacahuete", [], "mantequilla de cacahuete"),
    ],
)
def test_bread_words_and_nut_butters(
    allergy: str, name: str, free_from: list[str], expected: str | None
) -> None:
    violations = find_violations(
        option_with("Plato", (name, free_from)), Profile(allergies=[allergy])
    )

    matched = violations[0].matched if violations else None
    assert matched == expected


def test_title_word_explained_by_a_synonym_of_the_ingredient_row() -> None:
    # The nutritionist's style: 'Tostada s/g' in the title, 'pan' (gluten-free) in the list
    option = option_with("Tostada s/g con aguacate y huevo", ("pan", ["gluten"]), ("aguacate", []))

    assert find_violations(option, Profile(allergies=["gluten"])) == []


def test_synonym_does_not_hide_the_ingredient_itself() -> None:
    # 'tostada' is explained by 'pan', but regular bread is still gluten
    option = option_with("Tostada con aguacate", ("pan", []), ("aguacate", []))

    assert find_violations(option, Profile(allergies=["gluten"])) != []
