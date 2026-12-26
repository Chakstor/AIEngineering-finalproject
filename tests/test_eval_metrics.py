from app.domain.models import Ingredient, MealOption, Season
from app.llm.client import LLMCallInfo
from app.services.suggestions import SuggestionResult
from evals.run import CaseResult, compute_metrics, find_forbidden


def make_result(case_id: str, complete: bool, attempts: int, reasons: list[str]) -> CaseResult:
    titles = ["A", "B", "C"] if complete else ["A"]
    return CaseResult(
        case_id=case_id,
        tags=[],
        passed=complete,
        complete=complete,
        forbidden_found=[],
        rejected_by_validator=len(reasons),
        rejected_reasons=reasons,
        attempts=attempts,
        cost_usd=0.0003,
        latency_ms=5000,
        option_titles=titles,
    )


def test_metrics_from_fake_results() -> None:
    results = [
        make_result("c1", complete=True, attempts=1, reasons=[]),
        make_result("c2", complete=True, attempts=2, reasons=["allergy:gluten"]),
        make_result("c3", complete=False, attempts=2, reasons=["allergy:gluten", "dislike:caldos"]),
    ]

    metrics = compute_metrics(results)

    assert metrics["completion_rate"] == 2 / 3
    assert metrics["first_attempt_success_rate"] == 1 / 3
    assert metrics["avg_attempts"] == 5 / 3
    assert metrics["accepted_options"] == 7
    assert metrics["rejections_by_reason"] == {"allergy:gluten": 2, "dislike:caldos": 1}


def test_metrics_with_no_results_do_not_divide_by_zero() -> None:
    metrics = compute_metrics([])
    assert metrics["completion_rate"] == 0.0
    assert metrics["cost_per_accepted_option_usd"] == 0.0


def result_with(*ingredients: Ingredient) -> SuggestionResult:
    option = MealOption(
        title="Tostada de pan sin gluten", ingredients=list(ingredients), rationale="test"
    )
    return SuggestionResult(
        options=[option],
        season=Season.WINTER,
        rejected=[],
        attempts=1,
        prompt_version="v2",
        meta=LLMCallInfo(model="fake", cost_usd=0.0, latency_ms=0),
    )


def test_forbidden_check_skips_declared_free_from_when_the_case_allows_it() -> None:
    result = result_with(Ingredient(name="pan", quantity="1", free_from=["gluten"]))

    assert find_forbidden(result, ["pan"], allow_free_from=["gluten"]) == []
    assert find_forbidden(result, ["pan"], allow_free_from=[]) != []
