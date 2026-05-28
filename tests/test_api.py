import os

os.environ["DATA_SOURCE"] = "mock"

from fastapi.testclient import TestClient

from precificador.main import app


client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_index_page() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Precificador" in response.text


def test_precificar_success() -> None:
    response = client.get("/precificar", params={"cliente_id": "30993", "produto_id": "3901049009"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["cliente_id"] == "30993"
    assert payload["produto_id"] == "3901049009"
    assert payload["preco_sugerido"] > 0


def test_precificar_requires_query_params() -> None:
    response = client.get("/precificar")
    assert response.status_code == 422
