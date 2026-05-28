import sqlite3
from datetime import datetime
from pathlib import Path

from precificador.config.settings import get_settings
from precificador.repositories.interfaces import PricingContext, PricingRepository


def ensure_cache_database() -> Path:
    settings = get_settings()
    db_path = Path(settings.sqlite_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS precificador_cache (
                cliente_id INTEGER NOT NULL,
                produto_id INTEGER NOT NULL,
                uf_cliente TEXT,
                icms_percent REAL,
                custo REAL,
                ultima_venda_preco REAL,
                ultima_venda_data TEXT,
                dias_desde_ultima_venda INTEGER,
                updated_at TEXT,
                PRIMARY KEY (cliente_id, produto_id)
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_precificador_cache_produto
            ON precificador_cache (produto_id)
            """
        )
    return db_path


class CachePricingRepository(PricingRepository):
    def __init__(self) -> None:
        self.db_path = ensure_cache_database()

    def get_precificacao_base(self, cliente_id: str, produto_id: str) -> dict[str, object] | None:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                """
                SELECT
                    cliente_id,
                    produto_id,
                    uf_cliente,
                    icms_percent,
                    custo,
                    ultima_venda_preco,
                    ultima_venda_data,
                    dias_desde_ultima_venda,
                    updated_at
                FROM precificador_cache
                WHERE cliente_id = ? AND produto_id = ?
                """,
                (int(cliente_id), int(produto_id)),
            ).fetchone()

            if row is None:
                row = conn.execute(
                    """
                    SELECT
                        ? AS cliente_id,
                        p.produto_id,
                        p.uf_cliente,
                        p.icms_percent,
                        p.custo,
                        NULL AS ultima_venda_preco,
                        NULL AS ultima_venda_data,
                        NULL AS dias_desde_ultima_venda,
                        p.updated_at,
                                                (
                                                        SELECT AVG(pc.ultima_venda_preco)
                                                        FROM precificador_cache pc
                                                        WHERE pc.produto_id = p.produto_id
                                                            AND pc.icms_percent = p.icms_percent
                                                            AND pc.ultima_venda_preco IS NOT NULL
                                                ) AS avg_preco_produto_icms,
                        (
                            SELECT AVG(pc.ultima_venda_preco)
                            FROM precificador_cache pc
                            WHERE pc.produto_id = p.produto_id
                              AND pc.ultima_venda_preco IS NOT NULL
                        ) AS avg_preco_produto
                    FROM precificador_cache p
                    WHERE p.produto_id = ?
                    ORDER BY DATE(p.ultima_venda_data) DESC
                    LIMIT 1
                    """,
                    (int(cliente_id), int(produto_id)),
                ).fetchone()

        if row is None:
            return None

        base = dict(row)

        # If this is a fallback row (no direct client+product last sale),
        # resolve UF/ICMS from client history first, then product history.
        is_fallback = base.get("ultima_venda_preco") is None and base.get("ultima_venda_data") is None
        if is_fallback:
            resolved_icms = None
            resolved_uf = None
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row

                client_uf_row = conn.execute(
                    """
                    SELECT
                        uf_cliente,
                        COUNT(*) AS qtd,
                        MAX(DATE(ultima_venda_data)) AS dt_ref
                    FROM precificador_cache
                    WHERE cliente_id = ?
                      AND uf_cliente IS NOT NULL
                      AND TRIM(uf_cliente) <> ''
                    GROUP BY uf_cliente
                    ORDER BY qtd DESC, dt_ref DESC
                    LIMIT 1
                    """,
                    (int(cliente_id),),
                ).fetchone()
                if client_uf_row is not None:
                    resolved_uf = str(client_uf_row["uf_cliente"])
                    base["uf_cliente"] = resolved_uf

                client_icms_by_uf_row = None
                if resolved_uf:
                    client_icms_by_uf_row = conn.execute(
                        """
                        SELECT
                            icms_percent,
                            COUNT(*) AS qtd,
                            MAX(DATE(ultima_venda_data)) AS dt_ref
                        FROM precificador_cache
                        WHERE cliente_id = ?
                          AND uf_cliente = ?
                          AND icms_percent IS NOT NULL
                          AND icms_percent > 0
                        GROUP BY icms_percent
                        ORDER BY qtd DESC, dt_ref DESC
                        LIMIT 1
                        """,
                        (int(cliente_id), resolved_uf),
                    ).fetchone()

                if client_icms_by_uf_row is not None:
                    resolved_icms = float(client_icms_by_uf_row["icms_percent"])
                else:
                    client_icms_row = conn.execute(
                        """
                        SELECT
                            icms_percent,
                            COUNT(*) AS qtd,
                            MAX(DATE(ultima_venda_data)) AS dt_ref
                        FROM precificador_cache
                        WHERE cliente_id = ?
                          AND icms_percent IS NOT NULL
                          AND icms_percent > 0
                        GROUP BY icms_percent
                        ORDER BY qtd DESC, dt_ref DESC
                        LIMIT 1
                        """,
                        (int(cliente_id),),
                    ).fetchone()
                    if client_icms_row is not None:
                        resolved_icms = float(client_icms_row["icms_percent"])
                    else:
                        product_icms_by_uf_row = None
                        if resolved_uf:
                            product_icms_by_uf_row = conn.execute(
                                """
                                SELECT
                                    icms_percent,
                                    COUNT(*) AS qtd,
                                    MAX(DATE(ultima_venda_data)) AS dt_ref
                                FROM precificador_cache
                                WHERE produto_id = ?
                                  AND uf_cliente = ?
                                  AND icms_percent IS NOT NULL
                                  AND icms_percent > 0
                                GROUP BY icms_percent
                                ORDER BY qtd DESC, dt_ref DESC
                                LIMIT 1
                                """,
                                (int(produto_id), resolved_uf),
                            ).fetchone()

                        if product_icms_by_uf_row is not None:
                            resolved_icms = float(product_icms_by_uf_row["icms_percent"])
                        else:
                            product_icms_row = conn.execute(
                                """
                                SELECT
                                    icms_percent,
                                    COUNT(*) AS qtd,
                                    MAX(DATE(ultima_venda_data)) AS dt_ref
                                FROM precificador_cache
                                WHERE produto_id = ?
                                  AND icms_percent IS NOT NULL
                                  AND icms_percent > 0
                                GROUP BY icms_percent
                                ORDER BY qtd DESC, dt_ref DESC
                                LIMIT 1
                                """,
                                (int(produto_id),),
                            ).fetchone()
                            if product_icms_row is not None:
                                resolved_icms = float(product_icms_row["icms_percent"])

                if resolved_icms is not None:
                    base["icms_percent"] = resolved_icms
                    if resolved_uf:
                        avg_icms_row = conn.execute(
                            """
                            SELECT AVG(ultima_venda_preco) AS avg_preco_produto_icms
                            FROM precificador_cache
                            WHERE produto_id = ?
                              AND uf_cliente = ?
                              AND icms_percent = ?
                              AND ultima_venda_preco IS NOT NULL
                            """,
                            (int(produto_id), resolved_uf, resolved_icms),
                        ).fetchone()
                    else:
                        avg_icms_row = conn.execute(
                            """
                            SELECT AVG(ultima_venda_preco) AS avg_preco_produto_icms
                            FROM precificador_cache
                            WHERE produto_id = ?
                              AND icms_percent = ?
                              AND ultima_venda_preco IS NOT NULL
                            """,
                            (int(produto_id), resolved_icms),
                        ).fetchone()

                    if avg_icms_row is not None:
                        avg_icms = avg_icms_row["avg_preco_produto_icms"]
                        if avg_icms is not None:
                            base["avg_preco_produto_icms"] = avg_icms

        return base

    def get_last_updated_at(self) -> str | None:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT MAX(updated_at) AS updated_at
                FROM precificador_cache
                """
            ).fetchone()

        if row is None:
            return None
        return row[0]

    def get_pricing_context(self, cliente_id: str, produto_id: str) -> PricingContext | None:
        base = self.get_precificacao_base(cliente_id=cliente_id, produto_id=produto_id)
        if base is None:
            return None

        last_sale_date = None
        if base["ultima_venda_data"]:
            last_sale_date = datetime.fromisoformat(str(base["ultima_venda_data"]))

        return PricingContext(
            customer_uf=str(base["uf_cliente"]) if base["uf_cliente"] is not None else None,
            icms_percent=float(base["icms_percent"]) if base["icms_percent"] is not None else None,
            current_cost=float(base["custo"]) if base["custo"] is not None else None,
            last_sale_price=float(base["ultima_venda_preco"]) if base["ultima_venda_preco"] is not None else None,
            last_sale_date=last_sale_date,
            product_avg_sale_price=(
                float(base["avg_preco_produto_icms"])
                if base.get("avg_preco_produto_icms") is not None
                else (
                    float(base["avg_preco_produto"])
                    if base.get("avg_preco_produto") is not None
                    else None
                )
            ),
        )
