import json
from pathlib import Path

from pydantic import BaseModel

from app.domain.models import Profile

PERSONAS_FILE = Path(__file__).parent.parent / "data" / "personas" / "personas.json"


class Persona(BaseModel):
    """A synthetic person used for evals and demos. Never a real patient."""

    id: str
    description: str
    profile: Profile


def load_personas(path: Path = PERSONAS_FILE) -> list[Persona]:
    """Read and validate every persona in the JSON file."""

    raw = json.loads(path.read_text(encoding="utf-8"))
    personas = []

    for item in raw:
        personas.append(Persona.model_validate(item))
    return personas
