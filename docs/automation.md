# Automation

Use `--output json` to obtain compact JSON on standard output. Errors are JSON
on standard error and exit with a nonzero status. Successful commands exit
with zero. Help output remains plain text.

## Setup plans

```bash
uv run omop setup --config examples/sqlite.yaml --dry-run --output json
```

The Python equivalent is `CDM.from_config(path).setup(dry_run=True)`.
Plans include `plan_version`, `operation`, `cdm_version`, `backend`, `namespace`,
the table count and names, ordered steps, options, existing-object policy, checks and warnings.
SQL plans can include `--with-constraints` and `--with-indices` for PostgreSQL,
SQL Server and Oracle.

Plans are offline. They validate configuration and available SQL scripts
without connecting, checking existing objects, or changing storage. Steps
describe intended actions and their conditions. Actual setup may find existing
or partial objects, missing drivers, insufficient permissions or other errors.
Review [backend limitations](backends.md) before executing a plan.

## Errors

For example, an unknown table returns

```json
{"status":"error","code":"unknown_table","message":"Unknown CDM table for the selected version."}
```

Validation errors also include an `errors` array with field paths and type
codes. Input values and driver exception messages are omitted. Common codes
include `usage_error`, `validation_error`, `unknown_table`, `namespace_required`,
`unsupported_setup_options`, `missing_connection`, `file_not_found`,
`invalid_document`, `invalid_argument` and `operation_failed`.
Use codes for branching and messages for display. Other failures may use
`operation_failed` when a safe specific diagnosis is unavailable.
