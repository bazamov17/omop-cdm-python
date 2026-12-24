import subprocess
import sys

import pytest
from pydantic import ValidationError

from omop_cdm import CDM, VERSIONS, get_model, schema
from omop_cdm.config import SQL_DIALECTS
from omop_cdm.ddl import render_ddl


@pytest.mark.parametrize("version", VERSIONS)
def test_all_generated_models_match_spec(version):
    for name, fields in schema(version).items():
        model = get_model(name, version)
        assert list(model.model_fields) == [f.name for f in fields]
        assert {k for k, v in model.model_fields.items() if v.is_required()} == {
            f.name for f in fields if f.required
        }


def test_validation():
    Person = get_model("person", "5.4")
    with pytest.raises(ValidationError):
        Person(person_id=1)
    with pytest.raises(ValidationError):
        Person(person_id=1, gender_concept_id=0, year_of_birth=1980,
               race_concept_id=0, ethnicity_concept_id=0, unexpected=True)
    assert CDM().setup(dry_run=True)["tables"] == 39


@pytest.mark.parametrize("version", VERSIONS)
def test_person_required_fields_and_keys(version):
    fields = {field.name: field for field in schema(version)["person"]}
    assert fields["person_id"].required
    assert fields["person_id"].primary_key
    assert fields["gender_concept_id"].foreign_table == "concept"
    assert get_model("person", version).model_fields["person_id"].is_required()


@pytest.mark.parametrize("version", VERSIONS)
@pytest.mark.parametrize("dialect", SQL_DIALECTS)
def test_upstream_ddl_available(version, dialect):
    for part in ("ddl", "primary_keys", "constraints", "indices"):
        sql = render_ddl(version, dialect, "omop", part)
        assert "@cdmDatabaseSchema" not in sql
        assert sql.strip()


def test_namespace_rejects_sql_injection():
    with pytest.raises(ValueError):
        render_ddl("5.4", "postgresql", "omop; DROP TABLE x")


def test_model_cache_and_version_isolation():
    person = get_model("person", "5.5")
    assert person is get_model("PERSON", "5.5")
    assert person is CDM(version="5.5").model("person")
    assert person is not get_model("person", "5.4")
    assert "value_as_date" in get_model("observation", "5.5").model_fields
    assert "value_as_date" not in get_model("observation", "5.4").model_fields
    assert person.model_json_schema()["title"] == "Person"


def test_unknown_model():
    with pytest.raises(ValueError, match="Unknown CDM table"):
        get_model("unknown", "5.4")
    with pytest.raises(ValueError, match="Unsupported CDM version"):
        get_model("person", "99.0")


def test_cli_json():
    import json
    result = subprocess.run([sys.executable, "-c", "from omop_cdm.cli import main; main()",
                             "schema", "--table", "person", "--output", "json"],
                            capture_output=True, text=True, check=True)
    assert json.loads(result.stdout)["table"] == "person"
