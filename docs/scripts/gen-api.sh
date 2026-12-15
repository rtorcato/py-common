#!/usr/bin/env bash
# Regenerate docs/docs/api/<module>.md from the Python source with griffe.
#
# Run from anywhere: `pnpm --filter @rtorcato/py-common-docs gen:api`. It also runs at the
# start of every docs build (see docs/package.json). The output is gitignored: the deploy and
# the `docs` CI job both generate it.
#
# It needs uv. The reusable deploy workflow (repo-tooling docs-deploy-cloudflare.yml) sets up
# only pnpm and Node, so without uv on PATH this falls back to `pipx run uv`; pipx comes with
# the GitHub-hosted Ubuntu runners.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$root"

if command -v uv >/dev/null 2>&1; then
	uv=(uv)
else
	uv=(pipx run uv)
fi

# --locked: the griffe version is the one in uv.lock. --only-group docs: nothing else is installed.
"${uv[@]}" run --locked --only-group docs python docs/scripts/gen_api.py
