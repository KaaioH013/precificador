from datetime import UTC, datetime

from precificador.models.schemas import LastSale, PrecificarResponse
from precificador.repositories.factory import get_pricing_repository


MARKUP_BOUNDS: dict[int, tuple[float, float]] = {
    18: (2.00, 2.75),
    17: (2.00, 2.50),
    12: (1.90, 2.50),
    7: (1.75, 2.25),
}

DEFAULT_ICMS = 18


def _clamp(value: float, min_value: float, max_value: float) -> float:
    return max(min_value, min(value, max_value))


class PricingService:
    def __init__(self) -> None:
        self.repository = get_pricing_repository()

    def _resolve_markup_bounds(self, icms_percent: float | None) -> tuple[int, tuple[float, float]]:
        if icms_percent is None:
            return DEFAULT_ICMS, MARKUP_BOUNDS[DEFAULT_ICMS]

        icms_bucket = int(round(icms_percent))
        if icms_bucket not in MARKUP_BOUNDS:
            return DEFAULT_ICMS, MARKUP_BOUNDS[DEFAULT_ICMS]

        return icms_bucket, MARKUP_BOUNDS[icms_bucket]

    def calculate_price(self, cliente_id: str, produto_id: str) -> PrecificarResponse | None:
        ctx = self.repository.get_pricing_context(cliente_id=cliente_id, produto_id=produto_id)
        if ctx is None:
            return None

        uf = ctx.customer_uf
        icms_raw = ctx.icms_percent
        icms, (mk_min, mk_max) = self._resolve_markup_bounds(icms_raw)

        cost = ctx.current_cost
        if cost is None or cost <= 0:
            return None

        now = datetime.now(UTC)
        last_sale = None
        markup_atual = None
        markup_recomendado = None
        dias_desde_ultima_venda = None
        motivo = ""

        if ctx.last_sale_price is not None and ctx.last_sale_date is not None:
            last_sale = LastSale(price=ctx.last_sale_price, date=ctx.last_sale_date)
            markup_atual = ctx.last_sale_price / cost if cost else None
            dias_desde_ultima_venda = (now.date() - ctx.last_sale_date.date()).days

            if markup_atual is None:
                return None

            if dias_desde_ultima_venda is not None and dias_desde_ultima_venda > 365:
                preco_referencia = ctx.last_sale_price * 1.12
                markup_recomendado = max(mk_min, preco_referencia / cost)
                motivo = "ultima_venda_acima_12_meses_reajuste_12_percent"
            elif markup_atual < mk_min:
                markup_recomendado = mk_min
                motivo = "aplicacao_markup_minimo_obrigatorio"
            elif markup_atual > mk_max:
                markup_recomendado = max(mk_min, markup_atual)
                motivo = "acima_markup_maximo_mantem_preco"
            else:
                markup_recomendado = markup_atual
                motivo = "markup_dentro_da_faixa"
        else:
            avg_price = ctx.product_avg_sale_price
            if avg_price and avg_price > 0:
                markup_base = avg_price / cost
                markup_recomendado = _clamp(markup_base, mk_min, mk_max)
                motivo = "sem_historico_cliente_media_produto"
            else:
                markup_recomendado = mk_min
                motivo = "sem_historico_usando_markup_minimo"

        preco_sugerido = cost * markup_recomendado
        preco_piso = cost * mk_min
        desconto_maximo_permitido = max(0.0, preco_sugerido - preco_piso)

        return PrecificarResponse(
            cliente_id=cliente_id,
            produto_id=produto_id,
            uf_cliente=uf,
            icms_percent=round(icms_raw if icms_raw is not None else float(icms), 2),
            custo_atual=round(cost, 2),
            ultima_venda=last_sale,
            dias_desde_ultima_venda=dias_desde_ultima_venda,
            markup_minimo=mk_min,
            markup_maximo=mk_max,
            markup_atual=round(markup_atual, 4) if markup_atual is not None else None,
            markup_recomendado=round(markup_recomendado, 4),
            preco_sugerido=round(preco_sugerido, 2),
            desconto_maximo_permitido=round(desconto_maximo_permitido, 2),
            motivo_recomendacao=motivo,
        )
