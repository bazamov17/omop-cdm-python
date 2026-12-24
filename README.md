# OMOP CDM for Python

OMOP CDM Python is a Python library for working with the Observational Medical Outcomes Partnership (OMOP) Common Data Model. It provides tools for handling standardized healthcare data, simplifying database interactions, data mapping, and observational research workflows in Python.

## Quick start

Install [uv](https://docs.astral.sh/uv/) and add the package to your project
once it is published. For now, install this checkout locally.

```bash
uv sync
uv run omop schema --version 5.4 --table person
```

```python
from omop_cdm import get_model

Person = get_model("person", version="5.5")

person = Person(
    person_id=1,
    gender_concept_id=8507,
    year_of_birth=1980,
    race_concept_id=0,
    ethnicity_concept_id=0,
)
print(person.model_dump())
```

### Create a local CDM

Run these commands from the checkout.

```bash
export OMOP_DATABASE_URL=sqlite:///omop.db
uv run omop setup --config examples/sqlite.yaml
uv run omop import --config examples/sqlite.yaml --table person --format csv --path examples/person.csv
uv run omop export --config examples/sqlite.yaml --table person --format parquet --path person.parquet
```

```python
from omop_cdm import CDM

with CDM.from_config("examples/sqlite.yaml") as cdm:
    cdm.setup()
    cdm.export("person", format="parquet", destination="person.parquet")
```

### Choose a backend

Change `storage.type` and configure the connection environment variable.
Install the driver for your backend. For example, use `uv sync --extra postgres`
in this checkout or `uv add "omop-cdm-python[postgres]"` after publication.

| Storage | Integration |
| --- | --- |
| SQLite, PostgreSQL, DuckDB | SQLAlchemy, optional drivers for PostgreSQL and DuckDB |
| BigQuery, SQL Server, Oracle, Snowflake, Redshift | SQLAlchemy dialect and driver extras |
| Synapse, PDW, Netezza, Spark, Hive, Impala, IRIS | OHDSI DDL and a compatible SQLAlchemy dialect/driver required |
| MongoDB | PyMongo collection validators and unique indexes |
| Apache Iceberg | PyIceberg catalog and Arrow schemas |

SQL scripts are bundled from OHDSI for CDM 5.3, 5.4 and 5.5. Driver availability and
server capabilities vary. See [backend notes](docs/backends.md) for testing
status and setup limitations. MySQL is outside the supported scope.

### Files and automation

CSV, JSON Lines and Parquet imports and exports operate in batches.

```bash
uv run omop setup --config examples/sqlite.yaml --dry-run --output json
uv run omop config-schema
uv run omop ddl --version 5.4 --dialect postgresql --namespace omop
```

For documentation, see [getting started](docs/index.md), [backends](docs/backends.md)
and [data movement](docs/data.md). Run `uv run mkdocs serve` for the local site.
Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Provenance

Schema definitions and SQL scripts originate from
[OHDSI/CommonDataModel](https://github.com/OHDSI/CommonDataModel), pinned to
`v5.4.3` for 5.3/5.4 DDL and 5.4 definitions, `v5.3.2` for 5.3 definitions,
and commit `b90ae94430e9a266891890a549ac188137fd7f00` for 5.5.
OHDSI distributes these under Apache License 2.0. This project is independent
of OHDSI. No clinical vocabulary data is bundled.

## License

Apache-2.0.
