from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass
class PricingContext:
    customer_uf: str | None
    icms_percent: float | None
    current_cost: float | None
    last_sale_price: float | None
    last_sale_date: datetime | None
    product_avg_sale_price: float | None


class PricingRepository(Protocol):
    def get_pricing_context(self, cliente_id: str, produto_id: str) -> PricingContext | None:
        ...
