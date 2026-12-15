"""Generate docs/docs/api/<module>.md from the py_common source with griffe.

Run it from anywhere: ``pnpm --filter @rtorcato/py-common-docs gen:api``. It also runs at
the start of every docs build and ``start`` (see docs/package.json), so the pages always
match the source. The output is gitignored, not committed: the deploy and the ``docs`` CI
job both generate it, which needs uv on the runner.

griffe reads the source statically (nothing is imported), so this needs no install of
py_common itself: ``uv run --only-group docs`` is enough.

Output is mkdocstrings-style Markdown: a heading per public name (everything in a module's
``__all__``), a kind badge, the full signature, the docstring, a Parameters table and a
collapsed "Source code in" block. The docstrings are plain prose (not Google or NumPy
sections), so the tables carry only what the signature knows: name, type and default.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import griffe

REPO_URL = "https://github.com/rtorcato/py-common"
PACKAGE = "py_common"

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "docs" / "api"

# Order the module pages the way the README lists them, alphabetically.
KIND_ORDER = {"type alias": 0, "attribute": 0, "class": 1, "function": 2}


def prose(text: str) -> str:
    """Turn a reStructuredText-flavoured docstring into Markdown.

    The docstrings use ``double backticks`` for code and :class:`Name` style roles. Both
    become single-backtick code spans. Nothing else is rewritten.
    """
    text = re.sub(r":(?:class|func|meth|exc|data|attr|mod):`~?([^`]+)`", r"`\1`", text)
    return re.sub(r"``([^`]+)``", r"`\1`", text)


def table_cell(text: str) -> str:
    """Make ``text`` safe inside a Markdown table cell."""
    return text.replace("|", "\\|").replace("\n", " ")


def code(text: str) -> str:
    """Wrap ``text`` as an inline code span for a table cell."""
    return f"`{table_cell(text)}`"


def parameters(func: griffe.Function, *, drop_self: bool) -> list[griffe.Parameter]:
    params = list(func.parameters)
    if drop_self and params and params[0].name in {"self", "cls"}:
        params = params[1:]
    return params


def signature_block(func: griffe.Function, *, name: str, drop_self: bool = False) -> str:
    """Return the ``def`` line, one parameter per line, keeping ``/`` and keyword-only ``*``."""
    lines: list[str] = []
    params = parameters(func, drop_self=drop_self)
    seen_star = any(p.kind is griffe.ParameterKind.var_positional for p in params)
    previous: griffe.ParameterKind | None = None
    for param in params:
        kind = param.kind
        if (
            previous is griffe.ParameterKind.positional_only
            and kind is not griffe.ParameterKind.positional_only
        ):
            lines.append("/,")
        if kind is griffe.ParameterKind.keyword_only and not seen_star:
            lines.append("*,")
            seen_star = True
        prefix = {
            griffe.ParameterKind.var_positional: "*",
            griffe.ParameterKind.var_keyword: "**",
        }.get(kind, "")
        text = f"{prefix}{param.name}"
        if param.annotation is not None:
            text += f": {param.annotation}"
        if param.default is not None:
            text += f" = {param.default}"
        lines.append(f"{text},")
        previous = kind
    if previous is griffe.ParameterKind.positional_only:
        lines.append("/,")
    returns = f" -> {func.returns}" if func.returns is not None else ""
    keyword = "async def" if "async" in func.labels else "def"
    if not lines:
        return f"{keyword} {name}(){returns}"
    body = "\n".join(f"    {line}" for line in lines)
    return f"{keyword} {name}(\n{body}\n){returns}"


def decorators(obj: griffe.Object) -> str:
    return "".join(f"@{d.value}\n" for d in getattr(obj, "decorators", []))


def parameter_table(func: griffe.Function, *, drop_self: bool = False) -> str:
    params = parameters(func, drop_self=drop_self)
    if not params:
        return ""
    rows = ["| Name | Type | Default |", "|---|---|---|"]
    for p in params:
        kind = {
            griffe.ParameterKind.keyword_only: " (keyword-only)",
            griffe.ParameterKind.positional_only: " (positional-only)",
            griffe.ParameterKind.var_positional: " (`*args`)",
            griffe.ParameterKind.var_keyword: " (`**kwargs`)",
        }.get(p.kind, "")
        type_cell = code(str(p.annotation)) if p.annotation is not None else "—"
        default = code(str(p.default)) if p.default is not None else "required"
        rows.append(f"| {code(p.name)}{kind} | {type_cell} | {default} |")
    return "\n".join(rows)


def source_block(obj: griffe.Object) -> str:
    """A collapsed block with the source, linked to the line on GitHub."""
    if obj.lineno is None or obj.endlineno is None:
        return ""
    rel = f"src/{obj.relative_package_filepath.as_posix()}"
    lines = obj.filepath.read_text(encoding="utf-8").splitlines()
    source = "\n".join(lines[obj.lineno - 1 : obj.endlineno])
    link = f"{REPO_URL}/blob/main/{rel}#L{obj.lineno}-L{obj.endlineno}"
    return (
        "<details>\n"
        f"<summary>Source code in <code>{rel}</code></summary>\n\n"
        f"```python\n{source}\n```\n\n"
        f"[View on GitHub ↗]({link})\n\n"
        "</details>"
    )


def doc(obj: griffe.Object) -> str:
    return prose(obj.docstring.value.strip()) if obj.docstring else ""


def render_function(func: griffe.Function, module: str) -> str:
    out = [
        f"## `{func.name}` {{#{func.name}}}",
        f'<p class="jt-api-meta"><code>{module}.{func.name}</code> '
        '<span class="jt-api-badge">function</span></p>',
        f"```python\n{decorators(func)}{signature_block(func, name=func.name)}\n```",
        doc(func),
    ]
    table = parameter_table(func)
    if table:
        out += ["**Parameters**", table]
    if func.returns is not None:
        out += ["**Returns**", f"{code(str(func.returns))}"]
    out.append(source_block(func))
    return "\n\n".join(part for part in out if part)


def render_class(cls: griffe.Class, module: str) -> str:
    bases = ", ".join(str(b) for b in cls.bases)
    header = f"class {cls.name}({bases})" if bases else f"class {cls.name}"
    is_dataclass = "dataclass" in cls.labels
    out = [
        f"## `{cls.name}` {{#{cls.name}}}",
        f'<p class="jt-api-meta"><code>{module}.{cls.name}</code> '
        '<span class="jt-api-badge">class</span></p>',
        f"```python\n{decorators(cls)}{header}\n```",
        doc(cls),
    ]
    init = cls.members.get("__init__")
    # A dataclass's __init__ takes its fields, which the Attributes table already lists.
    if isinstance(init, griffe.Function) and not is_dataclass:
        table = parameter_table(init, drop_self=True)
        if table:
            out += ["**Parameters**", table]
    # Instance attributes set in __init__ carry no type, so only annotated ones are listed.
    attrs = [
        m
        for m in cls.members.values()
        if isinstance(m, griffe.Attribute)
        and not m.name.startswith("_")
        and m.annotation is not None
    ]
    if attrs:
        rows = ["| Name | Type |", "|---|---|"]
        rows += [f"| {code(a.name)} | {code(str(a.annotation))} |" for a in attrs]
        out += ["**Attributes**", "\n".join(rows)]
    out.append(source_block(cls))
    return "\n\n".join(part for part in out if part)


def render_alias(obj: griffe.Object, module: str) -> str:
    kind = "type alias"
    if isinstance(obj, griffe.Attribute):
        value = str(obj.value)
        annotation = f": {obj.annotation}" if obj.annotation is not None else ""
        line = f"{obj.name}{annotation} = {value}"
    else:
        line = f"type {obj.name} = {getattr(obj, 'value', '')}"
    out = [
        f"## `{obj.name}` {{#{obj.name}}}",
        f'<p class="jt-api-meta"><code>{module}.{obj.name}</code> '
        f'<span class="jt-api-badge">{kind}</span></p>',
        f"```python\n{line}\n```",
        doc(obj),
    ]
    return "\n\n".join(part for part in out if part)


def render_member(obj: griffe.Object, module: str) -> str:
    if isinstance(obj, griffe.Function):
        return render_function(obj, module)
    if isinstance(obj, griffe.Class):
        return render_class(obj, module)
    return render_alias(obj, module)


def kind_of(obj: griffe.Object) -> str:
    if isinstance(obj, griffe.Function):
        return "function"
    if isinstance(obj, griffe.Class):
        return "class"
    return "type alias"


def render_module(mod: griffe.Module, position: int) -> str:
    qualified = f"{PACKAGE}.{mod.name}"
    names = list(mod.exports or [])
    members = [mod[name] for name in names]
    # Types first, then classes, then functions; source order inside each group.
    members.sort(key=lambda m: (KIND_ORDER[kind_of(m)], m.lineno or 0))
    first = (mod.docstring.value.strip().splitlines() or [""])[0] if mod.docstring else ""
    description = prose(first).replace('"', "'")
    frontmatter = "\n".join(
        [
            "---",
            f"title: {qualified}",
            f'description: "{description}"',
            f"sidebar_position: {position}",
            "---",
        ]
    )
    blocks = [
        frontmatter,
        f"# {qualified}",
        f"```python\nfrom {PACKAGE} import {mod.name}\n```",
        doc(mod),
    ]
    summary = ["| Name | Kind |", "|---|---|"]
    summary += [f"| [`{m.name}`](#{m.name}) | {kind_of(m)} |" for m in members]
    blocks.append("\n".join(summary))
    blocks.extend(render_member(m, qualified) for m in members)
    return "\n\n".join(b for b in blocks if b) + "\n"


def main() -> int:
    package = griffe.load(PACKAGE, search_paths=[str(ROOT / "src")], docstring_parser=None)
    modules = sorted(
        (m for name, m in package.members.items() if m.is_module and not name.startswith("_")),
        key=lambda m: m.name,
    )
    OUT.mkdir(parents=True, exist_ok=True)
    # Drop pages for modules that no longer exist; the index page is hand-written.
    for old in OUT.glob("*.md"):
        if old.name != "index.md":
            old.unlink()
    for position, mod in enumerate(modules, start=1):
        (OUT / f"{mod.name}.md").write_text(render_module(mod, position), encoding="utf-8")
    print(f"gen-api: wrote {len(modules)} module page(s) to docs/docs/api")
    return 0


if __name__ == "__main__":
    sys.exit(main())
