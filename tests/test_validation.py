from app.domain.models import Profile
from app.domain.validation import find_violations, normalize
from tests.factories import make_option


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
