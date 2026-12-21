# AGENTS.md

Guidance for AI coding agents (and humans) working in this repository.

## What this is

`py-common` is a shared Python package of helpers for building CLIs and AI media tools quicker — the Python counterpart to [js-common](https://github.com/rtorcato/js-common). It holds seven standard-library-only modules in `src/py_common/`. Releases are git tags only (latest `v0.2.0`); it is not published to PyPI. Consumers vendor modules by copying them and verifying with `scripts/check_vendored.py` against `vendor-manifest.json`. The Python floor is 3.12.

## Layout

- `src/py_common/` — the package (src layout, typed: ships `py.typed`).
- `vendor-manifest.json` — sha256 of every vendorable module. After changing anything in `src/py_common`, run `uv run python scripts/gen_vendor_manifest.py` and commit the result; a test fails otherwise.
- `scripts/` — `gen_vendor_manifest.py` (regenerates the manifest) and `check_vendored.py` (standard library only; consumers copy it from a tag and run it in their CI).
- `tests/` — pytest suite.
- `pyproject.toml` — project metadata and all tool config (ruff, mypy, pytest).
- `uv.lock` — committed lockfile; CI runs with `--locked`.
- `docs/` — the Docusaurus docs site (https://docs.torcato.dev/py-common/), the only Node project; `pyproject.toml` and the Python CI jobs ignore it. The API pages are generated from `src/py_common` with griffe on every docs build (`pnpm --filter @rtorcato/py-common-docs build`, which needs uv), so don't hand-edit `docs/docs/api/` except `index.md`. `docs/docs/use-instead.md` is the one source of the "which package to use instead" page.
- `brand/` — brand-kit banner, social card and favicon sources.

## Commands

Everything runs through [uv](https://docs.astral.sh/uv/). Run these before every commit:

```bash
uv sync                      # install deps into .venv
uv run ruff check            # lint
uv run ruff format --check   # formatting (drop --check to fix)
uv run mypy                  # strict type check
uv run pytest                # tests
```

CI (`.github/workflows/ci.yml`) runs the same four, plus a `ci` gate job.

## Conventions

- Python `>=3.12`. CI tests the floor and the newest stable interpreter.
- Public code is fully typed; `mypy --strict` must stay green. Don't weaken it with blanket `# type: ignore`.
- Tool config lives in `pyproject.toml`, not in separate files.
- Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:` …). Reference the issue with `Closes #N`.
- Every GitHub Action in `.github/workflows/` is pinned to a full commit SHA with a `# vX.Y.Z` comment. Keep it that way; Dependabot bumps them.
- Don't add dependencies, publishing or release workflows without an approved issue.
- Never commit secrets or `.env` files.

## Agent files

- `.repo-ai.json` configures the `ai-loop` pipeline (`ciWorkflow: "ci.yml"`).
- `.repo-tooling.json` records the `repo-tooling` standard for this repo. Run `npx @rtorcato/repo-tooling doctor` to check it.
