import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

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


def _load_cases() -> list[dict]:
    file_path = Path(__file__).parent / "data" / "homologated_cases.json"
    with file_path.open("r", encoding="utf-8") as fp:
        return json.load(fp)


CASES = _load_cases()


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_homologated_cases(case: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    ctx = case["context"]
    days_ago = ctx.get("last_sale_date_days_ago")

    last_sale_date = None
    if days_ago is not None:
        last_sale_date = datetime.now(UTC) - timedelta(days=int(days_ago))

    context = PricingContext(
        customer_uf=ctx.get("customer_uf"),
        icms_percent=ctx.get("icms_percent"),
        current_cost=ctx.get("current_cost"),
        last_sale_price=ctx.get("last_sale_price"),
        last_sale_date=last_sale_date,
        product_avg_sale_price=ctx.get("product_avg_sale_price"),
    )

    service = _build_service(monkeypatch, context)
    result = service.calculate_price(cliente_id="real", produto_id=case["id"])

    assert result is not None
    assert result.motivo_recomendacao == case["expected"]["motivo_recomendacao"]
    assert result.markup_recomendado == pytest.approx(case["expected"]["markup_recomendado"], rel=1e-3)
    assert result.preco_sugerido == pytest.approx(case["expected"]["preco_sugerido"], rel=1e-3)
