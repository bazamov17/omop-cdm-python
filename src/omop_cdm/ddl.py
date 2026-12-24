"""Render pinned OHDSI SQL scripts for a single namespace."""
from importlib.resources import files

from .config import SQL_DIALECTS, StorageConfig
from .schema import schema


def render_ddl(version: str, dialect: str, namespace: str, part: str = "ddl") -> str:
    schema(version)
    if not namespace:
        raise ValueError("A namespace is required")
    if dialect not in SQL_DIALECTS or part not in ("ddl", "primary_keys", "constraints", "indices"):
        raise ValueError("Unknown dialect or DDL part")
    StorageConfig(namespace=namespace)
    directory = files("omop_cdm").joinpath("ddl", version, dialect)
    candidates = [p for p in directory.iterdir() if p.name.endswith(f"_{part}.sql")]
    if len(candidates) != 1:
        raise ValueError(f"No OHDSI {part} script for {dialect} CDM {version}")
    return candidates[0].read_text(encoding="utf-8-sig").replace("@cdmDatabaseSchema", namespace)
