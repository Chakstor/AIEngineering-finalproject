from app.domain.models import Goal, MealType, Profile, Season, SuggestionRequest
from app.llm.client import LLMCallInfo
from app.services.suggestions import MAX_ATTEMPTS, suggest_meals
from tests.factories import make_option

PORRIDGE = make_option("Porridge de avena", "copos de avena", "manzana")
TOAST = make_option("Tostada con aguacate", "pan integral", "aguacate")
EGGS = make_option("Huevos revueltos", "huevo", "espinacas")
SALMON = make_option("Tostada de salmón", "pan de centeno", "salmón ahumado")
GRANOLA_WITH_NUTS = make_option("Granola casera", "copos de avena", "nueces")


class FakeLLMClient:
    """Stands in for LLMClient in tests: returns prepared answers in order (no network)."""

    def __init__(self, responses: list[list]) -> None:
        self.responses = responses
        self.prompts: list[str] = []

    def complete_structured(self, prompt, response_model, **kwargs):
        self.prompts.append(prompt)
        call_number = len(self.prompts) - 1
        options = self.responses[call_number]
        info = LLMCallInfo(model="fake_model", cost_usd=0.001, latency_ms=100)

        return response_model(options=options), info


def make_request(n_options: int = 3) -> SuggestionRequest:
    return SuggestionRequest(
        profile=Profile(allergies=["Frutos secos"], goal=Goal.GAIN_WEIGHT),
        meal_type=MealType.BREAKFAST,
        season=Season.WINTER,
        n_options=n_options,
    )


def test_all_valid_on_first_try_makes_a_single_call() -> None:
    client = FakeLLMClient(responses=[[PORRIDGE, TOAST, EGGS]])

    result = suggest_meals(make_request(), client)

    assert len(result.options) == 3
    assert result.attempts == 1
    assert result.rejected == []
    assert len(client.prompts) == 1


def test_invalid_option_triggers_a_retry_with_feedback() -> None:
    client = FakeLLMClient(responses=[[PORRIDGE, GRANOLA_WITH_NUTS, TOAST], [EGGS]])

    result = suggest_meals(make_request(), client)

    assert len(result.options) == 3
    assert result.attempts == 2
    assert result.rejected[0].matched == "nueces"

    second_prompt = client.prompts[1]
    assert "Propose 1 different" in second_prompt
    assert "nueces" in second_prompt
    assert "Porridge de avena" in second_prompt


def test_gives_up_after_max_attempts() -> None:
    client = FakeLLMClient(responses=[[GRANOLA_WITH_NUTS], [GRANOLA_WITH_NUTS]])

    result = suggest_meals(make_request(), client)

    assert result.options == []
    assert result.attempts == MAX_ATTEMPTS
    assert len(client.prompts) == MAX_ATTEMPTS


def test_returns_partial_result_when_retry_does_not_fill_the_gap() -> None:
    client = FakeLLMClient(responses=[[PORRIDGE, GRANOLA_WITH_NUTS, TOAST], [GRANOLA_WITH_NUTS]])

    result = suggest_meals(make_request(n_options=3), client)

    assert len(result.options) == 2
    assert len(result.rejected) == 2
    assert result.attempts == MAX_ATTEMPTS


def test_extra_options_are_trimmed() -> None:
    client = FakeLLMClient(responses=[[PORRIDGE, TOAST, EGGS, SALMON]])

    result = suggest_meals(make_request(n_options=3), client)

    assert len(result.options) == 3


def test_cost_and_latency_are_summed_across_attempts() -> None:
    client = FakeLLMClient(responses=[[PORRIDGE, GRANOLA_WITH_NUTS, TOAST], [EGGS]])

    result = suggest_meals(make_request(), client)

    assert result.meta.cost_usd == 0.002
    assert result.meta.latency_ms == 200
