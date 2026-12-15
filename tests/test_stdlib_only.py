"""Every module in ``py_common`` must stay vendorable: standard library only.

Skills copy single files out of this package, so a module may import nothing but the
standard library and nothing from ``py_common`` itself. The one exception is the package
``__init__.py``, which is never vendored and may import its sibling modules.
"""

import ast
import sys
from pathlib import Path

import pytest

import py_common

PACKAGE_DIR = Path(py_common.__file__).resolve().parent
MODULES = sorted(PACKAGE_DIR.rglob("*.py"))


def disallowed_imports(source: str, *, allow_package: bool) -> list[str]:
    """Return every import in ``source`` that is not from the standard library.

    Covers imports at any depth, including inside functions and ``if TYPE_CHECKING`` blocks.
    With ``allow_package`` false, relative imports and ``py_common`` imports count as
    disallowed. Dynamic imports (``importlib``, ``__import__``) are not detected.
    """
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                if not allow_package:
                    found.append("." * node.level + (node.module or ""))
                continue
            names = [node.module or ""]
        else:
            continue
        for name in names:
            root = name.split(".")[0]
            if root == "py_common":
                if not allow_package:
                    found.append(name)
            elif root not in sys.stdlib_module_names:
                found.append(name)
    return found


def test_finds_modules() -> None:
    names = {path.name for path in MODULES}
    assert "htmljson.py" in names
    assert "__init__.py" in names


@pytest.mark.parametrize("path", MODULES, ids=lambda p: str(p.relative_to(PACKAGE_DIR)))
def test_module_imports_only_stdlib(path: Path) -> None:
    allow_package = path.name == "__init__.py"
    found = disallowed_imports(path.read_text(encoding="utf-8"), allow_package=allow_package)
    assert found == [], f"{path.relative_to(PACKAGE_DIR)} imports non-stdlib modules: {found}"


@pytest.mark.parametrize(
    "source",
    [
        "import requests",
        "import requests.adapters",
        "from requests import get",
        "from py_common import htmljson",
        "from py_common.htmljson import script_json",
        "import py_common.htmljson",
        "from . import htmljson",
        "from .htmljson import script_json",
        "from .. import something",
        "def f():\n    import numpy",
        "if False:\n    from yaml import safe_load",
        "import json, requests",
        "try:\n    import tomli\nexcept ImportError:\n    tomli = None",
    ],
)
def test_checker_flags_non_stdlib_imports(source: str) -> None:
    assert disallowed_imports(source, allow_package=False) != []


@pytest.mark.parametrize(
    "source",
    [
        "import json",
        "import os.path",
        "from __future__ import annotations",
        "from collections.abc import Iterator",
        "def f():\n    import html.parser",
        "from typing import TYPE_CHECKING",
    ],
)
def test_checker_accepts_stdlib_imports(source: str) -> None:
    assert disallowed_imports(source, allow_package=False) == []


def test_package_init_may_import_siblings_but_not_third_party() -> None:
    assert disallowed_imports("from .htmljson import script_json", allow_package=True) == []
    assert disallowed_imports("from py_common.htmljson import x", allow_package=True) == []
    assert disallowed_imports("import requests", allow_package=True) == ["requests"]
