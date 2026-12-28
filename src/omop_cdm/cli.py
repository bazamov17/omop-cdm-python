"""Command line interface. JSON output is suitable for automation."""
import argparse
import json
import sys

from .capabilities import capabilities
from .cdm import CDM
from .config import BACKENDS, Config
from .ddl import render_ddl
from .errors import OMOPError, error_response
from .formats import FORMATS
from .schema import VERSIONS, schema


class CLIParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse messages can include user-supplied values.
        raise OMOPError("usage_error", "Invalid command arguments. Run omop --help for usage.")


def parser() -> argparse.ArgumentParser:
    root = CLIParser(prog="omop")
    root.add_argument("--output", choices=("text", "json"), default="text")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("backends")
    commands.add_parser("capabilities")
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
        if name == "validate":
            p.add_argument("--references", action="store_true")
        if name == "import":
            p.add_argument("--dry-run", action="store_true")
            p.add_argument("--resume-id")
        if name in ("import", "export"):
            p.add_argument("--format", choices=FORMATS, required=True)
            p.add_argument("--path", required=True)
    return root


def run(args):
    if args.command == "capabilities":
        return capabilities()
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
            result = cdm.validate(args.table, batch_size=args.batch_size, references=args.references)
            if result["status"] == "invalid":
                raise OMOPError("missing_references", "One or more references are missing.", result)
            return result
        if args.command == "import":
            if args.dry_run:
                if args.resume_id is not None:
                    raise OMOPError("invalid_argument", "Use --resume-id when executing an import.")
                return cdm.plan_import(args.table, args.path, args.format, args.batch_size)
            return cdm.import_data(args.table, args.path, args.format, args.batch_size,
                                   resume_id=args.resume_id)
        return cdm.export(args.table, args.format, args.path, args.batch_size)


def main():
    # Accept --output after the subcommand as well as before it.
    argv = sys.argv[1:]
    if "--output" in argv:
        i = argv.index("--output")
        if i + 1 < len(argv):
            argv = argv[i:i+2] + argv[:i] + argv[i+2:]
    try:
        args = parser().parse_args(argv)
        result = run(args)
    except Exception as exc:
        print(json.dumps(error_response(exc)), file=sys.stderr)
        raise SystemExit(1) from None
    if args.command == "ddl" and args.output == "text":
        print(result["sql"])
    else:
        print(json.dumps(result, indent=None if args.output == "json" else 2))


if __name__ == "__main__":
    main()
