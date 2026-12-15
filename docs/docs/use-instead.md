# Which package to use instead

Does py-common have a helper for what you need? Usually it doesn't, and that is on purpose. Use Python's own tools first, then a package from PyPI. Reach for py-common only when a script cannot install a package, such as a skill that has to run with nothing but the standard library.

1. **Python's own tools.** They ship with Python and need no install.
2. **A package from PyPI.** Better tested and better maintained than anything py-common would add. Use one whenever you can add a dependency.
3. **py-common.** A single file you copy into your repo. It uses only the standard library, so it works where nothing can be installed.

Checked on 2026-12-15 against PyPI, GitHub and Python 3.12.14. Every package below exists under that name on PyPI, is not archived, and installs and imports on Python 3.12. Packages that failed a check are left out.

## How to read the table

- **Built into Python** was tried on Python 3.12. Where the standard library is only part of the answer, the cell says what is missing.
- **Package to install** is for code that can add a dependency.
- **When those don't help** says where the limit is. Where py-common has a helper for that case, it links to it. Where it doesn't, the cell says so; no helper is promised.

## Needs py-common covers

These are the modules that exist in py-common today. Each one is a single file with no dependencies.

| Need | Built into Python | Package to install | When those don't help |
|---|---|---|---|
| Cache folder for your app | `Path.home() / ".cache"`, and `os.environ` for `XDG_CACHE_HOME` | [`platformdirs`](https://pypi.org/project/platformdirs/) picks the right folder on macOS, Windows and Linux | A script that can't install `platformdirs`: use [`py_common.dirs.cache_dir`](https://github.com/rtorcato/py-common/blob/main/src/py_common/dirs.py). It follows the XDG rules and uses `~/.cache` on every system. It covers the cache folder only; config and data folders have no helper yet. |
| Config and data folders | `Path.home()` and `os.environ` | [`platformdirs`](https://pypi.org/project/platformdirs/) | A script that can't install anything: py-common has no helper. Build the path from `Path.home()` yourself. |
| Write a file so a crash never leaves half of it | `tempfile` plus `os.replace`, written by hand. The easy mistakes are putting the temp file on another filesystem and skipping the flush. | None to recommend. `atomicwrites` is archived. | Any script that must not corrupt a file: use [`py_common.files`](https://github.com/rtorcato/py-common/blob/main/src/py_common/files.py) (`atomic_write_text`, `atomic_write_bytes`, and `atomic_path` for tools such as ffmpeg that write the file themselves). |
| Put a Python value inside an HTML `<script>` tag | `json.dumps` and `html.escape`. Neither makes JSON safe inside `<script>`: `json.dumps("</script>")` leaves `</script>` as it is. | None checked | A script that builds HTML without a template engine: use [`py_common.htmljson.script_json`](https://github.com/rtorcato/py-common/blob/main/src/py_common/htmljson.py). |
| Run a command and get one clear error | `subprocess.run(check=True)`. A failure raises `CalledProcessError` whose message leaves out the tool's stderr, and a missing tool raises a bare `FileNotFoundError`. `shutil.which` finds a tool. | None needed for most scripts | A script that wants one error type with the tool's last stderr line in it: use [`py_common.proc`](https://github.com/rtorcato/py-common/blob/main/src/py_common/proc.py) (`run`, `need`). |
| Read a media file's duration, size and audio format | Nothing. Python can't read media files. | [`ffprobe`](https://ffmpeg.org/ffprobe.html) is a command-line tool, not a package. Wrapper packages exist but are not listed here, as they were not checked. | A script that can call `ffprobe` but can't install a wrapper: use [`py_common.media`](https://github.com/rtorcato/py-common/blob/main/src/py_common/media.py) (`probe`, `parse_probe`). It needs `ffprobe` on the path. |
| Short text helpers (slug, truncate, mask, plural) | `textwrap.shorten` cuts at word boundaries only. `str` methods cover the rest by hand. | [`python-slugify`](https://pypi.org/project/python-slugify/) for slugs | A script that can't install them: use [`py_common.text`](https://github.com/rtorcato/py-common/blob/main/src/py_common/text.py) (`slugify`, `truncate`, `mask`, `plural`). Lengths count code points, not graphemes. |
| Subtitle and chapter timestamps | `datetime.timedelta` prints days and microseconds, not `00:01:02,500` | None checked for SRT or VTT timestamps | [`py_common.timecode`](https://github.com/rtorcato/py-common/blob/main/src/py_common/timecode.py) (`format_timestamp`, `parse_timestamp`, `format_elapsed`) takes and returns seconds. |

## Needs with no py-common helper

If you came from js-common, these are the areas that have no py-common module. Python's own tools or a package already do the job.

| Need | Built into Python | Package to install | When those don't help |
|---|---|---|---|
| `.env` files | Nothing reads them. `os.environ` reads variables that are already set. | [`python-dotenv`](https://pypi.org/project/python-dotenv/) | A script that can't install it: py-common has no helper. |
| Environment variables with types (bool, int, list) | `os.environ.get(key, default)`. `distutils.util.strtobool` is gone in 3.12, so parse bools yourself. | [`environs`](https://pypi.org/project/environs/), or [`pydantic-settings`](https://pypi.org/project/pydantic-settings/) for a larger service | No py-common helper. |
| File locking | `fcntl` (Unix) and `msvcrt` (Windows) are different APIs, so a lock that works on both is code you write | [`filelock`](https://pypi.org/project/filelock/) (or [`portalocker`](https://pypi.org/project/portalocker/)) | No py-common helper. |
| Checked downloads (a file whose hash must match) | `urllib.request` to fetch and `hashlib.sha256` to compare | [`pooch`](https://pypi.org/project/pooch/) downloads, checks the hash and caches the file | A script that can't install `pooch`: py-common has no helper. Write the fetch, hash and compare yourself. |
| HTTP requests | `urllib.request` | [`httpx`](https://pypi.org/project/httpx/) or [`requests`](https://pypi.org/project/requests/) | No py-common helper. |
| Retry with backoff | A loop around `time.sleep` | [`tenacity`](https://pypi.org/project/tenacity/) | No py-common helper. |
| Timeouts, cancelling, limiting concurrency | `asyncio.timeout`, `asyncio.TaskGroup`, `asyncio.Semaphore`, `threading.Event` | None needed | Not applicable. |
| Cache with expiry | `functools.cache` and `functools.lru_cache` (no expiry) | [`cachetools`](https://pypi.org/project/cachetools/) (`TTLCache`) | No py-common helper. |
| Lists and iterables (batch, dedupe, sort, zip) | `itertools.batched`, `dict.fromkeys`, `sorted`, `zip` | [`more-itertools`](https://pypi.org/project/more-itertools/) for more | Not applicable. |
| Dictionaries and objects | Dict comprehensions, the `\|` merge operator, `dataclasses` | None needed | Not applicable. |
| Dates and times | `datetime`, `zoneinfo`, `date.isocalendar()`, `datetime.isoformat()` | [`humanize`](https://pypi.org/project/humanize/) for "3 hours ago" | Not applicable. |
| Number formatting and statistics | `statistics` (`median`, `stdev`, `quantiles`), `round`, `min`, `max` | [`humanize`](https://pypi.org/project/humanize/) for file sizes such as "1.2 MB" | Not applicable. |
| Currency | `decimal.Decimal` | [`babel`](https://pypi.org/project/Babel/) for formatting | No py-common helper. |
| Email addresses | `email.utils.parseaddr` splits an address and does not validate it | [`email-validator`](https://pypi.org/project/email-validator/) | No py-common helper. |
| Hashing, HMAC, random tokens | `hashlib`, `hmac`, `secrets` | None needed | Not applicable. |
| Colour conversion | `colorsys` | None needed | Not applicable. |
| MIME types | `mimetypes.guess_type` | None needed | Not applicable. |
| Regex escaping | `re.escape` | None needed | Not applicable. |
| HTML escaping | `html.escape` | None needed | Putting JSON inside `<script>` is a different job: see `htmljson` above. |
| URLs | `urllib.parse` (`urljoin`, `urlencode`, `parse_qs`) | None needed | Not applicable. |
| UUIDs | `uuid` | [`shortuuid`](https://pypi.org/project/shortuuid/) for short ids | Not applicable. |
| Logging | `logging` | None needed | Not applicable. |
| Translation | `gettext` | [`babel`](https://pypi.org/project/Babel/) | Not applicable. |
| Password strength | Nothing | [`zxcvbn`](https://pypi.org/project/zxcvbn/) | No py-common helper. |
| Config files | `tomllib` reads TOML; `json` reads and writes JSON | None checked for writing TOML | No py-common helper. |

Areas of js-common that don't map to Python at all, such as DOM events, `.d.ts` types, the launcher CLI and `Result`-style error wrappers, have no row. Python has exceptions and `isinstance` for those jobs.

## Using a py-common module

py-common is not on PyPI, so there is no `pip install`. You copy a module into your repo from a release tag and check it in CI. The steps are in the [README](https://github.com/rtorcato/py-common#vendoring-a-module).

**Only `htmljson` can be vendored today.** The first tag, `v0.1.0`, contains `htmljson` and nothing else. The other six modules (`dirs`, `files`, `media`, `proc`, `text`, `timecode`) are on `main`, but you must not vendor from `main`. They become vendorable with the next tag.

## Not on this page

Packages that failed a check are left out. `atomicwrites` is archived, so it is not recommended. `py-moneyed` has had no release since 2022 and lists no support for Python 3.12 in its metadata, so it is left out of the currency row.
