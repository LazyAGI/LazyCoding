"""Parse a Git patch for both review windows and comment positions."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from typing import NamedTuple

HEADER = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
MAX_HUNKS = 30
MAX_WINDOW_ROWS = 1200
OVERLAP = 30


class Row(NamedTuple):
    old: int | None
    new: int | None
    raw: str

    def display(self):
        return f"{self.old or '-':>6} {self.new or '-':>6} {self.raw}\n"


@dataclass
class Hunk:
    path: str
    header: str
    rows: list
    old_path: str = ""


def filename(header):
    path = header[4:].split("\t", 1)[0]
    if path.startswith('"'):
        # Git quotes special characters and can encode UTF-8 as octal bytes.
        path = ast.literal_eval(path)
        if re.search(r"\\[0-7]{3}", header):
            path = path.encode("latin-1").decode("utf-8", "surrogateescape")
    return path[2:] if path.startswith(("a/", "b/")) else path


def parse_patch(patch):
    """Keep both coordinates through replacements and deletion-only hunks."""
    if patch and (not patch.startswith("diff --git ") or re.search(r"(?m)^diff --(?:cc|combined) ", patch)):
        raise ValueError("Expected a two-sided Git patch. Inspect unresolved paths separately.")
    hunks, metadata = [], []
    for section in re.split(r"(?m)^diff --git ", patch)[1:]:
        lines = section.removesuffix("\n").split("\n")
        starts = [i for i, line in enumerate(lines) if HEADER.match(line)]
        if not starts:
            metadata.append("\n".join(lines))
            continue
        old_path = filename(next(line for line in lines[: starts[0]] if line.startswith("--- ")))
        new_path = filename(next(line for line in lines[: starts[0]] if line.startswith("+++ ")))
        path = old_path if new_path == "/dev/null" else new_path
        for start, end in zip(starts, starts[1:] + [len(lines)]):
            left, removed, right, added = HEADER.match(lines[start]).groups()
            old, new = int(left), int(right)
            rows = []
            for raw in lines[start + 1 : end]:
                if raw.startswith("\\"):
                    rows.append(Row(None, None, raw))
                    continue
                if not raw.startswith(("+", "-", " ")):
                    raise ValueError(f"Malformed patch at {path}: {lines[start]}")
                rows.append(Row(None if raw[0] == "+" else old, None if raw[0] == "-" else new, raw))
                old += raw[0] != "+"
                new += raw[0] != "-"
            if old != int(left) + int(removed or 1) or new != int(right) + int(added or 1):
                raise ValueError(f"Incomplete patch at {path}: {lines[start]}")
            hunks.append(Hunk(path, lines[start], rows, old_path))
    return hunks, metadata


def split_hunk(hunk, budget):
    """Reserve room for new material before carrying over up to 30 context rows."""
    rows = [row.display() for row in hunk.rows]
    header = hunk.header + "\n"
    limit = budget - len(header)
    start = 0
    while start < len(rows):
        size = 0
        end = start
        while end < len(rows) and end - start < MAX_WINDOW_ROWS:
            if end > start and size + len(rows[end]) > limit:
                break
            size += len(rows[end])
            end += 1
        yield header + "".join(rows[start:end])
        if end == len(rows):
            break
        # A single long line is indivisible. Never truncate it or repeat a window.
        next_start = end
        carry = 0
        while next_start > start + 1 and end - next_start < OVERLAP:
            carry += len(rows[next_start - 1])
            if carry > limit // 2 or carry + len(rows[end]) > limit:
                break
            next_start -= 1
        start = next_start


def batches(hunks, budget):
    """Pack small hunks of one file without renumbering disjoint source ranges."""
    parts = []
    path = None
    size = 0
    for hunk in hunks:
        for window, part in enumerate(split_hunk(hunk, budget)):
            if parts and (
                window or path != hunk.path or size + len(part) > budget or len(parts) >= MAX_HUNKS
            ):
                yield {"path": path, "diff": "".join(parts)}
                parts = []
                size = 0
            parts.append(part)
            path = hunk.path
            size += len(part)
    if parts:
        yield {"path": path, "diff": "".join(parts)}


def positions(hunks):
    """Index unsplit hunks. Context belongs on RIGHT, removed lines on LEFT."""
    result = {}
    for index, hunk in enumerate(hunks):
        for row in hunk.rows:
            if row.new is not None:
                result[hunk.path, "RIGHT", row.new] = (index, row.raw[1:].removesuffix("\r"))
            elif row.old is not None:
                result[hunk.path, "LEFT", row.old] = (index, row.raw[1:].removesuffix("\r"))
    return result
