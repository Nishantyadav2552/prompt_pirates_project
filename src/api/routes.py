"""FastAPI routes for the two hackathon deliverables."""

from fastapi import APIRouter, Depends, HTTPException

from src.orchestration.models import AnswerResponse, QueryRequest

from .models import ComparisonRequest, ComparisonResponse, OptionsResponse
from .runtime import ApplicationServices, get_runtime_services
from .services import options


router = APIRouter(prefix="/api")


@router.get("/options", response_model=OptionsResponse)
def get_options(services: ApplicationServices = Depends(get_runtime_services)):
    return options(services.catalog)


@router.post("/comparison", response_model=ComparisonResponse)
def compare(request: ComparisonRequest, services: ApplicationServices = Depends(get_runtime_services)):
    try:
        return services.comparison.compare(request)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Comparison backend unavailable: {type(exc).__name__}") from exc


@router.post("/questions", response_model=AnswerResponse)
def ask(request: QueryRequest, services: ApplicationServices = Depends(get_runtime_services)):
    try:
        return services.questions.ask(request)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Question backend unavailable: {type(exc).__name__}") from exc
