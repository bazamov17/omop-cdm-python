"""Configuration contains connection references, never credentials."""
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .schema import VERSIONS

SQL_DIALECTS = (
    "postgresql", "duckdb", "sqlite", "sqlite_extended", "bigquery", "sql_server",
    "oracle", "snowflake", "redshift", "synapse", "netezza", "pdw", "spark",
    "hive", "impala", "iris",
)
BACKENDS = (*SQL_DIALECTS, "mongodb", "iceberg")


class StorageConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: str = "sqlite"
    url_env: str = "OMOP_DATABASE_URL"
    namespace: str | None = None
    catalog: str = "omop"
    warehouse: str | None = None
    catalog_properties: dict[str, str] = Field(default_factory=dict)

    @field_validator("type")
    @classmethod
    def known_backend(cls, value: str) -> str:
        if value not in BACKENDS:
            raise ValueError(f"Unknown backend {value!r}; choose from {BACKENDS}")
        return value

    @field_validator("namespace")
    @classmethod
    def safe_namespace(cls, value: str | None) -> str | None:
        import re
        if value and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
            raise ValueError("namespace must be a single SQL identifier")
        return value


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: str = "5.4"
    storage: StorageConfig = Field(default_factory=StorageConfig)

    @field_validator("version")
    @classmethod
    def known_version(cls, value: str) -> str:
        if value not in VERSIONS:
            raise ValueError(f"Unsupported CDM version {value!r}")
        return value

    @classmethod
    def load(cls, path: str | Path) -> "Config":
        return cls.model_validate(yaml.safe_load(Path(path).read_text()))
