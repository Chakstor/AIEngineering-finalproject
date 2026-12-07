from datetime import date

from app.domain.models import Season


def season_for(day: date) -> Season:
    """Meteorological season in the Northern Hemisphere (Spain)."""
    month = day.month
    if month in (12, 1, 2):
        return Season.WINTER
    if month in (3, 4, 5):
        return Season.SPRING
    if month in (6, 7, 8):
        return Season.SUMMER
    return Season.AUTUMN
