# Backends

## SQL

SQL adapters execute the pinned OHDSI table DDL. Provide a SQLAlchemy URL in
the configured environment variable and an existing namespace. SQLite and
DuckDB default to `main`. The setup operation creates tables only. Additional
OHDSI key, constraint and index scripts are available with `omop ddl --part`.
Review and apply these separately according to your database's capabilities
and loading strategy.

For a fresh PostgreSQL, SQL Server or Oracle schema, use
`omop setup --config omop.yaml --with-constraints --with-indices` to apply
the corresponding OHDSI scripts during setup. Foreign keys can complicate
bulk loading and require vocabulary records to exist. These options require
a fresh set of tables.

Setup skips creation when all expected table names exist and refuses a partial
set. Existing table definitions are not automatically reconciled. DDL can
commit implicitly on some engines. Review the schema after setup and recover
partial failures with your database administration tools.

PostgreSQL, DuckDB, BigQuery, SQL Server, Oracle, Snowflake and Redshift have
optional driver extras. Some also require system drivers or cloud credentials.
For Synapse, PDW, Netezza, Spark, Hive, Impala and IRIS, install a compatible
SQLAlchemy dialect separately and supply its URL. Driver-specific streaming,
DDL execution and bulk insert support must be verified against the target.

## MongoDB

Set `type: mongodb`, `namespace` to the database name, and the URL environment
variable to a MongoDB connection string. Setup creates a collection validator
and unique indexes for primary-key fields. Foreign keys are not enforced.
Dates are stored as BSON dates at midnight.

## Iceberg

Install the `iceberg` extra. Configure a PyIceberg catalog using
`storage.catalog`, `catalog_properties`, and optionally `warehouse`.
`url_env` supplies the catalog URI when set. For a local SQL catalog, use a
SQLite catalog URI and set `warehouse` to a writable file URI.
Setup creates the namespace and tables with Arrow-derived schemas.
Iceberg does not enforce relational keys. Validate references separately.

## Verification

CI exercises SQLite, DuckDB and local Iceberg, plus PostgreSQL and MongoDB
services. Other engines require their own services and credentials for
integration testing. Bundled OHDSI DDL does not guarantee that every driver can
execute every operation.

Run service integration checks locally with `OMOP_TEST_POSTGRES_URL` and
`OMOP_TEST_MONGO_URL` set to disposable test services. Install the `postgres`
and `mongodb` extras, then run `uv run pytest -m integration`. Tests create
and remove uniquely named schemas or databases. Without service URLs, the
corresponding service checks are skipped.
