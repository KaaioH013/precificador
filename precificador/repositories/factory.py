from precificador.config.settings import get_settings
from precificador.repositories.interfaces import PricingRepository
from precificador.repositories.cache_repository import CachePricingRepository
from precificador.repositories.mock_repository import MockPricingRepository


def get_pricing_repository() -> PricingRepository:
    settings = get_settings()
    if settings.data_source == "mock":
        return MockPricingRepository()
    # Em runtime de API, qualquer modo nao-mock usa apenas o cache SQLite.
    return CachePricingRepository()
