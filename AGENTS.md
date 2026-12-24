# Repository instructions

Use uv for dependencies and commands. Run `uv sync`, `uv run pytest` and
`uv run ruff check src tests scripts examples` before proposing changes.
Keep public APIs small. Models are created by `get_model` from pinned specs.
Add new versions as independent official CSV and DDL files.
Keep backend capabilities and limitations documented. Use synthetic test data
and keep credentials in environment variables.
