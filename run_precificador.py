import socket
import threading
import time
from datetime import datetime

import uvicorn

from precificador.config.settings import get_settings
from precificador.etl.etl_update_pricing import refresh_sqlite_cache
from precificador.repositories.cache_repository import ensure_cache_database


def _local_ip() -> str:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except OSError:
        return "127.0.0.1"


def _etl_scheduler() -> None:
    # Executa continuamente e dispara o ETL diario as 17:30.
    last_run_date = None
    while True:
        now = datetime.now()
        if now.hour == 17 and now.minute == 30 and last_run_date != now.date():
            try:
                total = refresh_sqlite_cache()
                print(f"[ETL] Atualizacao diaria concluida: {total} linhas")
            except Exception as exc:  # noqa: BLE001
                print(f"[ETL] Falha na atualizacao diaria: {exc}")
            last_run_date = now.date()
        time.sleep(30)


def main() -> None:
    settings = get_settings()
    ensure_cache_database()

    # Primeira carga ao subir a aplicacao.
    try:
        total = refresh_sqlite_cache()
        print(f"[ETL] Carga inicial concluida: {total} linhas")
    except Exception as exc:  # noqa: BLE001
        print(f"[ETL] Carga inicial falhou: {exc}")

    t = threading.Thread(target=_etl_scheduler, daemon=True)
    t.start()

    ip = _local_ip()
    print(f"Precificador rodando em: http://{ip}:8000")
    print("Tambem disponivel em: http://127.0.0.1:8000")
    print(f"SQLite cache em: {settings.sqlite_path}")

    uvicorn.run("precificador.main:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
