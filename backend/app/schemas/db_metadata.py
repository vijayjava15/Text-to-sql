from datetime import datetime

from pydantic import BaseModel, Field


class ColumnInfo(BaseModel):
    name: str
    data_type: str
    nullable: bool
    is_primary_key: bool = False


class ForeignKeyInfo(BaseModel):
    column: str
    ref_schema: str
    ref_table: str
    ref_column: str


class TableInfo(BaseModel):
    name: str
    columns: list[ColumnInfo] = Field(default_factory=list)
    foreign_keys: list[ForeignKeyInfo] = Field(default_factory=list)


class SchemaInfo(BaseModel):
    name: str
    tables: list[TableInfo] = Field(default_factory=list)


class DatabaseMetadata(BaseModel):
    database: str
    generated_at: datetime
    schemas: list[SchemaInfo] = Field(default_factory=list)