from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

PROMPTS_DIR = Path(__file__).parent

_env = Environment(
    loader=FileSystemLoader(PROMPTS_DIR),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)


def render_prompt(name: str, version: str, **variables: object) -> str:
    """Render prompts/<name>_<version>.j2 with the given variables."""
    template = _env.get_template(f"{name}_{version}.j2")

    return template.render(**variables).strip()
