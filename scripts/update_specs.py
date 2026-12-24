"""Import a CDM version from a pinned OHDSI/CommonDataModel commit."""
import argparse
import csv
import io
import re
import tarfile
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1] / "src" / "omop_cdm"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--commit", required=True, help="Full upstream Git commit SHA")
    args = parser.parse_args()
    if not re.fullmatch(r"\d+\.\d+", args.version):
        parser.error("version must have the form major.minor")
    if not re.fullmatch(r"[0-9a-f]{40}", args.commit):
        parser.error("commit must be a full lowercase Git SHA")
    url = f"https://github.com/OHDSI/CommonDataModel/archive/{args.commit}.tar.gz"
    request = Request(url, headers={"User-Agent": "omop-cdm-spec-updater"})
    with urlopen(request, timeout=60) as response:
        archive = response.read()
    outputs = {}
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for member in tar.getmembers():
            parts = Path(member.name).parts
            if not member.isfile() or ".." in parts:
                continue
            relative = "/".join(parts[1:])
            for level in ("Field", "Table"):
                if relative == f"inst/csv/OMOP_CDMv{args.version}_{level}_Level.csv":
                    data = tar.extractfile(member).read()
                    header = next(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
                    if "cdmTableName" not in header:
                        raise ValueError("Unexpected OHDSI CSV header")
                    outputs[ROOT / "specs" / f"{args.version}_{level.lower()}s.csv"] = data
            if len(parts) == 5 and parts[1:4] == ("inst", "ddl", args.version):
                # DDL files have an additional dialect directory.
                continue
            if (len(parts) == 6 and parts[1:4] == ("inst", "ddl", args.version)
                    and re.fullmatch(r"[a-z_]+", parts[4])
                    and re.fullmatch(r"[A-Za-z0-9_.-]+\.sql", parts[5])):
                outputs[ROOT / "ddl" / args.version / parts[4] / parts[5]] = tar.extractfile(member).read()
    if len([p for p in outputs if p.suffix == ".csv"]) != 2 or not any(
        p.suffix == ".sql" for p in outputs
    ):
        raise SystemExit("Archive is missing the requested CSV or DDL files")
    if any(p.exists() for p in outputs):
        raise SystemExit("Version already exists; review upstream changes before replacing files")
    for path, data in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    print(f"Imported CDM {args.version} from {args.commit}. Update NOTICE and run tests.")


if __name__ == "__main__":
    main()
