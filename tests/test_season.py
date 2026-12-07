from datetime import date

import pytest

from app.domain.models import Season
from app.domain.season import season_for


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 12, 7), Season.WINTER),
        (date(2027, 2, 28), Season.WINTER),
        (date(2027, 3, 1), Season.SPRING),
        (date(2027, 8, 31), Season.SUMMER),
        (date(2027, 11, 30), Season.AUTUMN),
    ],
)
def test_season_for(day: date, expected: Season) -> None:
    assert season_for(day) == expected
