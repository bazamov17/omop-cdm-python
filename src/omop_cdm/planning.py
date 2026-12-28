"""Offline setup plans for humans and automation."""
from .config import Config
from .ddl import render_ddl
from .errors import OMOPError
from .schema import schema


def setup_plan(config: Config, *, with_constraints: bool = False,
               with_indices: bool = False) -> dict:
    """Describe setup without opening a connection or modifying storage."""
    storage = config.storage
    backend = storage.type
    namespace = storage.namespace
    if backend in ("sqlite", "sqlite_extended", "duckdb"):
        namespace = namespace or "main"
    if not namespace:
        raise OMOPError("namespace_required", "Set storage.namespace for this backend.")
    if (with_constraints or with_indices) and backend not in ("postgresql", "sql_server", "oracle"):
        raise OMOPError("unsupported_setup_options",
                        "Constraints and indices are available only for PostgreSQL, SQL Server and Oracle.")

    tables = list(schema(config.version))
    steps = [{"action": "inspect_existing", "resource": "collections" if backend == "mongodb" else "tables"}]
    if backend == "mongodb":
        steps.extend([
            {"action": "create_collections", "count": len(tables), "condition": "if_no_cdm_objects"},
            {"action": "apply_validators", "count": len(tables), "condition": "on_creation"},
            {"action": "create_unique_indexes", "condition": "on_creation"},
        ])
    elif backend == "iceberg":
        steps.extend([
            {"action": "create_namespace", "condition": "if_absent"},
            {"action": "create_tables", "count": len(tables), "condition": "if_no_cdm_objects"},
        ])
    else:
        parts = ["ddl"]
        if with_constraints:
            parts.extend(("primary_keys", "constraints"))
        if with_indices:
            parts.append("indices")
        for part in parts:
            render_ddl(config.version, backend, namespace, part)
        if backend in ("postgresql", "duckdb"):
            steps.append({"action": "create_namespace", "condition": "if_absent"})
        steps.append({"action": "create_tables", "count": len(tables), "condition": "if_no_cdm_objects"})
        for part in parts[1:]:
            steps.append({"action": "apply_" + part, "condition": "on_creation"})

    return {
        "status": "planned",
        "plan_version": 1,
        "operation": "setup",
        "cdm_version": config.version,
        "backend": backend,
        "namespace": namespace,
        "tables": len(tables),
        "table_names": tables,
        "steps": steps,
        "options": {"with_constraints": with_constraints, "with_indices": with_indices},
        "existing_policy": {
            "all_present": "fail_if_additional_ddl_requested" if with_constraints or with_indices else "skip",
            "partial": "fail",
        },
        "checks": {"configuration": "validated", "connection": "not_checked",
                   "existing_objects": "not_checked"},
        "warnings": ["This offline plan does not verify connectivity, permissions or existing objects."],
    }
