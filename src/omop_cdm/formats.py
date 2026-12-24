"""Batch-oriented file readers and writers."""
import csv
import json
from collections.abc import Iterator
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from .arrow import arrow_schema
from .schema import table_fields

FORMATS = ("csv", "jsonl", "parquet")


def portable_batches(batches, version: str, table: str):
    fields = table_fields(version, table)
    for batch in batches:
        normalized = []
        for row in batch:
            output = dict(row)
            for field in fields:
                value = output.get(field.name)
                if field.kind == "date" and isinstance(value, datetime):
                    output[field.name] = value.date()
                elif isinstance(value, Decimal):
                    output[field.name] = int(value) if field.kind == "integer" else float(value)
            normalized.append(output)
        yield normalized


def read_file(path: str | Path, format: str, batch_size: int) -> Iterator[list[dict]]:
    if format == "parquet":
        for batch in pq.ParquetFile(path).iter_batches(batch_size=batch_size):
            yield batch.to_pylist()
        return
    if format not in ("csv", "jsonl"):
        raise ValueError(f"Unsupported format {format!r}")
    with Path(path).open(encoding="utf-8", newline="") as stream:
        records = csv.DictReader(stream) if format == "csv" else (json.loads(s) for s in stream if s.strip())
        batch = []
        for row in records:
            # CSV has no native null representation. Empty cells are interpreted as null.
            if format == "csv":
                row = {k: (None if v == "" else v) for k, v in row.items()}
            batch.append(row)
            if len(batch) == batch_size:
                yield batch
                batch = []
        if batch:
            yield batch


def write_file(path: str | Path, format: str, batches, version: str, table: str) -> int:
    if format not in FORMATS:
        raise ValueError(f"Unsupported format {format!r}")
    path = Path(path)
    schema = arrow_schema(version, table)
    count = 0
    if format == "parquet":
        with pq.ParquetWriter(path, schema) as writer:
            for batch in batches:
                writer.write_table(pa.Table.from_pylist(batch, schema=schema))
                count += len(batch)
    else:
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=schema.names) if format == "csv" else None
            if writer:
                writer.writeheader()
            for batch in batches:
                for row in batch:
                    if writer:
                        writer.writerow(row)
                    else:
                        stream.write(json.dumps(row, default=lambda v: v.isoformat()) + "\n")
                count += len(batch)
    return count
