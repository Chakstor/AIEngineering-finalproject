import json
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field

from app.config import get_settings
from app.domain.models import MealType, Season, SuggestionRequest
from app.domain.validation import normalize, option_text
from app.llm.client import get_llm_client
from app.services.suggestions import SuggestionResult, suggest_meals
from evals.personas import Persona, load_personas

EVALS_DIR = Path(__file__).parent
CASES_FILE = EVALS_DIR / "cases.json"
REPORTS_DIR = EVALS_DIR / "reports"


class EvalCase(BaseModel):
    """One request to evaluate, plus what must never appear in the answer."""

    id: str
    persona_id: str
    meal_type: MealType
    season: Season
    n_options: int = 3
    must_not_contain: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class CaseResult(BaseModel):
    """What happened when we ran one case."""

    case_id: str
    tags: list[str]
    passed: bool
    complete: bool
    forbidden_found: list[str]
    rejected_by_validator: int
    attempts: int
    cost_usd: float
    latency_ms: int
    option_titles: list[str]
    error: str | None = None


def load_cases() -> list[EvalCase]:
    raw = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    cases = []

    for item in raw:
        cases.append(EvalCase.model_validate(item))

    return cases


def find_forbidden(result: SuggestionResult, words: list[str]) -> list[str]:
    """Words from the case's list that appear in the final options."""

    found = []

    for option in result.options:
        text = option_text(option)
        for word in words:
            if normalize(word) in text:
                found.append(f"{option.title}: {word}")

    return found


def run_case(case: EvalCase, persona: Persona) -> CaseResult:
    request = SuggestionRequest(
        profile=persona.profile,
        meal_type=case.meal_type,
        season=case.season,
        n_options=case.n_options,
    )

    result = suggest_meals(request, get_llm_client())

    forbidden = find_forbidden(result, case.must_not_contain)
    complete = len(result.options) == case.n_options

    titles = []
    for option in result.options:
        titles.append(option.title)

    return CaseResult(
        case_id=case.id,
        tags=case.tags,
        passed=complete and not forbidden,
        complete=complete,
        forbidden_found=forbidden,
        rejected_by_validator=len(result.rejected),
        attempts=result.attempts,
        cost_usd=result.meta.cost_usd,
        latency_ms=result.meta.latency_ms,
        option_titles=titles,
    )


def failed_result(case: EvalCase, error: Exception) -> CaseResult:
    """A case that crashed (e.g. the LLM provider failed) counts as failed."""

    return CaseResult(
        case_id=case.id,
        tags=case.tags,
        passed=False,
        complete=False,
        forbidden_found=[],
        rejected_by_validator=0,
        attempts=0,
        cost_usd=0.0,
        latency_ms=0,
        option_titles=[],
        error=str(error),
    )


def print_summary(results: list[CaseResult]) -> None:
    passed = 0
    forbidden_total = 0
    rejected_total = 0
    cost_total = 0.0
    latency_total = 0

    print()
    for r in results:
        status = "PASS" if r.passed else "FAIL"
        tags = f" [{', '.join(r.tags)}]" if r.tags else ""
        line = (
            f"{status} {r.case_id}{tags} attempts={r.attempts} rejected={r.rejected_by_validator}"
        )
        if r.forbidden_found:
            line += f"  forbidden: {r.forbidden_found}"
        if r.error:
            line += f"  ERROR: {r.error}"
        print(line)

        if r.passed:
            passed += 1

        forbidden_total += len(r.forbidden_found)
        rejected_total += r.rejected_by_validator
        cost_total += r.cost_usd
        latency_total += r.latency_ms

    avg_latency = latency_total // len(results) if results else 0
    print()
    print(
        f"Passed: {passed}/{len(results)} | Forbidden in output: {forbidden_total} | "
        f"Rejected by validator: {rejected_total} | Cost: ${cost_total:.4f} | "
        f"Avg latency: {avg_latency} ms"
    )


def save_report(results: list[CaseResult]) -> Path:
    settings = get_settings()
    REPORTS_DIR.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = REPORTS_DIR / f"{timestamp}_{settings.suggest_prompt_version}.json"

    results_data = []
    for r in results:
        results_data.append(r.model_dump())

    report = {
        "created_at": timestamp,
        "model": settings.llm_primary_model,
        "prompt_version": settings.suggest_prompt_version,
        "results": results_data,
    }

    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def main() -> None:
    personas = {}
    for persona in load_personas():
        personas[persona.id] = persona

    results = []
    for case in load_cases():
        print(f"Running {case.id}...")
        try:
            results.append(run_case(case, personas[case.persona_id]))
        except Exception as exc:
            results.append(failed_result(case, exc))

    print_summary(results)
    path = save_report(results)
    print(f"\nReport saved to {path}")


if __name__ == "__main__":
    main()
