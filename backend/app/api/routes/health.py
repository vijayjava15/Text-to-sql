from typing import Annotated
import psycopg
from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.health import HealthResponse
from app.db.pool import get_conn

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )


@router.get("/health/db")
def health_db(conn: psycopg.Connection = Depends(get_conn)) -> dict[str, str | int]:
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM olist_customers")
        (count,) = cur.fetchone()
    return {"status": "ok", "orders": count}