import sqlite3
from datetime import UTC, datetime

from sqlalchemy import create_engine, text

from precificador.config.settings import get_settings
from precificador.repositories.cache_repository import ensure_cache_database


def fetch_pricing_dataset() -> list[dict[str, object]]:
    settings = get_settings()
    engine = create_engine(settings.sqlserver_connection_string, future=True)

    query = text(
        """
        WITH latest_sales AS (
            SELECT
                CAST(n.CLIENTE AS BIGINT) AS cliente_id,
                TRY_CAST(i.MATERIAL AS BIGINT) AS produto_id,
                f.UF AS uf_cliente,
                CAST(i.PERCICMS AS FLOAT) AS icms_percent,
                CAST(i.VLRUNITARIO AS FLOAT) AS ultima_venda_preco,
                CAST(n.DTEMISSAO AS DATETIME) AS ultima_venda_data,
                ROW_NUMBER() OVER (
                    PARTITION BY n.CLIENTE, TRY_CAST(i.MATERIAL AS BIGINT)
                    ORDER BY n.DTEMISSAO DESC, n.CODIGO DESC, i.CODIGO DESC
                ) AS rn
            FROM FN_NFS n
            JOIN FN_NFSITENS i ON i.NFS = n.CODIGO
            JOIN FN_FORNECEDORES f ON f.CODIGO = n.CLIENTE
            WHERE n.STATUSNF <> 'C'
              AND TRY_CAST(i.MATERIAL AS BIGINT) IS NOT NULL
        ),
        costs AS (
            SELECT
                x.produto_id,
                MAX(x.custo) AS custo
            FROM (
                SELECT
                    TRY_CAST(d.MATERIAL AS BIGINT) AS produto_id,
                    CASE
                        WHEN TRY_CAST(d.CKFABRICADO AS INT) = 2 THEN CAST(m.VLRCOMPRAULTIMA AS FLOAT)
                        WHEN TRY_CAST(d.CKFABRICADO AS INT) = 1 THEN CAST(d.VLRCONJUNTO AS FLOAT)
                        WHEN d.VLRCONJUNTO IS NOT NULL THEN CAST(d.VLRCONJUNTO AS FLOAT)
                        ELSE CAST(m.VLRCOMPRAULTIMA AS FLOAT)
                    END AS custo
                FROM PR_DESENHO d
                LEFT JOIN MT_MATERIALCOMP m
                    ON CAST(m.MATERIAL AS VARCHAR(50)) = CAST(d.MATERIAL AS VARCHAR(50))
                   AND m.FILIAL = 1

                UNION ALL

                SELECT
                    TRY_CAST(m.MATERIAL AS BIGINT) AS produto_id,
                    CAST(m.VLRCOMPRAULTIMA AS FLOAT) AS custo
                FROM MT_MATERIALCOMP m
                WHERE m.FILIAL = 1
            ) x
            WHERE x.produto_id IS NOT NULL
              AND x.custo IS NOT NULL
            GROUP BY x.produto_id
        )
        SELECT
            s.cliente_id,
            s.produto_id,
            s.uf_cliente,
            s.icms_percent,
            c.custo,
            s.ultima_venda_preco,
            s.ultima_venda_data,
            DATEDIFF(DAY, s.ultima_venda_data, GETDATE()) AS dias_desde_ultima_venda
        FROM latest_sales s
        LEFT JOIN costs c ON c.produto_id = s.produto_id
        WHERE s.rn = 1
        """
    )

    with engine.connect() as conn:
        rows = conn.execute(query).mappings().all()
    return [dict(row) for row in rows]


def refresh_sqlite_cache() -> int:
    db_path = ensure_cache_database()
    dataset = fetch_pricing_dataset()
    updated_at = datetime.now(UTC).isoformat()

    with sqlite3.connect(db_path) as conn:
        conn.execute("DELETE FROM precificador_cache")
        conn.executemany(
            """
            INSERT INTO precificador_cache (
                cliente_id,
                produto_id,
                uf_cliente,
                icms_percent,
                custo,
                ultima_venda_preco,
                ultima_venda_data,
                dias_desde_ultima_venda,
                updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    int(row["cliente_id"]),
                    int(row["produto_id"]),
                    row["uf_cliente"],
                    float(row["icms_percent"]) if row["icms_percent"] is not None else None,
                    float(row["custo"]) if row["custo"] is not None else None,
                    float(row["ultima_venda_preco"]) if row["ultima_venda_preco"] is not None else None,
                    row["ultima_venda_data"].isoformat() if row["ultima_venda_data"] is not None else None,
                    int(row["dias_desde_ultima_venda"]) if row["dias_desde_ultima_venda"] is not None else None,
                    updated_at,
                )
                for row in dataset
            ],
        )
        conn.commit()
    return len(dataset)


if __name__ == "__main__":
    total = refresh_sqlite_cache()
    print(f"Cache atualizado com {total} linhas")
