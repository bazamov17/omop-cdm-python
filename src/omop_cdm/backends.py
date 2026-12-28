"""Small storage adapters. Connections are opened only when an operation needs them."""
import os
from collections.abc import Iterator
from datetime import date, datetime, time

import pyarrow as pa

from .arrow import arrow_schema
from .config import StorageConfig
from .ddl import render_ddl
from .errors import OMOPError
from .schema import schema, table_fields


def connection_value(config: StorageConfig) -> str:
    value = os.environ.get(config.url_env)
    if not value:
        raise OMOPError("missing_connection", "Set the configured connection environment variable for this backend.")
    return value


class SQLBackend:
    """SQLAlchemy connection with OHDSI DDL for the selected SQL dialect."""

    def __init__(self, config: StorageConfig, version: str):
        from sqlalchemy import create_engine
        self.config, self.version = config, version
        self.engine = create_engine(connection_value(config), hide_parameters=True)
        expected = {"sql_server": "mssql", "synapse": "mssql", "pdw": "mssql",
                    "sqlite_extended": "sqlite", "spark": "databricks"}.get(config.type, config.type)
        if self.engine.dialect.name != expected:
            self.engine.dispose()
            raise ValueError(f"Configured {config.type} but URL uses {self.engine.dialect.name}")

    def _namespace(self) -> str | None:
        return self.config.namespace or ("main" if self.config.type in
                                        ("sqlite", "sqlite_extended", "duckdb") else None)

    def setup(self, dry_run: bool = False, *, with_constraints: bool = False,
              with_indices: bool = False) -> dict:
        from sqlalchemy import inspect
        from sqlalchemy.schema import CreateSchema
        namespace = self._namespace()
        if not namespace:
            raise ValueError("Set storage.namespace to an existing database schema or dataset")
        parts = ["ddl"]
        if with_constraints:
            if self.config.type not in ("postgresql", "sql_server", "oracle"):
                raise ValueError("Constraint setup is available for PostgreSQL, SQL Server and Oracle")
            parts.extend(("primary_keys", "constraints"))
        if with_indices:
            if self.config.type not in ("postgresql", "sql_server", "oracle"):
                raise ValueError("Index setup is available for PostgreSQL, SQL Server and Oracle")
            parts.append("indices")
        scripts = [render_ddl(self.version, self.config.type, namespace, part) for part in parts]
        if dry_run:
            return {"status": "planned", "tables": len(schema(self.version))}
        inspector = inspect(self.engine)
        create_namespace = self.config.type in ("postgresql", "duckdb") and not inspector.has_schema(namespace)
        existing = {name.lower() for name in inspector.get_table_names(schema=namespace)} if not create_namespace else set()
        expected = set(schema(self.version))
        overlap = existing & expected
        if overlap == expected:
            if with_constraints or with_indices:
                raise ValueError("CDM tables already exist; apply additional DDL separately")
            return {"status": "exists", "tables": len(expected)}
        if overlap:
            raise ValueError("Partial CDM already exists; inspect it before running setup")
        import sqlparse
        with self.engine.begin() as conn:
            if create_namespace:
                conn.execute(CreateSchema(namespace, if_not_exists=True))
            for script in scripts:
                for statement in sqlparse.split(script):
                    if statement.strip():
                        conn.exec_driver_sql(statement)
        return {"status": "created", "tables": len(expected)}

    def _table(self, table: str):
        from sqlalchemy import Column, Date, DateTime, Float, Integer, MetaData, String, Table
        types = {"integer": Integer, "float": Float, "date": Date,
                 "datetime": DateTime, "varchar": String}
        return Table(table.lower(), MetaData(), *[
            Column(f.name, types[f.kind](), nullable=not f.required)
            for f in table_fields(self.version, table)
        ], schema=self._namespace())

    def read(self, table: str, batch_size: int) -> Iterator[list[dict]]:
        from sqlalchemy import select
        with self.engine.connect() as conn:
            result = conn.execution_options(stream_results=True).execute(select(self._table(table)))
            for batch in result.mappings().partitions(batch_size):
                yield [dict(row) for row in batch]

    def existing_values(self, table: str, field: str, values: set) -> set:
        from sqlalchemy import select
        column = self._table(table).c[field]
        found = set()
        items = list(values)
        with self.engine.connect() as conn:
            for offset in range(0, len(items), 500):
                found.update(conn.execute(select(column).where(
                    column.in_(items[offset:offset + 500])
                )).scalars())
        return found

    def write(self, table: str, rows: list[dict]) -> None:
        with self.engine.begin() as conn:
            conn.execute(self._table(table).insert(), rows)

    def close(self):
        self.engine.dispose()


