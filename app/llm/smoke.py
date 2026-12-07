from app.domain.models import Goal, MealType, Profile, Season, SuggestionResponse
from app.llm.client import LLMClient

def main() -> None:
    profile = Profile(
        allergies=["frutos secos"],
        likes=["avena", "fruta"],
        dislikes=["caldos"],
        goal=Goal.GAIN_WEIGHT   
    )

    prompt = (
        f"Propose {3} different {MealType.BREAKFAST} options for {Season.WINTER}.\n\n"
        "HARD CONSTRAINTS (never break these):\n"
        f"- Allergies, must never appear in any form: {profile.allergies}\n"
        f"- Dislikes, must never appear: {profile.dislikes}\n\n"
        "SOFT PREFERENCES (inspiration, not requirements):\n"
        f"- Likes: {profile.likes}. You may use them, but do NOT include a liked food "
        "in every option. At least one option must use none of the liked foods.\n"
        f"- Season: {Season.WINTER}. Prefer seasonal ingredients when natural.\n\n"
        f"GOAL: {profile.goal}\n\n"
        "VARIETY: each option must be built around a different main ingredient."
    )

    client = LLMClient()
    data, info = client.complete_structured(
        system="You help a nutritionist draft meal ideas. Write all content in Spanish.",
        prompt=prompt,
        response_model=SuggestionResponse
    )

    for option in data.options:
        print(f"\n## {option.title}")
        for ing in option.ingredients:
            print(f" - {ing.name}: {ing.quantity}")
        print(f"Razón: {option.rationale}")

    print(f"\nmodel={info.model} cost=${info.cost_usd:.6f} latency={info.latency_ms}ms")
    

if __name__ == "__main__":
    main()