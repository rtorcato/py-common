<!-- brand-kit:banner:start -->
<picture>
  <source media="(max-width: 640px)" srcset="./brand/banner-mobile.png">
  <img src="./brand/banner.png" alt="py-common banner" width="1600">
</picture>
<!-- brand-kit:banner:end -->

# py-common

Python helpers for building CLIs and AI media tools quicker.

The Python counterpart to [js-common](https://github.com/rtorcato/js-common).

**Docs:** [docs.torcato.dev/py-common](https://docs.torcato.dev/py-common/)

> **Status: early.** The repo has seven standard-library-only modules on `main` (`dirs`,
> `files`, `htmljson`, `media`, `proc`, `text`, `timecode`). It is not published to PyPI.
> The latest tag, `v0.2.0`, has all seven. The first tag, `v0.1.0`, contained only `htmljson`.
> See [ROADMAP.md](ROADMAP.md).

Not sure you need py-common? [Which package to use instead](docs/docs/use-instead.md) says what to
use for each job, and when a py-common helper is the better choice.

## Vendoring a module

Skills and small tools that cannot take a pip dependency copy modules out of py-common.
Every module in `src/py_common` (except `__init__.py`) is standard library only and stands
alone, so a single file can be copied.

> **The latest release tag is `v0.2.0`**, with all seven modules (`dirs`, `files`, `htmljson`,
> `media`, `proc`, `text`, `timecode`). It is a git tag only: py-common is not published
> to PyPI, so vendoring from a tag is the way to use it.

1. **Pin a release tag**, such as `v0.2.0`. Never vendor from `main` or any other branch.
2. **Copy the files** from that tag into your repo, for example
   `src/py_common/htmljson.py` to `vendor/py_common/htmljson.py`. Put nothing else in that
   directory, and no `__init__.py`. Copy `scripts/check_vendored.py` from the same tag too.
3. **Run the check in your CI.** It compares your copies with `vendor-manifest.json` as it
   stands at the tag, which lists the sha256 of every vendorable module:

   ```bash
   python check_vendored.py --tag v0.2.0 --dir vendor/py_common htmljson.py
   ```

   List each module you vendor after the options. The script uses only the standard library
   and exits non-zero, naming the file, when a copy is `CHANGED`, `MISSING`, or `UNLISTED`
   (a `.py` file in the directory that the manifest does not list). It refuses any `--tag`
   that is not a release tag like `v1.2.3`, so `main` fails. `--manifest FILE` reads a local
   manifest instead of fetching one, for offline runs.

To upgrade, change the tag, copy the new files and re-run the check. Do not edit a vendored
file; change it in py-common and take a new tag. Hashes are over the raw bytes, so keep line
endings as they are (`.gitattributes` forces LF in this repo; do the same in yours).

### For py-common maintainers

`vendor-manifest.json` is committed, so every tag carries its own copy. After any change under
`src/py_common`, regenerate it and commit the result:

```bash
uv run python scripts/gen_vendor_manifest.py
```

A test fails when a module changed and the manifest was not regenerated.

## Development

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12 or newer.

```bash
uv sync                      # install into .venv
uv run ruff check            # lint
uv run ruff format --check   # formatting
uv run mypy                  # strict type check
uv run pytest                # tests
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md).

## License

[MIT](LICENSE)