class MongoBackend:
    def __init__(self, config: StorageConfig, version: str):
        from pymongo import MongoClient
        self.client = MongoClient(connection_value(config))
        if not config.namespace:
            raise ValueError("MongoDB requires storage.namespace as the database name")
        self.db = self.client[config.namespace]
        self.version = version

    def setup(self, dry_run: bool = False) -> dict:
        tables = schema(self.version)
        if dry_run:
            return {"status": "planned", "tables": len(tables)}
        existing = set(self.db.list_collection_names()) & set(tables)
        if existing and existing != set(tables):
            raise ValueError("Partial CDM collections already exist")
        if existing:
            return {"status": "exists", "tables": len(tables)}
        for name, fields in tables.items():
            types = {"integer": ["int", "long"], "float": ["double", "int", "long", "decimal"],
                     "date": ["date"], "datetime": ["date"], "varchar": ["string"]}
            properties = {f.name: {"bsonType": types[f.kind] + ([] if f.required else ["null"])}
                          for f in fields}
            self.db.create_collection(name, validator={"$jsonSchema": {
                "bsonType": "object", "properties": properties,
                "required": [f.name for f in fields if f.required],
            }})
            for f in fields:
                if f.primary_key:
                    self.db[name].create_index(f.name, unique=True)
        return {"status": "created", "tables": len(tables)}

    def read(self, table: str, batch_size: int) -> Iterator[list[dict]]:
        table_fields(self.version, table)
        batch = []
        for row in self.db[table].find({}, {"_id": 0}).batch_size(batch_size):
            batch.append(row)
            if len(batch) == batch_size:
                yield batch
                batch = []
        if batch:
            yield batch

    def existing_values(self, table: str, field: str, values: set) -> set:
        table_fields(self.version, table)
        found = set()
        items = list(values)
        for offset in range(0, len(items), 500):
            query = {field: {"$in": items[offset:offset + 500]}}
            found.update(row[field] for row in self.db[table].find(query, {field: 1, "_id": 0}))
        return found

    def write(self, table: str, rows: list[dict]) -> None:
        table_fields(self.version, table)
        def bson(value):
            if isinstance(value, date) and not isinstance(value, datetime):
                return datetime.combine(value, time())
            return value
        self.db[table].insert_many([{k: bson(v) for k, v in row.items()} for row in rows])

    def close(self):
        self.client.close()


class IcebergBackend:
    def __init__(self, config: StorageConfig, version: str):
        from pyiceberg.catalog import load_catalog
        if not config.namespace:
            raise ValueError("Iceberg requires storage.namespace")
        props = dict(config.catalog_properties)
        if config.warehouse:
            props["warehouse"] = config.warehouse
        if os.environ.get(config.url_env):
            props["uri"] = os.environ[config.url_env]
        self.catalog = load_catalog(config.catalog, **props)
        self.namespace, self.version = config.namespace, version

    def _id(self, table: str) -> str:
        table_fields(self.version, table)
        return f"{self.namespace}.{table.lower()}"

    def setup(self, dry_run: bool = False) -> dict:
        tables = schema(self.version)
        if dry_run:
            return {"status": "planned", "tables": len(tables)}
        existing = {name for name in tables if self.catalog.table_exists(self._id(name))}
        if existing and existing != set(tables):
            raise ValueError("Partial CDM Iceberg tables already exist")
        if existing:
            return {"status": "exists", "tables": len(tables)}
        if (self.namespace,) not in self.catalog.list_namespaces():
            self.catalog.create_namespace(self.namespace)
        for name in tables:
            self.catalog.create_table(self._id(name), schema=arrow_schema(self.version, name))
        return {"status": "created", "tables": len(tables)}

    def read(self, table: str, batch_size: int) -> Iterator[list[dict]]:
        scan = self.catalog.load_table(self._id(table)).scan()
        for batch in scan.to_arrow_batch_reader():
            for offset in range(0, batch.num_rows, batch_size):
                yield batch.slice(offset, batch_size).to_pylist()

    def write(self, table: str, rows: list[dict]) -> None:
        target = self.catalog.load_table(self._id(table))
        target.append(pa.Table.from_pylist(rows, schema=arrow_schema(self.version, table)))

    def close(self):
        pass


def backend_for(config: StorageConfig, version: str):
    if config.type == "mongodb":
        return MongoBackend(config, version)
    if config.type == "iceberg":
        return IcebergBackend(config, version)
    return SQLBackend(config, version)
