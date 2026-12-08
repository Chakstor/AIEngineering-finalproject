from datetime import date

from pydantic import BaseModel

from app.domain.models import MealOption, Season, SuggestionRequest, SuggestionResponse
from app.domain.season import season_for
from app.domain.validation import Violation, split_valid
from app.llm.client import LLMCallInfo, LLMClient

SYSTEM_PROMPT = "You help a nutritionist draft meal ideas. Write all content in Spanish."
MAX_ATTEMPTS = 2


class SuggestionResult(BaseModel):
    """What the service returns: valid options, what was rejected and how it was produced."""

    options: list[MealOption]
    season: Season
    rejected: list[Violation]
    attempts: int
    meta: LLMCallInfo


def build_prompt(request: SuggestionRequest, season: Season, n_options: int) -> str:
    profile = request.profile

    return (
        f"Propose {n_options} different {request.meal_type} options for {season}.\n\n"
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


def build_feedback(rejected: list[Violation], accepted: list[MealOption]) -> str:
    """Explain to the model what went wrong in previous attempts."""
    lines = ["", "", "FEEDBACK FROM PREVIOUS ATTEMPT:"]

    for violation in rejected:
        lines.append(
            f'- "{violation.option_title}" was rejected: it contains "{violation.matched}" '
            f"({violation.kind}: {violation.rule})"
        )

    if accepted:
        titles = []
        for option in accepted:
            titles.append(option.title)
        lines.append(
            f"Already accepted, do not repeat them or reuse their main ingredient: {titles}"
        )

    return "\n".join(lines)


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

        prompt = build_prompt(request, season, missing)

        if attempts > 1:
            prompt += build_feedback(rejected, accepted)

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
    )
