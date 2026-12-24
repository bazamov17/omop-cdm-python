"""Command line interface. JSON output is suitable for automation."""
import argparse
import json
import sys

from pydantic import ValidationError

from .cdm import CDM
from .config import BACKENDS, Config
from .ddl import render_ddl
from .formats import FORMATS
from .schema import VERSIONS, schema


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="omop")
    root.add_argument("--output", choices=("text", "json"), default="text")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("backends")
    s = commands.add_parser("schema")
    s.add_argument("--version", choices=VERSIONS, default="5.4")
    s.add_argument("--table")
    d = commands.add_parser("ddl")
    d.add_argument("--version", choices=VERSIONS, default="5.4")
    d.add_argument("--dialect", required=True, choices=BACKENDS[:-2])
    d.add_argument("--namespace", required=True)
    d.add_argument("--part", choices=("ddl", "primary_keys", "constraints", "indices"), default="ddl")
    commands.add_parser("config-schema")
    for name in ("setup", "validate", "import", "export"):
        p = commands.add_parser(name)
        p.add_argument("--config", required=True)
        if name == "setup":
            p.add_argument("--dry-run", action="store_true")
            p.add_argument("--with-constraints", action="store_true")
            p.add_argument("--with-indices", action="store_true")
        else:
            p.add_argument("--table", required=True)
            p.add_argument("--batch-size", type=int, default=10000)
        if name in ("import", "export"):
            p.add_argument("--format", choices=FORMATS, required=True)
            p.add_argument("--path", required=True)
    return root


def run(args):
    if args.command == "backends":
        return {"backends": [
            {"name": name, "local_roundtrip_tested": name in ("sqlite", "duckdb", "iceberg")}
            for name in BACKENDS
        ]}
    if args.command == "config-schema":
        return Config.model_json_schema()
    if args.command == "schema":
        tables = schema(args.version)
        if args.table:
            from .schema import table_fields
            return {"table": args.table, "fields": [vars(f) for f in table_fields(args.version, args.table)]}
        return {"version": args.version, "tables": list(tables)}
    if args.command == "ddl":
        return {"sql": render_ddl(args.version, args.dialect, args.namespace, args.part)}
    with CDM.from_config(args.config) as cdm:
        if args.command == "setup":
            return cdm.setup(args.dry_run, with_constraints=args.with_constraints,
                             with_indices=args.with_indices)
        if args.command == "validate":
            return cdm.validate(args.table, batch_size=args.batch_size)
        if args.command == "import":
            return cdm.import_data(args.table, args.path, args.format, args.batch_size)
        return cdm.export(args.table, args.format, args.path, args.batch_size)


def main():
    # Accept --output after the subcommand as well as before it.
    argv = sys.argv[1:]
    if "--output" in argv:
        i = argv.index("--output")
        if i + 1 < len(argv):
            argv = argv[i:i+2] + argv[:i] + argv[i+2:]
    args = parser().parse_args(argv)
    try:
        result = run(args)
    except ValidationError as exc:
        # Avoid printing input values, which may contain patient information.
        result = {"status": "error", "errors": [
            {"field": list(e["loc"]), "type": e["type"]} for e in exc.errors()
        ]}
        print(json.dumps(result), file=sys.stderr)
        raise SystemExit(1) from None
    except Exception as exc:
        # Driver exceptions can contain connection strings and row values.
        message = str(exc) if type(exc) is ValueError else f"Operation failed ({type(exc).__name__})"
        print(json.dumps({"status": "error", "message": message}), file=sys.stderr)
        raise SystemExit(1) from None
    if args.command == "ddl" and args.output == "text":
        print(result["sql"])
    else:
        print(json.dumps(result, indent=None if args.output == "json" else 2))


if __name__ == "__main__":
    main()
