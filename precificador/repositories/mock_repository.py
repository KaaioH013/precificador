from datetime import UTC, datetime, timedelta

from precificador.repositories.interfaces import PricingContext, PricingRepository


MOCK_ROWS: list[dict[str, object]] = [
    {
        "cliente_id": "30993",
        "produto_id": "3901049009",
        "preco_venda": 304.00,
        "icms_percent": 18.0,
        "custo": 120.00,
        "data_venda": datetime.now(UTC) - timedelta(days=25),
        "uf_cliente": "SP",
    },
    {
        "cliente_id": "40001",
        "produto_id": "3901049009",
        "preco_venda": 320.00,
        "icms_percent": 18.0,
        "custo": 120.00,
        "data_venda": datetime.now(UTC) - timedelta(days=70),
        "uf_cliente": "SP",
    },
    {
        "cliente_id": "50001",
        "produto_id": "3801015001",
        "preco_venda": 250.00,
        "icms_percent": 17.0,
        "custo": 100.00,
        "data_venda": datetime.now(UTC) - timedelta(days=120),
        "uf_cliente": "MG",
    },
]


class MockPricingRepository(PricingRepository):
    def get_pricing_context(self, cliente_id: str, produto_id: str) -> PricingContext | None:
        product_rows = [r for r in MOCK_ROWS if r["produto_id"] == produto_id]
        if not product_rows:
            return None

        client_rows = [
            r for r in product_rows if r["cliente_id"] == cliente_id
        ]

        last_client_row = None
        if client_rows:
            last_client_row = sorted(client_rows, key=lambda r: r["data_venda"], reverse=True)[0]

        avg_price = sum(float(r["preco_venda"]) for r in product_rows) / len(product_rows)
        latest_product_row = sorted(product_rows, key=lambda r: r["data_venda"], reverse=True)[0]

        # UF prioriza o proprio cliente; se nao existir, usa a referencia mais recente do produto.
        uf = (
            str(last_client_row["uf_cliente"])
            if last_client_row is not None
            else str(latest_product_row["uf_cliente"])
        )

        return PricingContext(
            customer_uf=uf,
            icms_percent=float(last_client_row["icms_percent"]) if last_client_row else float(latest_product_row["icms_percent"]),
            current_cost=float(latest_product_row["custo"]),
            last_sale_price=float(last_client_row["preco_venda"]) if last_client_row else None,
            last_sale_date=last_client_row["data_venda"] if last_client_row else None,
            product_avg_sale_price=float(avg_price),
        )
