from fastapi import FastAPI

from precificador.api.routes import router
from precificador.config.settings import get_settings
from precificador.repositories.cache_repository import ensure_cache_database


settings = get_settings()
app = FastAPI(title=settings.app_name)
app.include_router(router)


@app.on_event("startup")
def startup_prepare_cache() -> None:
	ensure_cache_database()
