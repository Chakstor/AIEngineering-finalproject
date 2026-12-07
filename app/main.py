from fastapi import FastAPI

app = FastAPI(
    title="AIEngineering Final Project - Nutrition Copilot",
    version="0.1.0",
)

@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check: confirms the service is up."""
    return {"status": "ok"}