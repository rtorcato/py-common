"""Regenerate ``vendor-manifest.json``: the sha256 of every vendorable py-common module.

Run it after any change under ``src/py_common``::

    uv run python scripts/gen_vendor_manifest.py

``--check`` writes nothing and exits 1 when the committed manifest is stale.
A test runs the same comparison, so CI fails on a stale manifest.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_DIR = ROOT / "src" / "py_common"
MANIFEST_PATH = ROOT / "vendor-manifest.json"

FORMAT = 1
ALGORITHM = "sha256"


def build_manifest(package_dir: Path) -> dict[str, object]:
    """Return the manifest for every vendorable module under ``package_dir``.

    Vendorable means a ``.py`` file that is not an ``__init__.py``. Keys are POSIX paths
    relative to ``package_dir``. Hashes are over the raw bytes of each file.
    """
    files = {
        path.relative_to(package_dir).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(package_dir.rglob("*.py"))
        if path.name != "__init__.py" and "__pycache__" not in path.parts
    }
    return {"format": FORMAT, "algorithm": ALGORITHM, "files": files}


def render(manifest: dict[str, object]) -> str:
    """Return the manifest as stable, diff-friendly JSON text."""
    return json.dumps(manifest, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument(
        "--check",
        action="store_true",
        help="do not write; exit 1 if the committed manifest is out of date",
    )
    args = parser.parse_args(argv)

    expected = render(build_manifest(PACKAGE_DIR))
    current = MANIFEST_PATH.read_text(encoding="utf-8") if MANIFEST_PATH.exists() else None
    if args.check:
        if current != expected:
            print(
                "vendor-manifest.json is out of date; run: "
                "uv run python scripts/gen_vendor_manifest.py",
                file=sys.stderr,
            )
            return 1
        return 0
    if current != expected:
        MANIFEST_PATH.write_text(expected, encoding="utf-8", newline="\n")
        print(f"wrote {MANIFEST_PATH.relative_to(ROOT)}")
    else:
        print(f"{MANIFEST_PATH.relative_to(ROOT)} already up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
