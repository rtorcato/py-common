---
title: API reference
description: Every py-common module, generated from the source with griffe.
sidebar_position: 0
---

# API reference

One page per module, generated from the source with
[griffe](https://mkdocstrings.github.io/griffe/) on every docs build, so a page always
matches the code. Each public name has its signature, its docstring, a Parameters table
and the source it comes from.

Every module is standard library only and stands alone, so you can
[vendor](../index.mdx#install) just the ones you use. There is no root module to import:

| Module | What it does |
|---|---|
| [`py_common.dirs`](./dirs.md) | `cache_dir`: the per-user cache folder, following the XDG rules |
| [`py_common.files`](./files.md) | `atomic_write_text`, `atomic_write_bytes` and `atomic_path`: writes that never leave half a file |
| [`py_common.htmljson`](./htmljson.md) | `script_json`: a Python value as JSON that is safe inside a `<script>` tag |
| [`py_common.media`](./media.md) | `probe` and `parse_probe`: duration, size and audio format from ffprobe |
| [`py_common.proc`](./proc.md) | `run` and `need`: run a command-line tool and fail with one clear error |
| [`py_common.text`](./text.md) | `slugify`, `truncate`, `mask` and `plural` |
| [`py_common.timecode`](./timecode.md) | `format_elapsed`, `format_timestamp` and `parse_timestamp` |

The API can change between minor versions until 1.0. See the
[roadmap](https://github.com/rtorcato/py-common/blob/main/ROADMAP.md).
