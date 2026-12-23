from app.domain.text import normalize


def test_normalize_removes_accents_and_case() -> None:
    assert normalize(" Lácteos ") == "lacteos"
