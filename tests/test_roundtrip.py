import json
from datetime import date, datetime

import pytest

from omop_cdm import CDM, VERSIONS


@pytest.mark.parametrize("version", VERSIONS)
@pytest.mark.parametrize("format", ["csv", "jsonl", "parquet"])
def test_sqlite_roundtrip(tmp_path, monkeypatch, version, format):
    monkeypatch.setenv("OMOP_DATABASE_URL", f"sqlite:///{tmp_path / 'source.db'}")
    monkeypatch.setenv("DEST_DATABASE_URL", f"sqlite:///{tmp_path / 'dest.db'}")
    source = CDM(version, {"type": "sqlite"})
    dest = CDM(version, {"type": "sqlite", "url_env": "DEST_DATABASE_URL"})
    with source, dest:
        assert source.setup()["status"] == "created"
        assert source.setup()["status"] == "exists"
        dest.setup()
        path = tmp_path / f"person.{format}"
        input_path = tmp_path / "input.jsonl"
        input_path.write_text(json.dumps({"person_id": 1, "gender_concept_id": 8507,
            "year_of_birth": 1980, "race_concept_id": 0, "ethnicity_concept_id": 0,
            "birth_datetime": "1980-01-02T12:00:00"}) + "\n")
        source.import_data("person", input_path, "jsonl", batch_size=1)
        assert source.export("person", format, path)["records"] == 1
        assert dest.import_data("person", path, format)["records"] == 1
        row = next(dest.backend.read("person", 10))[0]
        assert row["birth_datetime"] == datetime(1980, 1, 2, 12)
        assert dest.validate("person")["records"] == 1


def test_dates_and_transfer(tmp_path, monkeypatch):
    monkeypatch.setenv("OMOP_DATABASE_URL", f"sqlite:///{tmp_path / 'source.db'}")
    monkeypatch.setenv("DEST_DATABASE_URL", f"sqlite:///{tmp_path / 'dest.db'}")
    with CDM() as source, CDM(storage={"type": "sqlite", "url_env": "DEST_DATABASE_URL"}) as dest:
        source.setup()
        dest.setup()
        source.backend.write("observation_period", [{
            "observation_period_id": 1, "person_id": 1, "observation_period_start_date": date(2020, 1, 1),
            "observation_period_end_date": date(2020, 2, 1), "period_type_concept_id": 0,
        }])
        assert source.transfer("observation_period", dest)["records"] == 1
        assert next(dest.backend.read("observation_period", 1))[0]["observation_period_start_date"] == date(2020, 1, 1)


def test_iceberg_roundtrip(tmp_path, monkeypatch):
    pytest.importorskip("pyiceberg")
    monkeypatch.setenv("OMOP_DATABASE_URL", f"sqlite:///{tmp_path / 'catalog.db'}")
    config = {"type": "iceberg", "catalog": "local", "namespace": "omop",
              "warehouse": (tmp_path / "warehouse").as_uri(), "catalog_properties": {"type": "sql"}}
    with CDM(storage=config) as cdm:
        assert cdm.setup()["status"] == "created"
        assert cdm.setup()["status"] == "exists"
        source = tmp_path / "person.jsonl"
        source.write_text('{"person_id":1,"gender_concept_id":8507,"year_of_birth":1980,"race_concept_id":0,"ethnicity_concept_id":0}\n')
        cdm.import_data("person", source, "jsonl")
        assert cdm.validate("person")["records"] == 1
        assert cdm.export("person", "parquet", tmp_path / "out.parquet")["records"] == 1


def test_duckdb_roundtrip(tmp_path, monkeypatch):
    pytest.importorskip("duckdb_engine")
    monkeypatch.setenv("OMOP_DATABASE_URL", f"duckdb:///{tmp_path / 'omop.db'}")
    with CDM(storage={"type": "duckdb"}) as cdm:
        assert cdm.setup()["status"] == "created"
        assert cdm.setup()["status"] == "exists"
        source = tmp_path / "person.jsonl"
        source.write_text('{"person_id":1,"gender_concept_id":8507,"year_of_birth":1980,"race_concept_id":0,"ethnicity_concept_id":0}\n')
        cdm.import_data("person", source, "jsonl")
        assert cdm.validate("person")["records"] == 1


def test_rejects_mismatched_sql_url(monkeypatch):
    monkeypatch.setenv("OMOP_DATABASE_URL", "sqlite:///:memory:")
    with CDM(storage={"type": "postgresql"}) as cdm:
        with pytest.raises(ValueError, match="URL uses sqlite"):
            cdm.setup()
