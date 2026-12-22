from collections.abc import Iterator

import psycopg
from psycopg_pool import ConnectionPool

from app.core.config import get_settings

settings = get_settings()
pool = ConnectionPool(
    conninfo=settings.database_url,
    min_size=settings.db_pool_min,
    max_size=settings.db_pool_max,
    open=False,                                          # opened in lifespan, not at import
    kwargs={"options": "-c statement_timeout=5000"},     # every query capped at 5 s
)


def get_conn() -> Iterator[psycopg.Connection]:
    with pool.connection() as conn:                      # borrow; returned to pool after request
        yield conn