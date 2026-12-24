# Contributing

Use uv to install development dependencies and run checks.

```bash
uv sync
uv run pytest
uv run ruff check src tests scripts examples
uv run mkdocs build --strict
```

Models are created on demand from the pinned CSV files. To add a version, include
its field and table CSVs in `src/omop_cdm/specs` and its SQL scripts under
`src/omop_cdm/ddl/<version>`. Versions are discovered automatically.
Import a new version from a reviewed upstream commit with
`uv run python scripts/update_specs.py --version 5.6 --commit FULL_COMMIT_SHA`.
Record the upstream revision in `NOTICE` and run the test suite.
Use synthetic data in tests and examples. Never commit credentials or patient data.
