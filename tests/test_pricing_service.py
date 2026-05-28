import os

os.environ["DATA_SOURCE"] = "mock"

from precificador.services.pricing_service import PricingService


def test_calculate_price_success_with_mock_data() -> None:
    service = PricingService()
    result = service.calculate_price(cliente_id="30993", produto_id="3901049009")

    assert result is not None
    assert result.cliente_id == "30993"
    assert result.produto_id == "3901049009"
    assert result.preco_sugerido > 0
    assert result.markup_recomendado >= result.markup_minimo


def test_calculate_price_none_when_product_not_found() -> None:
    service = PricingService()
    result = service.calculate_price(cliente_id="99999", produto_id="SEM_PRODUTO")

    assert result is None
