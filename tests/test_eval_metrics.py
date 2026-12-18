from evals.run import CaseResult, compute_metrics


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
