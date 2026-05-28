from sqlalchemy import create_engine, text

from precificador.config.settings import get_settings
from precificador.repositories.interfaces import PricingContext, PricingRepository


class SqlServerPricingRepository(PricingRepository):
    def __init__(self) -> None:
        self.settings = get_settings()
        self.engine = create_engine(self.settings.sqlserver_connection_string, future=True)

    def get_pricing_context(self, cliente_id: str, produto_id: str) -> PricingContext | None:
        latest_client_product_query = text(
            """
            SELECT TOP 1
                f.UF AS uf_cliente,
                CAST(i.VLRUNITARIO AS FLOAT) AS preco_venda,
                CAST(i.PERCICMS AS FLOAT) AS icms_percent,
                CAST(n.DTEMISSAO AS DATETIME) AS data_venda
            FROM FN_NFS n
            JOIN FN_NFSITENS i ON i.NFS = n.CODIGO
            JOIN FN_FORNECEDORES f ON f.CODIGO = n.CLIENTE
            WHERE n.STATUSNF <> 'C'
              AND n.CLIENTE = :cliente_id
              AND i.MATERIAL = :produto_id
            ORDER BY n.DTEMISSAO DESC, n.CODIGO DESC, i.CODIGO DESC
            """
        )

        avg_price_query = text(
            """
            SELECT
                AVG(CAST(i.VLRUNITARIO AS FLOAT)) AS avg_preco_venda
            FROM FN_NFS n
            JOIN FN_NFSITENS i ON i.NFS = n.CODIGO
            WHERE n.STATUSNF <> 'C'
              AND i.MATERIAL = :produto_id
            """
        )

        product_icms_query = text(
            """
            SELECT TOP 1
                CAST(i.PERCICMS AS FLOAT) AS icms_percent
            FROM FN_NFS n
            JOIN FN_NFSITENS i ON i.NFS = n.CODIGO
            WHERE n.STATUSNF <> 'C'
              AND i.MATERIAL = :produto_id
            ORDER BY n.DTEMISSAO DESC, n.CODIGO DESC, i.CODIGO DESC
            """
        )

        cost_query = text(
            """
            SELECT
                CASE
                    WHEN TRY_CAST(d.CKFABRICADO AS INT) = 2 THEN CAST(m.VLRCOMPRAULTIMA AS FLOAT)
                    WHEN TRY_CAST(d.CKFABRICADO AS INT) = 1 THEN CAST(d.VLRCONJUNTO AS FLOAT)
                    WHEN d.VLRCONJUNTO IS NOT NULL THEN CAST(d.VLRCONJUNTO AS FLOAT)
                    ELSE CAST(m.VLRCOMPRAULTIMA AS FLOAT)
                END AS custo_ref
            FROM PR_DESENHO d
            LEFT JOIN MT_MATERIALCOMP m
                ON CAST(m.MATERIAL AS VARCHAR(50)) = CAST(d.MATERIAL AS VARCHAR(50))
               AND m.FILIAL = 1
            WHERE CAST(d.MATERIAL AS VARCHAR(50)) = :produto_id
            ORDER BY d.DTATUALIZADO DESC, d.CODIGO DESC
            """
        )

        customer_uf_query = text(
            """
            SELECT TOP 1 UF AS uf_cliente
            FROM FN_FORNECEDORES
            WHERE CODIGO = :cliente_id
            """
        )

        params = {"cliente_id": cliente_id, "produto_id": produto_id}

        with self.engine.connect() as conn:
            latest = conn.execute(latest_client_product_query, params).mappings().first()
            avg_row = conn.execute(avg_price_query, params).mappings().first()
            product_icms_row = conn.execute(product_icms_query, params).mappings().first()
            cost_row = conn.execute(cost_query, params).mappings().first()
            customer_uf_row = conn.execute(customer_uf_query, {"cliente_id": cliente_id}).mappings().first()

        avg_price = avg_row["avg_preco_venda"] if avg_row else None
        cost_ref = cost_row["custo_ref"] if cost_row else None

        if avg_price is None and latest is None:
            return None

        uf = None
        if latest is not None:
            uf = latest["uf_cliente"]
        elif customer_uf_row is not None:
            uf = customer_uf_row["uf_cliente"]

        icms_percent = None
        if latest is not None and latest["icms_percent"] is not None:
            icms_percent = float(latest["icms_percent"])
        elif product_icms_row is not None and product_icms_row["icms_percent"] is not None:
            icms_percent = float(product_icms_row["icms_percent"])

        return PricingContext(
            customer_uf=str(uf) if uf else None,
            icms_percent=icms_percent,
            current_cost=float(cost_ref) if cost_ref is not None else None,
            last_sale_price=float(latest["preco_venda"]) if latest is not None else None,
            last_sale_date=latest["data_venda"] if latest is not None else None,
            product_avg_sale_price=float(avg_price) if avg_price is not None else None,
        )
