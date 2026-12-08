from app.domain.models import Ingredient, MealOption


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
