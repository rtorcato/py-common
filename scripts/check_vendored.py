"""Check vendored py-common modules against the manifest of a pinned release tag.

Standalone on purpose: standard library only, one file. Copy it into your repo from the
same tag you vendor from, and run it in CI::

    python check_vendored.py --tag v0.2.0 --dir vendor/py_common htmljson.py

``FILE`` arguments name the modules you vendor, as paths relative to ``--dir``
(``htmljson.py``). Exit status:

* 0: every vendored file matches the manifest.
* 1: drift. Each offending file is named on stderr as ``CHANGED``, ``MISSING`` or
  ``UNLISTED``.
* 2: the check could not run (bad pin, unreadable manifest, bad arguments).

The pin must be a release tag such as ``v1.2.3``. Branch names, ``main`` included, are
refused. By default the manifest is fetched from the tag's copy of ``vendor-manifest.json``
on GitHub; ``--manifest`` reads a local file instead (for example a checkout of the tag).
"""

import argparse
import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path, PurePosixPath

REPO = "rtorcato/py-common"
MANIFEST_URL = "https://raw.githubusercontent.com/" + REPO + "/refs/tags/{tag}/vendor-manifest.json"
FETCH_TIMEOUT_SECONDS = 15
MAX_MANIFEST_BYTES = 1_000_000

# A release tag: v1.2.3, optionally with a prerelease such as v1.2.3-rc.1.
# ASCII digits only: ``\d`` would also match digits from other scripts.
TAG_PATTERN = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z]+(?:\.[0-9A-Za-z]+)*)?")
SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")


class CheckError(Exception):
    """The check could not run. Reported with exit status 2."""


def validate_tag(tag: str) -> str:
    """Return ``tag`` if it is a release tag, otherwise refuse it."""
    if not TAG_PATTERN.fullmatch(tag):
        raise CheckError(
            f"refusing pin {tag!r}: the pin must be a release tag like v1.2.3, "
            "never a branch such as main"
        )
    return tag


def validate_relative(name: str) -> str:
    """Return ``name`` if it is a plain relative POSIX path that stays inside the directory."""
    path = PurePosixPath(name)
    if (
        not name
        or "\\" in name
        or path.is_absolute()
        or ".." in path.parts
        or path.as_posix() != name
    ):
        raise CheckError(f"invalid file path {name!r}: use a relative path like htmljson.py")
    return name


def parse_manifest(text: str) -> dict[str, str]:
    """Return the ``{path: sha256}`` mapping from manifest JSON text."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise CheckError(f"manifest is not valid JSON: {error}") from error
    if not isinstance(data, dict) or data.get("algorithm") != "sha256":
        raise CheckError("manifest is not a sha256 manifest")
    files = data.get("files")
    if not isinstance(files, dict):
        raise CheckError("manifest has no 'files' table")
    result: dict[str, str] = {}
    for name, digest in files.items():
        if not isinstance(digest, str) or not SHA256_PATTERN.fullmatch(digest):
            raise CheckError(f"manifest has a bad sha256 for {name!r}")
        result[validate_relative(name)] = digest
    return result


def fetch_manifest(tag: str) -> str:
    """Download the manifest as it stands at ``tag``."""
    url = MANIFEST_URL.format(tag=tag)
    try:
        with urllib.request.urlopen(url, timeout=FETCH_TIMEOUT_SECONDS) as response:
            body: bytes = response.read(MAX_MANIFEST_BYTES + 1)
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        raise CheckError(f"could not fetch the manifest for {tag} from {url}: {error}") from error
    if len(body) > MAX_MANIFEST_BYTES:
        raise CheckError(f"manifest at {url} is too large")
    return body.decode("utf-8", errors="replace")


def find_vendored(directory: Path) -> list[str]:
    """Return every ``.py`` file under ``directory`` as a sorted relative POSIX path."""
    return sorted(
        path.relative_to(directory).as_posix()
        for path in directory.rglob("*.py")
        if path.is_file() and "__pycache__" not in path.parts
    )


def compare(manifest: dict[str, str], directory: Path, declared: list[str]) -> list[str]:
    """Return one problem line per drifted file; empty means the copies match.

    Checked: every declared file (``MISSING`` if absent) and every ``.py`` file found in
    ``directory`` (``UNLISTED`` if the manifest does not list it, ``CHANGED`` if its sha256
    differs).
    """
    problems: list[str] = []
    present = set(find_vendored(directory))
    for name in sorted(set(declared) | present):
        if name not in manifest:
            problems.append(f"UNLISTED {name}: not in the manifest for this tag")
        elif name not in present:
            problems.append(f"MISSING  {name}: declared but not found in {directory}")
        else:
            actual = hashlib.sha256((directory / name).read_bytes()).hexdigest()
            if actual != manifest[name]:
                problems.append(
                    f"CHANGED  {name}: sha256 {actual} does not match the manifest "
                    f"({manifest[name]})"
                )
    return problems


def run(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Check vendored py-common modules against a release tag's manifest."
    )
    parser.add_argument("--tag", required=True, help="the pinned release tag, e.g. v1.2.3")
    parser.add_argument("--dir", required=True, type=Path, help="directory holding the copies")
    parser.add_argument(
        "--manifest",
        type=Path,
        help="read the manifest from this file instead of fetching it for the tag",
    )
    parser.add_argument(
        "files", nargs="+", metavar="FILE", help="vendored module, e.g. htmljson.py"
    )
    args = parser.parse_args(argv)

    try:
        tag = validate_tag(args.tag)
        declared = [validate_relative(name) for name in args.files]
        if not args.dir.is_dir():
            raise CheckError(f"--dir {args.dir} is not a directory")
        if args.manifest is not None:
            try:
                text = args.manifest.read_text(encoding="utf-8")
            except OSError as error:
                raise CheckError(f"could not read manifest {args.manifest}: {error}") from error
        else:
            text = fetch_manifest(tag)
        manifest = parse_manifest(text)
    except CheckError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    problems = compare(manifest, args.dir, declared)
    if problems:
        print(f"vendored files drift from py-common {tag}:", file=sys.stderr)
        for line in problems:
            print(f"  {line}", file=sys.stderr)
        return 1
    print(f"ok: {len(declared)} declared file(s) match py-common {tag}")
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
