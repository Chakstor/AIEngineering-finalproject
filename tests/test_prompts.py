import pytest

from app.domain.examples import MenuExample
from app.domain.models import Profile
from app.prompts.loader import PROMPTS_DIR, render_prompt


def find_suggest_versions() -> list[str]:
    """Every suggest_vX.j2 file in the prompts folder -> ['v1', 'v2', ...]."""

    versions = []

    for path in sorted(PROMPTS_DIR.glob("suggest_v*.j2")):
        versions.append(path.stem.removeprefix("suggest_"))

    return versions


SUGGEST_VERSIONS = find_suggest_versions()


def render_suggest(version: str, profile: Profile) -> str:
    return render_prompt(
        "suggest",
        version,
        n_options=3,
        meal_type="breakfast",
        season="winter",
        profile=profile,
        rejected=[],
        accepted_titles=[],
        examples=[],
        free_from_allowed=[],
    )


@pytest.mark.parametrize("version", SUGGEST_VERSIONS)
def test_likes_line_is_omitted_when_there_are_no_likes(version: str) -> None:
    prompt = render_suggest(version, Profile())
    assert "Likes" not in prompt


@pytest.mark.parametrize("version", SUGGEST_VERSIONS)
def test_likes_line_is_present_when_there_are_likes(version: str) -> None:
    prompt = render_suggest(version, Profile(likes=["avena"]))
    assert "avena" in prompt


@pytest.mark.parametrize("version", SUGGEST_VERSIONS)
def test_no_feedback_block_on_first_attempt(version: str) -> None:
    prompt = render_suggest(version, Profile())
    assert "FEEDBACK" not in prompt


def test_v2_shows_the_examples_it_receives() -> None:
    example = MenuExample(plan_id="T001", day="lunes", text="Tortilla de calabacín\nfruta")

    prompt = render_prompt(
        "suggest",
        "v2",
        n_options=3,
        meal_type="dinner",
        season="winter",
        profile=Profile(),
        rejected=[],
        accepted_titles=[],
        examples=[example],
    )

    assert "EXAMPLES FROM THE NUTRITIONIST" in prompt
    assert "- Tortilla de calabacín / fruta" in prompt


def test_v3_tells_the_model_which_free_from_versions_it_may_use() -> None:
    prompt = render_prompt(
        "suggest",
        "v3",
        n_options=3,
        meal_type="breakfast",
        season="winter",
        profile=Profile(allergies=["gluten"]),
        rejected=[],
        accepted_titles=[],
        examples=[],
        free_from_allowed=["gluten"],
    )

    assert "gluten-free versions of bread" in prompt
    assert "lactose-free dairy" not in prompt
