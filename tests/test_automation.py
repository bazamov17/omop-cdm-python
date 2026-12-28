import json
import sys

import pytest

from omop_cdm import CDM, VERSIONS, schema
from omop_cdm.cli import main
from omop_cdm.errors import OMOPError, error_response


@pytest.mark.parametrize("version", VERSIONS)
def test_setup_plan_is_offline(version, monkeypatch):
    monkeypatch.delenv("OMOP_DATABASE_URL", raising=False)

    def fail_backend(*args, **kwargs):
        pytest.fail("Dry run must not open a backend")

    monkeypatch.setattr("omop_cdm.cdm.backend_for", fail_backend)
    with CDM(version, {"type": "sqlite"}) as cdm:
        plan = cdm.setup(dry_run=True)
    assert plan["plan_version"] == 1
    assert plan["status"] == "planned"
    assert plan["tables"] == len(schema(version))
    assert plan["table_names"] == list(schema(version))
    assert plan["namespace"] == "main"
    assert plan["checks"]["connection"] == "not_checked"
    assert [step["action"] for step in plan["steps"]] == ["inspect_existing", "create_tables"]
    assert cdm._backend is None


def test_sql_plan_includes_requested_ddl():
    plan = CDM(storage={"type": "postgresql", "namespace": "omop"}).setup(
        dry_run=True, with_constraints=True, with_indices=True
    )
    assert [step["action"] for step in plan["steps"]] == [
        "inspect_existing", "create_namespace", "create_tables", "apply_primary_keys",
        "apply_constraints", "apply_indices",
    ]


@pytest.mark.parametrize("backend", ["mongodb", "iceberg"])
def test_non_sql_plans(backend):
    plan = CDM(storage={"type": backend, "namespace": "omop"}).setup(dry_run=True)
    assert plan["backend"] == backend
    assert plan["namespace"] == "omop"
    assert plan["steps"][0]["resource"] == ("collections" if backend == "mongodb" else "tables")


@pytest.mark.parametrize("backend", ["sqlite", "mongodb", "iceberg"])
def test_unsupported_setup_options(backend):
    cdm = CDM(storage={"type": backend, "namespace": "omop"})
    with pytest.raises(OMOPError) as exc:
        cdm.setup(dry_run=True, with_indices=True)
    assert exc.value.code == "unsupported_setup_options"


def test_plan_requires_namespace():
    with pytest.raises(OMOPError) as exc:
        CDM(storage={"type": "postgresql"}).setup(dry_run=True)
    assert exc.value.code == "namespace_required"


def cli_result(monkeypatch, capsys, *args):
    monkeypatch.setattr(sys, "argv", ["omop", *args])
    try:
        main()
        code = 0
    except SystemExit as exc:
        code = exc.code
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_cli_usage_error_is_json_and_redacted(monkeypatch, capsys):
    code, out, err = cli_result(monkeypatch, capsys, "schema", "--version", "secret-value",
                                "--output", "json")
    assert code != 0 and not out
    assert json.loads(err)["code"] == "usage_error"
    assert "secret-value" not in err


def test_cli_unknown_table(monkeypatch, capsys):
    code, out, err = cli_result(monkeypatch, capsys, "schema", "--table", "secret-value",
                                "--output", "json")
    assert code != 0 and not out
    assert json.loads(err)["code"] == "unknown_table"
    assert "secret-value" not in err


def test_cli_plan_and_invalid_config(tmp_path, monkeypatch, capsys):
    config = tmp_path / "config.yaml"
    config.write_text("version: '5.4'\nstorage:\n  type: sqlite\n")
    code, out, err = cli_result(monkeypatch, capsys, "setup", "--config", str(config),
                                "--dry-run", "--output", "json")
    assert code == 0 and not err
    assert json.loads(out)["operation"] == "setup"

    config.write_text("version: 'secret-value'\nstorage:\n  type: sqlite\n")
    code, out, err = cli_result(monkeypatch, capsys, "setup", "--config", str(config),
                                "--dry-run", "--output", "json")
    assert code != 0 and not out
    assert json.loads(err)["code"] == "validation_error"
    assert json.loads(err)["errors"][0]["field"] == ["version"]
    assert "secret-value" not in err


def test_errors_do_not_expose_exception_messages():
    for exc in (ValueError("password=secret"), RuntimeError("password=secret")):
        assert "secret" not in json.dumps(error_response(exc))


def test_missing_config_is_structured(tmp_path, monkeypatch, capsys):
    code, out, err = cli_result(monkeypatch, capsys, "setup", "--config",
                                str(tmp_path / "missing.yaml"), "--dry-run", "--output", "json")
    assert code != 0 and not out
    assert json.loads(err)["code"] == "file_not_found"


def test_cli_missing_connection(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("OMOP_DATABASE_URL", raising=False)
    config = tmp_path / "config.yaml"
    config.write_text("version: '5.4'\nstorage:\n  type: sqlite\n")
    code, out, err = cli_result(monkeypatch, capsys, "validate", "--config", str(config),
                                "--table", "person", "--output", "json")
    assert code != 0 and not out
    assert json.loads(err)["code"] == "missing_connection"


def test_cli_invalid_yaml_is_redacted(tmp_path, monkeypatch, capsys):
    config = tmp_path / "config.yaml"
    config.write_text("storage: [secret-value")
    code, out, err = cli_result(monkeypatch, capsys, "setup", "--config", str(config),
                                "--dry-run", "--output", "json")
    assert code != 0 and not out
    assert json.loads(err)["code"] == "invalid_document"
    assert "secret-value" not in err
