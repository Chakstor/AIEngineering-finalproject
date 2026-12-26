from datetime import date

from pydantic import BaseModel

from app.config import get_settings
from app.domain.examples import safe_examples
from app.domain.models import MealOption, Season, SuggestionRequest, SuggestionResponse
from app.domain.season import season_for
from app.domain.validation import Violation, free_from_allowed, split_valid
from app.llm.client import LLMCallInfo, LLMClient
from app.prompts.loader import render_prompt

SYSTEM_PROMPT = "You help a nutritionist draft meal ideas. Write all content in Spanish."
MAX_ATTEMPTS = 2


class SuggestionResult(BaseModel):
    """What the service returns: valid options, what was rejected and how it was produced."""

    options: list[MealOption]
    season: Season
    rejected: list[Violation]
    attempts: int
    prompt_version: str
    meta: LLMCallInfo


def build_prompt(
    request: SuggestionRequest,
    season: Season,
    n_options: int,
    rejected: list[Violation],
    accepted: list[MealOption],
) -> str:
    accepted_titles = []

    for option in accepted:
        accepted_titles.append(option.title)

    return render_prompt(
        "suggest",
        get_settings().suggest_prompt_version,
        n_options=n_options,
        meal_type=request.meal_type,
        season=season,
        profile=request.profile,
        rejected=rejected,
        accepted_titles=accepted_titles,
        examples=safe_examples(request.meal_type, request.profile),
        free_from_allowed=free_from_allowed(request.profile),
    )


def suggest_meals(request: SuggestionRequest, client: LLMClient) -> SuggestionResult:
    season = request.season or season_for(date.today())
    accepted: list[MealOption] = []
    rejected: list[Violation] = []
    attempts = 0
    total_cost = 0.0
    total_latency = 0
    model = ""

    while len(accepted) < request.n_options and attempts < MAX_ATTEMPTS:
        attempts += 1
        missing = request.n_options - len(accepted)

        prompt = build_prompt(request, season, missing, rejected, accepted)

        data, info = client.complete_structured(
            system=SYSTEM_PROMPT, prompt=prompt, response_model=SuggestionResponse
        )

        total_cost += info.cost_usd
        total_latency += info.latency_ms
        model = info.model

        valid, new_rejected = split_valid(data.options, request.profile)
        accepted.extend(valid)
        rejected.extend(new_rejected)

    return SuggestionResult(
        options=accepted[: request.n_options],
        season=season,
        rejected=rejected,
        attempts=attempts,
        meta=LLMCallInfo(model=model, cost_usd=round(total_cost, 6), latency_ms=total_latency),
        prompt_version=get_settings().suggest_prompt_version,
    )
