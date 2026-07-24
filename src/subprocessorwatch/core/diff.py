"""Snapshot diff engine.

Line-oriented diffing over *normalised* text (see ``extract.py``). We classify
a transition as INITIAL (first ever), UNCHANGED (identical hash), or MODIFIED,
and for MODIFIED we surface the concrete added/removed lines — the exact
material a privacy analyst needs to review ("Vendor added a new sub-processor:
Foobar Analytics in the US").
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field

from .models import ChangeType


@dataclass
class DiffResult:
    change_type: ChangeType
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    summary: str = ""


def diff_texts(old: str | None, new: str) -> DiffResult:
    """Compare a previous normalised text against the new one."""
    if old is None:
        return DiffResult(ChangeType.INITIAL, [], [], "Initial snapshot recorded")
    if old == new:
        return DiffResult(ChangeType.UNCHANGED, [], [], "No change")

    old_lines = old.splitlines()
    new_lines = new.splitlines()
    added: list[str] = []
    removed: list[str] = []
    for line in difflib.unified_diff(old_lines, new_lines, lineterm=""):
        if line.startswith("+++") or line.startswith("---") or line.startswith("@@"):
            continue
        if line.startswith("+"):
            added.append(line[1:].strip())
        elif line.startswith("-"):
            removed.append(line[1:].strip())

    summary = f"{len(added)} line(s) added, {len(removed)} line(s) removed"
    return DiffResult(ChangeType.MODIFIED, added, removed, summary)


def html_diff_table(old: str | None, new: str) -> str:
    """Return an HTML side-by-side diff table (used by the L4 dashboard)."""
    differ = difflib.HtmlDiff(wrapcolumn=80)
    return differ.make_table(
        (old or "").splitlines(),
        new.splitlines(),
        fromdesc="Previous",
        todesc="Current",
        context=True,
        numlines=2,
    )
