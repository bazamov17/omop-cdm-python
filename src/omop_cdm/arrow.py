"""Shared Arrow types for files and Iceberg."""
import pyarrow as pa

from .schema import Field, table_fields


def arrow_type(field: Field) -> pa.DataType:
    return {
        "integer": pa.int64(),
        "float": pa.float64(),
        "date": pa.date32(),
        "datetime": pa.timestamp("us"),
        "varchar": pa.string(),
    }[field.kind]


def arrow_schema(version: str, table: str) -> pa.Schema:
    return pa.schema([
        pa.field(f.name, arrow_type(f), nullable=not f.required)
        for f in table_fields(version, table)
    ])
