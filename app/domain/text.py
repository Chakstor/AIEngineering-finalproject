"""Text helpers shared by the validator and the ingredient table (no imports from app.domain)."""

import unicodedata


def normalize(text: str) -> str:
    """Lowercase and remove accents: 'Lácteos' -> 'lacteos'."""

    decomposed = unicodedata.normalize("NFD", text.lower().strip())
    return "".join(char for char in decomposed if unicodedata.category(char) != "Mn")


def word_variants(word: str) -> list[str]:
    """The word as written plus likely singular/plural forms: 'nueces' -> nueces, nuez, nuec."""

    normalized = normalize(word)
    candidates = [normalized]

    if normalized.endswith("ces"):
        candidates.append(normalized[:-3] + "z")  # nueces -> nuez
    if normalized.endswith("es"):
        candidates.append(normalized[:-2])  # champinones -> champinon
    if normalized.endswith("s"):
        candidates.append(normalized[:-1])  # uvas -> uva
    if normalized.endswith("z") and len(normalized) >= 4:
        candidates.append(normalized[:-1] + "c")  # nuez -> nuec (finds 'nueces'); not pez -> pec

    variants: list[str] = []
    for candidate in candidates:
        if len(candidate) >= 3 and candidate not in variants:
            variants.append(candidate)

    return variants
