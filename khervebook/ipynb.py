"""Jupyter / Google Colab notebook (.ipynb) import and export.

Colab notebooks are ordinary .ipynb files, so one conversion handles
both. KherveBook code and markdown cells map directly to Jupyter
code/markdown. latex and sheet cells have no Jupyter equivalent, so
they export as markdown (a $$…$$ block, a ```latex fence, or a table)
but carry their original type and source in the cell's metadata under
"khervebook" — a KherveBook → .ipynb → KherveBook round-trip is
therefore lossless, while the file still opens cleanly in Jupyter and
Colab.

Copyright (C) 2026 Gwilherm Kerherve

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.
"""

import json
import re

from .latextext import is_document

_REF = re.compile(r"^([A-Z]{1,2})(\d{1,3})$")
#: KherveBook per-cell properties carried through .ipynb metadata.
_PROPS = ("title", "collapsed", "column", "width", "height")


def _split(text: str) -> list:
    """Source string -> Jupyter's list-of-lines (newlines kept)."""
    return text.splitlines(keepends=True) or [""]


def _join(source) -> str:
    """Jupyter source (list or string) -> a single string."""
    return "".join(source) if isinstance(source, list) else (source or "")


def _sheet_markdown(src: str) -> str:
    """Render a sheet cell's active grid as a markdown table (display)."""
    try:
        from .sheetcell import col_letter, letter_col
        doc = json.loads(src)
        sheets = doc.get("sheets") or [doc]
        active = doc.get("active")
        sheet = next((s for s in sheets if s.get("name") == active),
                     sheets[0])
        rows, cols = int(sheet.get("rows", 0)), int(sheet.get("cols", 0))
        grid = [["" for _ in range(cols)] for _ in range(rows)]
        for ref, raw in (sheet.get("data") or {}).items():
            m = _REF.match(ref)
            if not m:
                continue
            r, c = int(m.group(2)) - 1, letter_col(m.group(1))
            if 0 <= r < rows and 0 <= c < cols:
                grid[r][c] = str(raw)
        header = "| " + " | ".join(col_letter(c) for c in range(cols)) + " |"
        sep = "|" + "---|" * max(cols, 1)
        body = "\n".join("| " + " | ".join(row) + " |" for row in grid)
        return f"{header}\n{sep}\n{body}"
    except Exception:
        return "```\n" + src + "\n```"


# -- export ----------------------------------------------------------------

def _cell_to_ipynb(item: dict) -> dict:
    t = item.get("type", "code")
    src = item.get("source", "")
    meta = {}
    props = {k: item[k] for k in _PROPS if item.get(k)}
    if props:
        meta["khervebook"] = props
    if t == "code":
        return {"cell_type": "code", "metadata": meta,
                "execution_count": None, "outputs": [],
                "source": _split(src)}
    if t == "markdown":
        return {"cell_type": "markdown", "metadata": meta,
                "source": _split(src)}
    # Other cell types (latex/sheet/note/svg/js/file) have no Jupyter
    # equivalent: render a readable markdown display and keep the original
    # type + source in metadata so a round-trip is lossless.
    kb = meta.setdefault("khervebook", {})
    kb["type"] = t
    kb["source"] = src
    body = _display_body(t, src)
    return {"cell_type": "markdown", "metadata": meta, "source": _split(body)}


def _note_markdown(src: str) -> str:
    """A Note cell's HTML as a markdown display block (Jupyter renders it)."""
    try:
        doc = json.loads(src)
        if isinstance(doc, dict) and "html" in doc:
            return doc["html"]
    except (ValueError, TypeError):
        pass
    return src


def _file_markdown(src: str) -> str:
    names = []
    try:
        doc = json.loads(src)
        if isinstance(doc, dict):
            if "files" in doc:                 # multi-file format
                names = [f.get("name") for f in doc["files"] if f.get("name")]
            elif doc.get("name"):              # legacy single-file format
                names = [doc["name"]]
    except (ValueError, TypeError):
        pass
    if not names:
        return "📎 Attached files"
    listed = ", ".join(f"`{n}`" for n in names)
    return f"📎 **Attached files:** {listed}"


def _ktex_markdown(src: str) -> str:
    try:
        doc = json.loads(src)
        name = (doc.get("file") or {}).get("name", "")
    except (ValueError, TypeError, AttributeError):
        name = ""
    return f"📄 **KherveTeX document:** `{name}`" if name \
        else "📄 KherveTeX document"


