# Package publishing readiness

The repository builds a wheel in CI. Publishing to a package index should be treated as a separate release action so downloads and downstream dependencies represent real installs.

## Before first PyPI publication

1. Confirm the intended distribution name is available and appropriate. The current distribution name is `kv-reliable-ai-lab`; the import package is `reliable_ai_lab`.
2. Create the PyPI project/maintainer configuration and prefer Trusted Publishing from GitHub Actions.
3. Verify project URLs, license metadata, README rendering and wheel contents.
4. Test installation in a clean environment.
5. Publish a test release before a stable public release.

Do not rename an already-published distribution casually: package names become part of users' dependency files and supply-chain expectations.

## Versioning

- Keep `version` in `pyproject.toml` and `reliable_ai_lab/__init__.py` identical. `scripts/check_package_metadata.py` fails the build when they differ or when the version is not `MAJOR.MINOR.PATCH`.
- Every upload is permanent on PyPI. A version number cannot be re-uploaded, even after its files are deleted, so never reuse a version for a fix.
- Bump the patch number for fixes, the minor number for backward-compatible features, and the major number for breaking changes to the CLI or the Python API.
- Publishing runs only from `main` (see `.github/workflows/publish-pypi.yml`). Merge the version bump first, then run the workflow manually.

## Rollback

- A bad release cannot be removed or replaced. Yank it on PyPI instead: a yanked release stays installable by exact pin but is skipped by version ranges and new resolutions.
- Publish a corrected patch release (for example `0.2.2` after a bad `0.2.1`) and point users to it in the release notes.
- If the bad release contains a secret or other sensitive data, yank it, rotate the secret, and contact PyPI support about removing the files.

## Trusted Publisher setup (maintainer action)

Creating the PyPI project and its Trusted Publisher must be done by a maintainer with PyPI access. The repository is ready for it; these are the values to enter on PyPI:

| Field | Value |
| --- | --- |
| PyPI project name | `kv-reliable-ai-lab` |
| Owner | `karthikvraj` |
| Repository name | `reliable-ai-lab` |
| Workflow name | `publish-pypi.yml` |
| Environment name | `pypi` |

The GitHub environment named `pypi` should exist in the repository settings, ideally with required reviewers, because the publish job runs only after a manual dispatch from `main`.
