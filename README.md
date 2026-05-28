# precificador

![Python](https://img.shields.io/badge/Python-3.11+-blue)

API de precificação B2B: ETL diário do ERP → cache SQLite → **FastAPI** + tela web para consulta por `cliente_id` e `produto_id`.

## Problema que resolve

Consultar preço no ERP em tempo real é lento e instável. O ETL materializa regras de lista, cliente e produto no SQLite; a API responde só do cache durante o dia.

## Screenshot

![Interface](screenshots/01-precificador-ui.png)

## Stack

Python · FastAPI · SQLite · pyodbc · SQL Server · HTML/JS (frontend)

## Como rodar

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
copy .env.example .env
python run_precificador.py
```

API: `http://localhost:8000` · Docs: `http://localhost:8000/docs`

## Endpoint principal

`GET /precificar?cliente_id=<id>&produto_id=<id>`

## Configuração

Ver `.env.example` (`SQLSERVER_*`, `SQLITE_PATH`, `DATA_SOURCE`).

## Screenshots (regenerar)

```powershell
npm init -y
npm install playwright
node scripts/capture-portfolio-screenshots.mjs
```

## Autor

**Caio Santana** — Comercial / Sales Ops · Python & SQL
