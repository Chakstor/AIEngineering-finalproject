from app.domain.models import Ingredient, MealOption, Profile
from app.domain.validation import find_violations, normalize


def make_option(title: str, *ingredient_names: str) -> MealOption:
    """Build a MealOption quickly for tests."""
    ingredients = []
    for name in ingredient_names:
        ingredients.append(Ingredient(name=name, quantity="1 ración"))

    return MealOption(
        title=title,
        ingredients=ingredients,
        rationale="test",
    )


def test_normalize_removes_accents_and_case() -> None:
    assert normalize(" Lácteos ") == "lacteos"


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
