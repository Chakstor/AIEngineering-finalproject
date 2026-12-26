from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class Goal(StrEnum):
    LOSE_WEIGHT = "lose_weight"
    GAIN_WEIGHT = "gain_weight"
    MAINTAIN = "maintain"


class Season(StrEnum):
    WINTER = "winter"
    SPRING = "spring"
    SUMMER = "summer"
    AUTUMN = "autumn"


class MealType(StrEnum):
    BREAKFAST = "breakfast"
    MID_MORNING = "mid_morning"
    LUNCH = "lunch"
    AFTERNOON_SNACK = "afternoon_snack"
    DINNER = "dinner"


class Profile(BaseModel):
    """A (synthetic) person's constraints. Never contains identity"""

    allergies: list[str] = Field(default_factory=list)
    likes: list[str] = Field(default_factory=list)
    dislikes: list[str] = Field(default_factory=list)
    goal: Goal = Goal.MAINTAIN


class SuggestionRequest(BaseModel):
    profile: Profile
    meal_type: MealType
    season: Season | None = None
    n_options: int = Field(default=3, ge=1, le=5)


class Ingredient(BaseModel):
    name: str = Field(description="Ingredient name in Spanish, e.g. 'copos de avena'")
    quantity: str = Field(description="Approximate household quantity , e.g. '40 g', '1 taza'")
    free_from: list[Literal["gluten", "lactosa"]] = Field(
        default_factory=list,
        description="Only for a 'free from' version of a food: ['gluten'] for gluten-free bread, "
        "['lactosa'] for lactose-free milk. Then write just the food in 'name' ('pan'). "
        "Empty for normal foods.",
    )


class MealOption(BaseModel):
    title: str = Field(description="Short dish name in Spanish")
    ingredients: list[Ingredient] = Field(min_length=1)
    rationale: str = Field(
        description="One or two sentences in Spanish explaining why it fits the profile and season"
    )


class SuggestionResponse(BaseModel):
    options: list[MealOption]