def _mol_markdown(src: str) -> str:
    try:
        mol = json.loads(src)["kmol"]["mol3d"]
        counts = {}
        for a in mol.get("atoms", []):
            counts[a[0]] = counts.get(a[0], 0) + 1
        order = sorted(counts, key=lambda e: (e != "C", e != "H", e))
        formula = "".join(e + (str(counts[e]) if counts[e] > 1 else "")
                          for e in order)
        label = mol.get("label") or mol.get("name") or "Molecule"
        return f"⚛ **Molecule:** {label} ({formula})"
    except (ValueError, TypeError, KeyError, AttributeError):
        return "⚛ Molecule"


def _samples_markdown(src: str) -> str:
    from .samples import SampleRegistry
    try:
        reg = SampleRegistry()
        reg.load(json.loads(src))
    except (ValueError, TypeError):
        return "🧪 Samples"
    rows = ["**Samples**", "", "| ID | Name | Composition | Status | "
            "Made from |", "|---|---|---|---|---|"]
    rows += [f"| {s.id} | {s.name} | {s.composition} | {s.status} | "
             f"{', '.join(s.parents)} |" for s in reg]
    return "\n".join(rows)


def _ref_markdown(src: str) -> str:
    from . import refs
    try:
        doc = json.loads(src)
        style = doc.get("style", "numbered")
        lines = ["**References**", ""]
        for i, e in enumerate(doc.get("entries") or [], 1):
            e = refs.normalise(e)
            lines.append(f"{i}. " + refs.plain(refs.format_entry(e, style)))
        return "\n".join(lines)
    except (ValueError, TypeError, AttributeError):
        return "📚 References"


def _lab_markdown(src: str) -> str:
    from .labmath import to_markdown
    try:
        doc = json.loads(src)
        return to_markdown(doc["kind"], doc.get("data"))
    except (ValueError, TypeError, KeyError):
        return "🧪 Lab record"


def _display_body(t: str, src: str) -> str:
    if t == "latex":
        return ("```latex\n" + src + "\n```" if is_document(src)
                else "$$\n" + src.strip() + "\n$$")
    if t == "sheet":
        return _sheet_markdown(src)
    if t == "note":
        return _note_markdown(src)
    if t == "file":
        return _file_markdown(src)
    if t == "js":
        return "```javascript\n" + src + "\n```"
    if t == "ktex":
        return _ktex_markdown(src)
    if t == "mol":
        return _mol_markdown(src)
    if t == "lab":
        return _lab_markdown(src)
    if t == "ref":
        return _ref_markdown(src)
    if t == "samples":
        return _samples_markdown(src)
    if t == "calendar":
        from . import calmodel
        try:
            return calmodel.to_markdown(json.loads(src))
        except (ValueError, TypeError):
            return "📅 Calendar"
    if t in ("slide", "cad"):
        what = "KherveSlide deck" if t == "slide" else "KherveCAD design"
        try:
            name = (json.loads(src).get("file") or {}).get("name", "")
        except (ValueError, TypeError, AttributeError):
            name = ""
        return f"🖥 **{what}:** `{name}`" if name else f"🖥 {what}"
    if t == "svg":
        return src if src.lstrip().startswith("<svg") else "```\n" + src + "\n```"
    return "```\n" + src + "\n```"


def to_ipynb(items: list) -> str:
    """Serialise KherveBook cell dicts to a Jupyter/Colab .ipynb string."""
    doc = {
        "cells": [_cell_to_ipynb(it) for it in items],
        "metadata": {
            "kernelspec": {"display_name": "Python 3",
                           "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    return json.dumps(doc, indent=1)


def samples_of(text: str):
    """A sample register an earlier export kept in the metadata, or None
    (it now travels as a Samples cell)."""
    try:
        meta = json.loads(text).get("metadata") or {}
        return (meta.get("khervebook") or {}).get("samples")
    except (ValueError, AttributeError):
        return None


# -- import ----------------------------------------------------------------

def from_ipynb(text: str) -> list:
    """Parse a .ipynb (Jupyter or Colab) into KherveBook cell dicts."""
    nb = json.loads(text)
    items = []
    for cell in nb.get("cells", []):
        meta = cell.get("metadata") or {}
        kb = meta.get("khervebook") or {}
        if kb.get("type") in ("latex", "sheet", "note", "svg", "js",
                              "file", "ktex", "mol", "lab", "ref",
                              "slide", "cad", "samples",
                              "calendar") and \
                "source" in kb:
            item = {"type": kb["type"], "source": kb["source"]}
        else:
            ct = cell.get("cell_type", "code")
            item = {"type": "code" if ct == "code" else "markdown",
                    "source": _join(cell.get("source", ""))}
        for k in _PROPS:
            if k in kb:
                item[k] = kb[k]
        items.append(item)
    return items
