# Contributing

Thanks for your interest in contributing!

## Local setup

You need [uv](https://docs.astral.sh/uv/) (it installs the right Python for you).

```bash
uv sync
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
```

## Commit messages

This project uses [Conventional Commits](https://www.conventionalcommits.org/).
Format: `type(scope): summary` — e.g. `fix(cli): handle empty payload`.
Common types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`.

## Pull requests

- Keep PRs focused and small where possible.
- Make sure ruff, mypy and pytest pass (the commands above; CI runs the same).
- Add tests for new behaviour.
- Describe what changed and why in the PR description.
- Pin any GitHub Action you add to a full commit SHA.
