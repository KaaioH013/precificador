from datetime import UTC, datetime, timedelta

import pytest

from precificador.repositories.interfaces import PricingContext
from precificador.services.pricing_service import PricingService


class _FakeRepository:
    def __init__(self, context: PricingContext | None) -> None:
        self._context = context

    def get_pricing_context(self, cliente_id: str, produto_id: str) -> PricingContext | None:
        return self._context


def _build_service(monkeypatch: pytest.MonkeyPatch, context: PricingContext | None) -> PricingService:
    fake_repo = _FakeRepository(context)
    monkeypatch.setattr("precificador.services.pricing_service.get_pricing_repository", lambda: fake_repo)
    return PricingService()


def test_markup_bounds_updated(monkeypatch: pytest.MonkeyPatch) -> None:
    service = _build_service(monkeypatch, None)

    assert service._resolve_markup_bounds(18) == (18, (2.0, 2.75))
    assert service._resolve_markup_bounds(17) == (17, (2.0, 2.5))
    assert service._resolve_markup_bounds(12) == (12, (1.9, 2.5))
    assert service._resolve_markup_bounds(7) == (7, (1.75, 2.25))


def test_below_minimum_forces_minimum_markup(monkeypatch: pytest.MonkeyPatch) -> None:
    context = PricingContext(
        customer_uf="SP",
        icms_percent=7.0,
        current_cost=100.0,
        last_sale_price=150.0,
        last_sale_date=datetime.now(UTC) - timedelta(days=20),
        product_avg_sale_price=None,
    )
    service = _build_service(monkeypatch, context)

    result = service.calculate_price(cliente_id="1", produto_id="1")

    assert result is not None
    assert result.markup_recomendado == 1.75
    assert result.motivo_recomendacao == "aplicacao_markup_minimo_obrigatorio"


def test_older_than_12_months_applies_12_percent_adjustment(monkeypatch: pytest.MonkeyPatch) -> None:
    context = PricingContext(
        customer_uf="SP",
        icms_percent=7.0,
        current_cost=100.0,
        last_sale_price=200.0,
        last_sale_date=datetime.now(UTC) - timedelta(days=400),
        product_avg_sale_price=None,
    )
    service = _build_service(monkeypatch, context)

    result = service.calculate_price(cliente_id="1", produto_id="2")

    assert result is not None
    assert result.markup_recomendado == pytest.approx(2.24, rel=1e-3)
    assert result.preco_sugerido == pytest.approx(224.0, rel=1e-3)
    assert result.desconto_maximo_permitido == pytest.approx(49.0, rel=1e-3)
    assert result.motivo_recomendacao == "ultima_venda_acima_12_meses_reajuste_12_percent"


def test_above_max_recent_sale_keeps_current_markup(monkeypatch: pytest.MonkeyPatch) -> None:
    context = PricingContext(
        customer_uf="SP",
        icms_percent=7.0,
        current_cost=100.0,
        last_sale_price=260.0,
        last_sale_date=datetime.now(UTC) - timedelta(days=45),
        product_avg_sale_price=None,
    )
    service = _build_service(monkeypatch, context)

    result = service.calculate_price(cliente_id="2", produto_id="3")

    assert result is not None
    assert result.markup_recomendado == pytest.approx(2.6, rel=1e-3)
    assert result.preco_sugerido == pytest.approx(260.0, rel=1e-3)
    assert result.motivo_recomendacao == "acima_markup_maximo_mantem_preco"


def test_no_history_uses_product_average_clamped_by_bounds(monkeypatch: pytest.MonkeyPatch) -> None:
    context = PricingContext(
        customer_uf="SP",
        icms_percent=18.0,
        current_cost=100.0,
        last_sale_price=None,
        last_sale_date=None,
        product_avg_sale_price=400.0,
    )
    service = _build_service(monkeypatch, context)

    result = service.calculate_price(cliente_id="3", produto_id="4")

    assert result is not None
    assert result.markup_recomendado == 2.75
    assert result.preco_sugerido == 275.0
    assert result.motivo_recomendacao == "sem_historico_cliente_media_produto"


def test_no_history_without_average_uses_minimum_markup(monkeypatch: pytest.MonkeyPatch) -> None:
    context = PricingContext(
        customer_uf="SP",
        icms_percent=18.0,
        current_cost=100.0,
        last_sale_price=None,
        last_sale_date=None,
        product_avg_sale_price=None,
    )
    service = _build_service(monkeypatch, context)

    result = service.calculate_price(cliente_id="4", produto_id="5")

    assert result is not None
    assert result.markup_recomendado == 2.0
    assert result.preco_sugerido == 200.0
    assert result.motivo_recomendacao == "sem_historico_usando_markup_minimo"
