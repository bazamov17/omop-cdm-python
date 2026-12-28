"""Safe, machine-readable errors for CLI automation."""
import json

import yaml
from pydantic import ValidationError


class OMOPError(ValueError):
    """An error with a stable code and a message safe to expose to callers."""

    def __init__(self, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.code = code
        self.details = details


def error_response(exc: Exception) -> dict:
    """Build an error without exposing input values or driver exception text."""
    if isinstance(exc, OMOPError):
        result = {"status": "error", "code": exc.code, "message": str(exc)}
        if exc.details is not None:
            result["details"] = exc.details
        return result
    if isinstance(exc, ValidationError):
        errors = []
        for error in exc.errors(include_input=False, include_context=False, include_url=False):
            loc = list(error["loc"])
            if error["type"] == "extra_forbidden" and loc:
                loc[-1] = "[extra]"
            errors.append({"field": loc, "type": error["type"]})
        return {"status": "error", "code": "validation_error",
                "message": "Input failed validation.", "errors": errors}
    if isinstance(exc, (json.JSONDecodeError, yaml.YAMLError)):
        return {"status": "error", "code": "invalid_document",
                "message": "The input document could not be parsed."}
    if isinstance(exc, FileNotFoundError):
        return {"status": "error", "code": "file_not_found",
                "message": "A required file was not found."}
    if isinstance(exc, ValueError):
        return {"status": "error", "code": "invalid_argument",
                "message": "An argument or configuration value is invalid."}
    return {"status": "error", "code": "operation_failed",
            "message": "The operation failed. Check the configuration and backend availability."}
