"""Run a local Iceberg setup and export using a temporary SQL catalog."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from omop_cdm import CDM

with TemporaryDirectory() as temporary:
    root = Path(temporary)
    os.environ["OMOP_EXAMPLE_CATALOG"] = f"sqlite:///{root / 'catalog.db'}"
    storage = {
        "type": "iceberg",
        "catalog": "local",
        "namespace": "omop",
        "url_env": "OMOP_EXAMPLE_CATALOG",
        "warehouse": (root / "warehouse").as_uri(),
        "catalog_properties": {"type": "sql"},
    }
    with CDM(storage=storage) as cdm:
        print(cdm.setup())
        print(cdm.import_data("person", Path(__file__).with_name("person.csv"), "csv"))
        print(cdm.export("person", "parquet", root / "person.parquet"))
