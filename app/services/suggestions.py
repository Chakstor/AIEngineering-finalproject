from datetime import date

from pydantic import BaseModel

from app.domain.models import MealOption, Season, SuggestionRequest, SuggestionResponse
from app.domain.season import season_for
from app.llm.client import LLMCallInfo, LLMClient

SYSTEM_PROMPT = "You help a nutritionist draft meal ideas. Write all content in Spanish."


class SuggestionResult(BaseModel):
    """What the service returns: the options plus how they were produced."""

    options: list[MealOption]
    season: Season
    meta: LLMCallInfo


def build_prompt(request: SuggestionRequest, season: Season) -> str:
    profile = request.profile
    return (
        f"Propose {request.n_options} different {request.meal_type} options for {season}.\n\n"
        "HARD CONSTRAINTS (never break these):\n"
        f"- Allergies, must never appear in any form: {profile.allergies}\n"
        f"- Dislikes, must never appear: {profile.dislikes}\n\n"
        "SOFT PREFERENCES (inspiration, not requirements):\n"
        f"- Likes: {profile.likes}. You may use them, but do NOT include a liked food "
        "in every option. At least one option must use none of the liked foods.\n"
        f"- Season: {season}. Prefer seasonal ingredients when natural.\n\n"
        f"GOAL: {profile.goal}\n\n"
        "VARIETY: each option must be built around a different main ingredient."
    )


def suggest_meals(request: SuggestionRequest, client: LLMClient) -> SuggestionResult:
    season = request.season or season_for(date.today())
    data, info = client.complete_structured(
        system=SYSTEM_PROMPT,
        prompt=build_prompt(request, season),
        response_model=SuggestionResponse,
    )
    return SuggestionResult(options=data.options, season=season, meta=info)
