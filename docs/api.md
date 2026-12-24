# Python API

## CDM

```python
from omop_cdm import CDM

with CDM(version="5.4", storage={"type": "sqlite"}) as cdm:
    print(cdm.setup(dry_run=True))
```

The storage configuration reads `OMOP_DATABASE_URL` by default.

## Models

```python
from omop_cdm import get_model

Person = get_model("person", version="5.5")

person = Person(person_id=1, gender_concept_id=0, year_of_birth=1980,
                race_concept_id=0, ethnicity_concept_id=0)
print(person.model_json_schema())
```

Use `get_model("condition_occurrence", version="5.3")` for another table
and version. `CDM(version="5.5").model("person")` uses the configured version.
Models are cached per table and version.

## Schema inspection

```python
from omop_cdm import schema

fields = schema("5.4")["person"]
print([(field.name, field.datatype) for field in fields])
```
