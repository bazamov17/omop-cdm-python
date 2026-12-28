"""Machine readable discovery for automation clients."""
from .config import BACKENDS
from .formats import FORMATS
from .schema import VERSIONS


def capabilities() -> dict:
    return {
        "capabilities_version": 1,
        "cdm_versions": list(VERSIONS),
        "backends": list(BACKENDS),
        "file_formats": list(FORMATS),
        "operations": {
            "setup": {"dry_run": True, "offline_plan": True},
            "import": {"dry_run": True, "resumable_backends": ["sqlite", "postgresql"]},
            "validate": {"references": True, "reference_targets": "existing_storage"},
            "export": {},
        },
        "errors": {"format": "json", "stable_key": "code", "stream": "stderr"},
    }
