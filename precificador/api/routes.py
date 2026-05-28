from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from precificador.models.schemas import HealthResponse, PrecificarResponse
from precificador.repositories.cache_repository import CachePricingRepository
from precificador.services.pricing_service import PricingService


router = APIRouter()
FRONTEND_FILE = Path(__file__).resolve().parents[2] / "frontend" / "index.html"


def get_pricing_service() -> PricingService:
    return PricingService()


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/cache-status")
def cache_status() -> dict[str, str | None]:
    repo = CachePricingRepository()
    return {"updated_at": repo.get_last_updated_at()}


@router.get("/")
def index() -> FileResponse:
    return FileResponse(FRONTEND_FILE)


@router.get("/precificar", response_model=PrecificarResponse)
def precificar(
    cliente_id: str = Query(..., min_length=1),
    produto_id: str = Query(..., min_length=1),
    service: PricingService = Depends(get_pricing_service),
) -> PrecificarResponse:
    result = service.calculate_price(cliente_id=cliente_id, produto_id=produto_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Nao foi possivel precificar para os parametros informados")
    return result
