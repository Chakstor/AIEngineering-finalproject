from fastapi import FastAPI

from app.api.suggestions import router as suggestions_router
from app.config import get_settings

app = FastAPI(
    title="AIEngineering Final Project - Nutrition Copilot",
    version="0.1.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check: confirms the service is up."""
    settings = get_settings()
    return {"status": "ok", "env": settings.app_env}


app.include_router(suggestions_router)
