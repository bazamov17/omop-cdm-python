"""Integration checks using isolated databases or schemas."""
import json
import os
from uuid import uuid4

import pytest

from omop_cdm import CDM

pytestmark = pytest.mark.integration


@pytest.fixture(params=["sqlite", "postgresql"])
def sql_cdm(request, tmp_path, monkeypatch):
    backend = request.param
    namespace = "main"
    cleanup_engine = None
    if backend == "sqlite":
        url = f"sqlite:///{tmp_path / 'integration.db'}"
    else:
        url = os.environ.get("OMOP_TEST_POSTGRES_URL")
        if not url:
            pytest.skip("Set OMOP_TEST_POSTGRES_URL for PostgreSQL integration.")
        from sqlalchemy import create_engine
        namespace = "omop_it_" + uuid4().hex
        cleanup_engine = create_engine(url)
    monkeypatch.setenv("OMOP_DATABASE_URL", url)
    try:
        with CDM(storage={"type": backend, "namespace": namespace}) as cdm:
            cdm.setup()
            yield cdm
    finally:
        if cleanup_engine is not None:
            from sqlalchemy.schema import DropSchema
            try:
                with cleanup_engine.begin() as conn:
                    conn.execute(DropSchema(namespace, cascade=True, if_exists=True))
            finally:
                cleanup_engine.dispose()


def test_reference_validation(sql_cdm):
    person = {"person_id": 1, "gender_concept_id": 0, "year_of_birth": 1980,
              "race_concept_id": 0, "ethnicity_concept_id": 0}
    sql_cdm.backend.write("person", [person])
    period = {"observation_period_id": 1, "person_id": 1,
              "observation_period_start_date": "2020-01-01",
              "observation_period_end_date": "2020-02-01", "period_type_concept_id": 0}
    from omop_cdm.validation import validate_record
    valid = validate_record(sql_cdm.config.version, "observation_period", period)
    invalid = {**valid, "observation_period_id": 2, "person_id": 999}
    sql_cdm.backend.write("observation_period", [valid, invalid])
    report = sql_cdm.validate("observation_period", references=True, batch_size=1)
    assert report["status"] == "invalid"
    assert report["references"]["missing_references"] == 1
    assert report["references"]["fields"][0]["field"] == "person_id"


def test_resume_after_committed_batch(sql_cdm, tmp_path, monkeypatch):
    from omop_cdm import resume
    source = tmp_path / "person.jsonl"
    rows = [{"person_id": n, "gender_concept_id": 0, "year_of_birth": 1980,
             "race_concept_id": 0, "ethnicity_concept_id": 0} for n in (1, 2)]
    source.write_text("".join(json.dumps(row) + "\n" for row in rows))
    validate = resume.validate_record

    def interrupt(version, table, row):
        if row["person_id"] == 2:
            raise RuntimeError("Simulated interruption")
        return validate(version, table, row)

    with monkeypatch.context() as patch:
        patch.setattr(resume, "validate_record", interrupt)
        with pytest.raises(RuntimeError):
            sql_cdm.import_data("person", source, "jsonl", 1, resume_id="job")
    assert sql_cdm.validate("person")["records"] == 1
    result = sql_cdm.import_data("person", source, "jsonl", 1, resume_id="job")
    assert result["resumed_batches"] == 1
    assert sql_cdm.validate("person")["records"] == 2
    assert sql_cdm.import_data("person", source, "jsonl", 1, resume_id="job")["already_complete"]


def test_mongo_reference_lookup(monkeypatch):
    url = os.environ.get("OMOP_TEST_MONGO_URL")
    if not url:
        pytest.skip("Set OMOP_TEST_MONGO_URL for MongoDB integration.")
    from pymongo import MongoClient
    namespace = "omop_it_" + uuid4().hex
    monkeypatch.setenv("OMOP_DATABASE_URL", url)
    client = MongoClient(url)
    try:
        with CDM(storage={"type": "mongodb", "namespace": namespace}) as cdm:
            cdm.setup()
            cdm.backend.write("person", [{"person_id": 1, "gender_concept_id": 0,
                              "year_of_birth": 1980, "race_concept_id": 0,
                              "ethnicity_concept_id": 0}])
            assert cdm.backend.existing_values("person", "person_id", {1, 999}) == {1}
    finally:
        try:
            client.drop_database(namespace)
        finally:
            client.close()
