"""Versioned schema definitions from pinned OHDSI CSV files."""
import csv
import re
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files

from .errors import OMOPError


def _available_versions() -> tuple[str, ...]:
    names = {path.name for path in files("omop_cdm").joinpath("specs").iterdir()}
    versions = [
        match.group(1)
        for name in names
        if (match := re.fullmatch(r"(\d+\.\d+)_fields\.csv", name))
        and f"{match.group(1)}_tables.csv" in names
    ]
    return tuple(sorted(versions, key=lambda v: tuple(map(int, v.split(".")))))


VERSIONS = _available_versions()


def is_true(value: str) -> bool:
    return value.strip().lower() in ("true", "yes")


@dataclass(frozen=True)
class Field:
    name: str
    datatype: str
    required: bool
    primary_key: bool
    foreign_table: str | None
    foreign_field: str | None

    @property
    def kind(self) -> str:
        return self.datatype.split("(")[0].lower()

    @property
    def length(self) -> int | None:
        match = re.fullmatch(r"varchar\((\d+)\)", self.datatype, re.I)
        return int(match.group(1)) if match else None


@lru_cache
def schema(version: str = "5.4") -> dict[str, tuple[Field, ...]]:
    if version not in VERSIONS:
        raise ValueError(f"Unsupported CDM version {version!r}; choose {VERSIONS}")
    path = files("omop_cdm").joinpath("specs", f"{version}_fields.csv")
    tables: dict[str, list[Field]] = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            tables.setdefault(row["cdmTableName"].lower(), []).append(
                Field(
                    row["cdmFieldName"].strip('"').lower(),
                    row["cdmDatatype"].lower(),
                    is_true(row["isRequired"]),
                    is_true(row["isPrimaryKey"]),
                    row["fkTableName"].lower() if is_true(row["isForeignKey"]) else None,
                    row["fkFieldName"].lower() if is_true(row["isForeignKey"]) else None,
                )
            )
    return {name: tuple(fields) for name, fields in tables.items()}


def table_fields(version: str, table: str) -> tuple[Field, ...]:
    try:
        return schema(version)[table.lower()]
    except KeyError:
        raise OMOPError("unknown_table", "Unknown CDM table for the selected version.") from None
