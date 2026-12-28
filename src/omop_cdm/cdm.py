"""The public facade for setup and data movement."""
from pathlib import Path

from .backends import backend_for
from .config import Config, StorageConfig
from .formats import portable_batches, read_file, write_file
from .model import get_model
from .planning import setup_plan
from .schema import table_fields
from .validation import validate_record


class CDM:
    def __init__(self, version: str = "5.4", storage: StorageConfig | dict | None = None):
        self.config = Config(version=version, storage=storage or StorageConfig())
        self._backend = None

    @classmethod
    def from_config(cls, path: str | Path) -> "CDM":
        config = Config.load(path)
        return cls(config.version, config.storage)

    def model(self, table: str):
        """Return the model for this CDM's version."""
        return get_model(table, self.config.version)

    @property
    def backend(self):
        if self._backend is None:
            self._backend = backend_for(self.config.storage, self.config.version)
        return self._backend

    def setup(self, dry_run: bool = False, *, with_constraints: bool = False,
              with_indices: bool = False) -> dict:
        if dry_run:
            return setup_plan(self.config, with_constraints=with_constraints, with_indices=with_indices)
        if self.config.storage.type in ("mongodb", "iceberg"):
            if with_constraints or with_indices:
                raise ValueError("SQL constraint and index options do not apply to this backend")
            return self.backend.setup()
        return self.backend.setup(with_constraints=with_constraints, with_indices=with_indices)

    def validate(self, table: str, records=None, batch_size: int = 10000) -> dict:
        table_fields(self.config.version, table)
        self._check_batch_size(batch_size)
        if records is None:
            batches = self.backend.read(table, batch_size)
        else:
            batches = (records,)
        count = 0
        for batch in batches:
            for row in batch:
                validate_record(self.config.version, table, row)
                count += 1
        return {"status": "valid", "records": count, "table": table}

    def import_data(self, table: str, source: str | Path, format: str,
                    batch_size: int = 10000) -> dict:
        table_fields(self.config.version, table)
        self._check_batch_size(batch_size)
        count = 0
        for batch in read_file(source, format, batch_size):
            rows = [validate_record(self.config.version, table, row) for row in batch]
            self.backend.write(table, rows)
            count += len(rows)
        return {"status": "imported", "records": count, "table": table}

    def export(self, table: str, format: str, destination: str | Path,
               batch_size: int = 10000) -> dict:
        table_fields(self.config.version, table)
        self._check_batch_size(batch_size)
        batches = portable_batches(self.backend.read(table, batch_size), self.config.version, table)
        count = write_file(destination, format, batches,
                           self.config.version, table)
        return {"status": "exported", "records": count, "table": table}

    def transfer(self, table: str, destination: "CDM", batch_size: int = 10000) -> dict:
        self._check_batch_size(batch_size)
        if self.config.version != destination.config.version:
            raise ValueError("Transfer requires matching CDM versions")
        table_fields(self.config.version, table)
        count = 0
        for batch in self.backend.read(table, batch_size):
            rows = [validate_record(self.config.version, table, row) for row in batch]
            destination.backend.write(table, rows)
            count += len(rows)
        return {"status": "transferred", "records": count, "table": table}

    @staticmethod
    def _check_batch_size(batch_size: int):
        if batch_size < 1:
            raise ValueError("batch_size must be positive")

    def close(self):
        if self._backend is not None:
            self._backend.close()
            self._backend = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
