# Roadmap

## Now: setup

- [x] uv-managed package with a src layout, ruff, mypy and pytest
- [x] CI with SHA-pinned actions, and Dependabot
- [x] Agent files, brand-kit assets, community health files

## Done: first modules

Seven standard-library-only modules shipped: `dirs`, `files`, `htmljson`, `media`, `proc`,
`text` and `timecode`. `v0.1.0` contained only `htmljson`; `v0.2.0` has all seven.
Consumers vendor single files from a release tag and check them with
`scripts/check_vendored.py`.

## Next: more modules

More shared helpers for CLIs and AI media tools, mirroring what
[js-common](https://github.com/rtorcato/js-common) offers on the JavaScript side. Each one
needs an approved issue first.

## Later: publishing

py-common is a git tag only. Whether it ever publishes to PyPI is not decided, and no
release workflow exists.
