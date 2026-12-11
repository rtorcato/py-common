# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Read [AGENTS.md](AGENTS.md) first: it is the source of truth for layout, commands and conventions, and applies to every agent.

## Quick reference

- `uv sync`, then `uv run ruff check`, `uv run ruff format --check`, `uv run mypy`, `uv run pytest` before every commit.
- Setup phase: no feature code, publishing or release workflows until an approved issue says so.
- Pin any new GitHub Action to a full commit SHA.
