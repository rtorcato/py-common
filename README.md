<!-- brand-kit:banner:start -->
<picture>
  <source media="(max-width: 640px)" srcset="./brand/banner-mobile.png">
  <img src="./brand/banner.png" alt="py-common banner" width="1600">
</picture>
<!-- brand-kit:banner:end -->

# py-common

Python helpers for building CLIs and AI media tools quicker.

The Python counterpart to [js-common](https://github.com/rtorcato/js-common).

> **Status: setup.** The repo is scaffolded (uv, ruff, mypy, pytest, CI) but ships no
> feature code yet and is not published. See [ROADMAP.md](ROADMAP.md).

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
