# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Read [AGENTS.md](AGENTS.md) first: it is the source of truth for layout, commands and conventions, and applies to every agent.

## Quick reference

- `uv sync`, then `uv run ruff check`, `uv run ruff format --check`, `uv run mypy`, `uv run pytest` before every commit.
- Seven stdlib-only modules; releases are git tags only (`v0.2.0`, no PyPI); vendoring goes through `scripts/check_vendored.py`; Python floor 3.12.
- Publishing and release workflows need an approved issue first.
- Pin any new GitHub Action to a full commit SHA.
