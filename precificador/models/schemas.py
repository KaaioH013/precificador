from datetime import datetime

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str


class LastSale(BaseModel):
    price: float
    date: datetime


class PrecificarResponse(BaseModel):
    cliente_id: str
    produto_id: str
    uf_cliente: str | None
    icms_percent: float
    custo_atual: float
    ultima_venda: LastSale | None
    dias_desde_ultima_venda: int | None
    markup_minimo: float
    markup_maximo: float
    markup_atual: float | None
    markup_recomendado: float
    preco_sugerido: float
    desconto_maximo_permitido: float
    motivo_recomendacao: str
