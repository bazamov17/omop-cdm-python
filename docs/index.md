# Getting started

Install the checkout with `uv sync`. Use `get_model` to create a Pydantic
model for any bundled CDM version.

```python
from omop_cdm import CDM

with CDM.from_config("examples/sqlite.yaml") as cdm:
    print(cdm.setup(dry_run=True))
```

Set the environment variable named by `storage.url_env` before connecting.
See the [README](https://github.com/OHDSI/CommonDataModel) for the upstream model.
The local checkout includes example configuration and synthetic records.

## Configuration

```yaml
version: "5.4"
storage:
  type: postgresql
  url_env: OMOP_DATABASE_URL
  namespace: omop
```

PostgreSQL and DuckDB create the target schema if needed. For other SQL engines,
create the target schema first. For SQLAlchemy use a URL such as
`postgresql+psycopg://...` in the environment variable. Obtain the complete
configuration schema with `uv run omop config-schema`.
