"""Check declared CDM foreign keys against the current storage."""
from collections import Counter

from .errors import OMOPError
from .schema import schema, table_fields


def existing_values(backend, table: str, field: str, values: set) -> set:
    """Find requested keys, using indexed queries when the backend supports them."""
    if hasattr(backend, "existing_values"):
        return backend.existing_values(table, field, values)
    # Iceberg catalogs may not support point lookups. Stop scanning once found.
    remaining = set(values)
    for batch in backend.read(table, 10000):
        remaining.difference_update(row.get(field) for row in batch)
        if not remaining:
            break
    return values - remaining


class ReferenceChecks:
    def __init__(self, version: str, table: str):
        self.fields = []
        tables = schema(version)
        for field in table_fields(version, table):
            if not field.foreign_table:
                continue
            target = field.foreign_table
            key = field.foreign_field
            if target not in tables or key not in {f.name for f in tables[target]}:
                raise OMOPError("reference_metadata_error", "A declared reference target is unavailable.")
            self.fields.append((field.name, target, key))
        self.missing = Counter()
        self.checked = 0

    def add_batch(self, rows: list[dict], backend):
        self.checked += len(rows)
        requests = {}
        for field, target, key in self.fields:
            values = [row[field] for row in rows if row.get(field) is not None
                      and not (target == "concept" and row[field] == 0)]
            requests.setdefault((target, key), []).append((field, values))
        for (target, key), fields in requests.items():
            values = {value for _, items in fields for value in items}
            if not values:
                continue
            found = existing_values(backend(), target, key, values)
            for field, items in fields:
                self.missing[field] += sum(value not in found for value in items)

    def report(self) -> dict:
        return {
            "records_checked": self.checked,
            "missing_references": sum(self.missing.values()),
            "fields": [
                {"field": field, "target_table": target, "target_field": key,
                 "missing": self.missing[field]}
                for field, target, key in self.fields if self.missing[field]
            ],
        }
