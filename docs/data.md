# Data movement

Use `import_data` to append validated records in batches. For SQLite and PostgreSQL, see
[resumable imports](resumable-imports.md). Imports can partially complete if a
later batch fails. Check the target before retrying.

```python
from omop_cdm import CDM

with CDM.from_config("examples/sqlite.yaml") as cdm:
    cdm.setup()
    cdm.import_data("person", "examples/person.csv", format="csv")
    cdm.validate("person")
    cdm.export("person", format="jsonl", destination="person.jsonl")
```

CSV empty cells are treated as null. JSON Lines uses one object per line.
Parquet uses the versioned Arrow schema. Exports overwrite the destination.
Use `source.transfer("person", destination)` to copy between configured CDMs
with matching versions. Create the destination first.

Validation checks field types, required values, lengths and unexpected fields.
To also check declared foreign keys against existing storage, use

```python
report = cdm.validate("observation_period", references=True)
```

The CLI equivalent is `omop validate --config omop.yaml --table observation_period --references --output json`.
The report counts missing references by field without returning record values.
Null references and concept ID 0 are skipped. Targets must already exist in
storage. Checks use the pinned CDM declarations and do not verify vocabulary
meaning or clinical quality. Iceberg may scan target tables, which can be slow.
Use OHDSI tools such as Data Quality Dashboard for broader checks.
