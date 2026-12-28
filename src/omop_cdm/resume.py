"""Transactional checkpoints for SQLite and PostgreSQL imports."""
import hashlib
import json
import re
from pathlib import Path

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Integer,
    MetaData,
    String,
    Table,
    insert,
    select,
    update,
)

from .errors import OMOPError
from .formats import read_file
from .validation import validate_record

RESUMABLE_BACKENDS = ("sqlite", "postgresql")


def file_fingerprint(path: str | Path, *, version: str, table: str, format: str,
                     batch_size: int) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    metadata = [version, table.lower(), format, batch_size, digest.hexdigest()]
    return hashlib.sha256(json.dumps(metadata, separators=(",", ":")).encode()).hexdigest()


def import_resumable(backend, version: str, table: str, source: str | Path, format: str,
                     batch_size: int, resume_id: str) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", resume_id):
        raise OMOPError("invalid_resume_id", "Use 1 to 128 letters, digits, underscores or hyphens.")
    fingerprint = file_fingerprint(source, version=version, table=table, format=format,
                                   batch_size=batch_size)
    checkpoints = Table(
        "__omop_import_checkpoints", MetaData(),
        Column("job_id", String(128), primary_key=True),
        Column("fingerprint", String(64), nullable=False),
        Column("next_batch", Integer, nullable=False),
        Column("record_count", BigInteger, nullable=False),
        Column("complete", Boolean, nullable=False),
        schema=backend._namespace(),
    )
    checkpoints.create(backend.engine, checkfirst=True)
    with backend.engine.begin() as conn:
        state = conn.execute(select(checkpoints).where(checkpoints.c.job_id == resume_id)).mappings().first()
        if state is None:
            conn.execute(insert(checkpoints).values(job_id=resume_id, fingerprint=fingerprint,
                         next_batch=0, record_count=0, complete=False))
            start, count, complete = 0, 0, False
        else:
            if state["fingerprint"] != fingerprint:
                raise OMOPError("checkpoint_mismatch",
                                "The source or import settings differ from the saved checkpoint.")
            start, count, complete = state["next_batch"], state["record_count"], state["complete"]

    if complete:
        return {"status": "imported", "table": table, "records": count,
                "resumed_batches": start, "already_complete": True}

    next_batch = start
    for index, batch in enumerate(read_file(source, format, batch_size)):
        if index < start:
            continue
        rows = [validate_record(version, table, row) for row in batch]
        with backend.engine.begin() as conn:
            # Compare and advance the checkpoint in the same transaction as the rows.
            result = conn.execute(update(checkpoints).where(
                checkpoints.c.job_id == resume_id, checkpoints.c.fingerprint == fingerprint,
                checkpoints.c.next_batch == index, checkpoints.c.complete.is_(False),
            ).values(next_batch=index + 1, record_count=count + len(rows)))
            if result.rowcount != 1:
                raise OMOPError("checkpoint_conflict", "Another import changed this checkpoint.")
            conn.execute(backend._table(table).insert(), rows)
        count += len(rows)
        next_batch = index + 1

    with backend.engine.begin() as conn:
        result = conn.execute(update(checkpoints).where(
            checkpoints.c.job_id == resume_id, checkpoints.c.fingerprint == fingerprint,
            checkpoints.c.next_batch == next_batch, checkpoints.c.complete.is_(False),
        ).values(complete=True))
        if result.rowcount != 1:
            raise OMOPError("checkpoint_conflict", "Another import changed this checkpoint.")
    return {"status": "imported", "table": table, "records": count,
            "resumed_batches": start, "already_complete": False}
