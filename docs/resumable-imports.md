# Resumable imports

SQLite and PostgreSQL imports can record progress in the target database.
Create the CDM tables first, then choose a stable job ID.

```bash
omop import --config omop.yaml --table person --format jsonl --path person.jsonl --batch-size 1000 --resume-id people_2026 --output json
```

The Python equivalent is
`cdm.import_data("person", "person.jsonl", "jsonl", 1000, resume_id="people_2026")`.

If an import stops, rerun the same command with the same ID, source file and
settings. Each batch and its checkpoint are committed together in the target
database. The source file is hashed before each run. A changed file, CDM
version, table, format or batch size is rejected. Keep the source file
unchanged while the import is running.

The `__omop_import_checkpoints` table is created in the configured namespace.
A completed job returns its saved count on repeat. A new ID starts a new
append operation and can insert duplicates. Concurrent attempts using the same
ID may fail with a checkpoint conflict; retry after the other attempt ends.
Checkpoint tables require permission to create and update tables.

Other backends use ordinary batch imports. They can partially complete on
failure and do not support `--resume-id`.
