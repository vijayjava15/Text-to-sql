from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings
from app.db.pool import pool
import logging
from contextlib import asynccontextmanager
from app.core.config import get_settings
from app.services.schema_extractor import SchemaExtractor



logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool.open(wait=True, timeout=10)   # fail fast if DB is down
    logger.info("DB pool opened")
    extractor = SchemaExtractor(pool)
    metadata = extractor.extract()
    extractor.save(metadata, get_settings().schema_cache_path)
    app.state.db_metadata = metadata      # in-memory copy for requests
    yield
    pool.close()
    logger.info("DB pool closed")

def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        lifespan=lifespan

    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix=settings.api_prefix)

    @app.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        return {"message": f"{settings.app_name} is running", "docs": "/docs"}

    return app


app = create_app()
