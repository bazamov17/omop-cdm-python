# Data movement

Use `import_data` to append validated records in batches. Imports can partially
complete if a later batch fails. Check the target before retrying.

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
It does not yet check cross-table references, vocabulary semantics or clinical
data quality. Use OHDSI tools such as Data Quality Dashboard for broader checks.
