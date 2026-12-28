# Publishing to PyPI

The GitHub Actions workflow publishes a release when a stable GitHub release is
published. It builds the distribution from the release tag and requires the tag
to match the version in `pyproject.toml` (for example, `v0.1.0`).

## One time setup

1. Confirm that the package name `omop-cdm-python` is available to your PyPI account.
   If you need a different name, update `project.name` before releasing.
2. In PyPI, configure a Trusted Publisher for owner `bazamov17`, repository
   `omop-cdm-python`, workflow `publish.yml`, and environment `pypi`.
   Use a pending publisher for a new project.
3. Create the `pypi` environment in the GitHub repository settings. Configure
   environment protection and release permissions as appropriate.

Trusted Publishing uses short lived credentials from GitHub Actions. See the
[PyPI setup guide](https://docs.pypi.org/trusted-publishers/) for details.

## Release

1. Update the version in `pyproject.toml` and refresh `uv.lock` with `uv lock`.
2. Merge the release changes after CI succeeds.
3. Create and publish a GitHub release with the matching tag, such as `v0.1.0`.
4. Review the publishing workflow result and the package page on PyPI.

After publication, users can install with

```bash
python -m pip install omop-cdm-python
uv add omop-cdm-python
```

Optional drivers are available through extras, for example
`omop-cdm-python[postgres]`.
