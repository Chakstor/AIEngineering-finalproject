import logging

from fastapi import APIRouter, Depends, HTTPException

from app.api.security import require_api_key
from app.domain.models import SuggestionRequest
from app.llm.client import get_llm_client
from app.services.suggestions import SuggestionResult, suggest_meals

logger = logging.getLogger(__name__)

router = APIRouter(tags=["suggestions"], dependencies=[Depends(require_api_key)])


@router.post("/suggestions", response_model=SuggestionResult)
def create_suggestions(request: SuggestionRequest) -> SuggestionResult:
    """Suggest meal options for a profile. The nutritionist always reviews them."""
    try:
        return suggest_meals(request, get_llm_client())
    except Exception as exc:
        logger.exception("suggestion_failed")
        raise HTTPException(status_code=502, detail="LLM provider error") from exc
