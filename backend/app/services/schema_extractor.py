import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.schemas.db_metadata import (
    ColumnInfo, DatabaseMetadata, ForeignKeyInfo, SchemaInfo, TableInfo,
)

logger = logging.getLogger(__name__)

EXCLUDED = ("pg_catalog", "information_schema")

COLUMNS_SQL = """
    SELECT c.table_schema, c.table_name, c.column_name, c.data_type,
           c.is_nullable = 'YES' AS nullable
    FROM information_schema.columns c
    JOIN information_schema.tables t
      ON t.table_schema = c.table_schema AND t.table_name = c.table_name
    WHERE t.table_type = 'BASE TABLE'
      AND c.table_schema <> ALL(%(excluded)s)
    ORDER BY c.table_schema, c.table_name, c.ordinal_position
"""

PK_SQL = """
    SELECT kcu.table_schema, kcu.table_name, kcu.column_name
    FROM information_schema.table_constraints tc
    JOIN information_schema.key_column_usage kcu
      ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
    WHERE tc.constraint_type = 'PRIMARY KEY'
      AND tc.table_schema <> ALL(%(excluded)s)
"""

FK_SQL = """
    SELECT kcu.table_schema, kcu.table_name, kcu.column_name,
           ccu.table_schema AS ref_schema, ccu.table_name AS ref_table,
           ccu.column_name AS ref_column
    FROM information_schema.table_constraints tc
    JOIN information_schema.key_column_usage kcu
      ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
    JOIN information_schema.constraint_column_usage ccu
      ON tc.constraint_name = ccu.constraint_name AND tc.table_schema = ccu.table_schema
    WHERE tc.constraint_type = 'FOREIGN KEY'
      AND tc.table_schema <> ALL(%(excluded)s)
"""


class SchemaExtractor:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def extract(self) -> DatabaseMetadata:
        params = {"excluded": list(EXCLUDED)}
        with self._pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT current_database() AS db")
            db_name = cur.fetchone()["db"]
            cur.execute(COLUMNS_SQL, params)
            column_rows = cur.fetchall()
            cur.execute(PK_SQL, params)
            pk_set = {(r["table_schema"], r["table_name"], r["column_name"]) for r in cur.fetchall()}
            cur.execute(FK_SQL, params)
            fk_rows = cur.fetchall()

        # schema -> table -> TableInfo  (dicts keep insertion order = ORDER BY order)
        tree: dict[str, dict[str, TableInfo]] = {}
        for r in column_rows:
            s, t = r["table_schema"], r["table_name"]
            table = tree.setdefault(s, {}).setdefault(t, TableInfo(name=t))
            table.columns.append(ColumnInfo(
                name=r["column_name"],
                data_type=r["data_type"],
                nullable=r["nullable"],
                is_primary_key=(s, t, r["column_name"]) in pk_set,
            ))

        for r in fk_rows:
            table = tree.get(r["table_schema"], {}).get(r["table_name"])
            if table:
                table.foreign_keys.append(ForeignKeyInfo(
                    column=r["column_name"], ref_schema=r["ref_schema"],
                    ref_table=r["ref_table"], ref_column=r["ref_column"],
                ))

        metadata = DatabaseMetadata(
            database=db_name,
            generated_at=datetime.now(timezone.utc),
            schemas=[SchemaInfo(name=s, tables=list(tables.values())) for s, tables in tree.items()],
        )
        table_count = sum(len(s.tables) for s in metadata.schemas)
        logger.info("Schema extracted: %d schemas, %d tables", len(metadata.schemas), table_count)
        return metadata

    @staticmethod
    def save(metadata: DatabaseMetadata, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(metadata.model_dump_json(indent=2), encoding="utf-8")
        os.replace(tmp, path)          # atomic: never leaves a half-written file
        logger.info("Schema saved to %s", path.resolve())