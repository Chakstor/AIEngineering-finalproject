import json
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field

from app.config import get_settings
from app.domain.models import MealType, Season, SuggestionRequest
from app.domain.text import normalize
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
    # 'free from' versions the case accepts: ingredients declaring them are not forbidden.
    allow_free_from: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class CaseResult(BaseModel):
    """What happened when we ran one case."""

    case_id: str
    tags: list[str]
    passed: bool
    complete: bool
    forbidden_found: list[str]
    rejected_by_validator: int
    rejected_reasons: list[str] = Field(default_factory=list)
    rejected_details: list[str] = Field(default_factory=list)
    free_from_used: list[str] = Field(default_factory=list)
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


def find_forbidden(
    result: SuggestionResult, words: list[str], allow_free_from: list[str]
) -> list[str]:
    """Words from the case's list that appear in the final options.

    If the case accepts a 'free from' version (allow_free_from=['gluten']), ingredients that
    declare it are skipped, and only the ingredient list is checked (the title would still say
    'pan' in 'pan sin gluten'). It stays independent from the validator's ingredient table.
    """

    found = []

    for option in result.options:
        parts = [] if allow_free_from else [option.title]

        for ingredient in option.ingredients:
            declared_ok = False
            for value in ingredient.free_from:
                if value in allow_free_from:
                    declared_ok = True
            if not declared_ok:
                parts.append(ingredient.name)

        text = normalize(" ".join(parts))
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

    forbidden = find_forbidden(result, case.must_not_contain, case.allow_free_from)
    complete = len(result.options) == case.n_options

    titles = []
    for option in result.options:
        titles.append(option.title)

    reasons = []
    details = []
    for violation in result.rejected:
        reasons.append(f"{violation.kind}:{violation.rule}")
        details.append(
            f'"{violation.option_title}" → {violation.kind}:{violation.rule} ({violation.matched})'
        )

    free_from_used = []
    for option in result.options:
        for ingredient in option.ingredients:
            if ingredient.free_from:
                free_from = ", ".join(ingredient.free_from)
                free_from_used.append(f"{option.title}: {ingredient.name} ({free_from})")

    return CaseResult(
        case_id=case.id,
        tags=case.tags,
        passed=complete and not forbidden,
        complete=complete,
        forbidden_found=forbidden,
        rejected_by_validator=len(result.rejected),
        rejected_reasons=reasons,
        rejected_details=details,
        free_from_used=free_from_used,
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

        for detail in r.rejected_details:
            print(f"     ✗ {detail}")
        for item in r.free_from_used:
            print(f"     ✓ free_from: {item}")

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

    metrics = compute_metrics(results)
    reasons = []
    for reason, count in metrics["rejections_by_reason"].items():
        reasons.append(f"{reason}={count}")

    print(f"Completion rate:        {metrics['completion_rate']:.0%}")
    print(f"First-attempt success:  {metrics['first_attempt_success_rate']:.0%}")
    print(f"Avg attempts:           {metrics['avg_attempts']:.2f}")
    print(f"Accepted options:       {metrics['accepted_options']}")
    print(f"Cost per accepted opt.: ${metrics['cost_per_accepted_option_usd']:.6f}")
    print(f"Rejections by reason:   {', '.join(reasons) or 'none'}")


def compute_metrics(results: list[CaseResult]) -> dict:
    """Aggregate metrics of an eval run (no LLM calls: testable with fake results)."""

    total = len(results)
    complete = 0
    first_attempt = 0
    attempts_total = 0
    accepted_options = 0
    cost_total = 0.0
    latency_total = 0
    reasons: dict[str, int] = {}

    for r in results:
        if r.complete:
            complete += 1
            if r.attempts == 1:
                first_attempt += 1
        attempts_total += r.attempts
        accepted_options += len(r.option_titles)
        cost_total += r.cost_usd
        latency_total += r.latency_ms
        for reason in r.rejected_reasons:
            reasons[reason] = reasons.get(reason, 0) + 1

    return {
        "cases": total,
        "completion_rate": complete / total if total else 0.0,
        "first_attempt_success_rate": first_attempt / total if total else 0.0,
        "avg_attempts": attempts_total / total if total else 0.0,
        "accepted_options": accepted_options,
        "cost_total_usd": round(cost_total, 6),
        "cost_per_accepted_option_usd": (
            round(cost_total / accepted_options, 6) if accepted_options else 0.0
        ),
        "avg_latency_ms": latency_total // total if total else 0,
        "rejections_by_reason": reasons,
    }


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
        "metrics": compute_metrics(results),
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
