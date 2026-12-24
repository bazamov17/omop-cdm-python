"""Create and cache Pydantic models from the selected CDM schema."""
from datetime import date, datetime
from functools import lru_cache

from pydantic import BaseModel, ConfigDict, Field, create_model

from .schema import table_fields


class CDMRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


_TYPES = {"integer": int, "float": float, "date": date, "datetime": datetime, "varchar": str}


def get_model(table: str, version: str = "5.4") -> type[CDMRecord]:
    """Return the cached model for a table and CDM version."""
    return _get_model(table.lower(), version)


@lru_cache(maxsize=None)
def _get_model(table: str, version: str) -> type[CDMRecord]:
    fields = {}
    for field in table_fields(version, table):
        try:
            annotation = _TYPES[field.kind]
        except KeyError:
            raise ValueError(f"Unsupported CDM datatype {field.datatype!r}") from None
        if not field.required:
            annotation = annotation | None
        options = {"max_length": field.length} if field.length is not None else {}
        fields[field.name] = (annotation, Field(... if field.required else None, **options))
    name = "".join(part.capitalize() for part in table.split("_"))
    return create_model(name, __base__=CDMRecord, **fields)
