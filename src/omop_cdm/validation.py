"""Record validation using the same generated models exposed to callers."""
from .model import get_model


def validate_record(version: str, table: str, record: dict) -> dict:
    return get_model(table, version).model_validate(record).model_dump()
