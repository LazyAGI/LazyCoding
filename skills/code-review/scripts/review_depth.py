"""Optional independent cycles and evidence checks. Git snapshots remain the unit of review."""

import ast
import math
import os
import re
from pathlib import Path

from review_context import digest, git, load, save
from review_project import fingerprint, valid_name

# A name hit prompts a check. It cannot prove that a call is collective or reachable.
COMMUNICATION = re.compile(
    r"\b(?:\w+_)?(?:all_?gather|all_?reduce|all_?to_?all|reduce_?scatter|broadcast|barrier|"
    r"gather|scatter|exchange|send|recv)(?:_\w+)?\s*\(",
    re.IGNORECASE,
)


def open_cycle(root, args, project, snapshots):
    task, number = args.new_cycle or args.resume_cycle
    if not valid_name(task) or not re.fullmatch("[1-9][0-9]*", number):
        raise ValueError("Use a simple task name and a positive cycle number")
    if any(not name.strip() for name in args.require):
        raise ValueError("Each requirement needs an ID")
    directory = root / "cycles" / task / number
    rule_files = {
        str(p.resolve()): digest(p.read_bytes().decode("utf-8", "surrogateescape")) for p in args.basis
    }
    definition = {
        "task": task,
        "number": int(number),
        "basis": rule_files,
        "requirements": sorted(set(args.require)),
        "budget": args.budget,
        "snapshot": fingerprint(snapshots),
        "project": project["repos"] if project else None,
    }
    path = directory / "cycle.json"
    if args.new_cycle:
        # Reserve the number before writing any reviewer notes.
        directory.mkdir(mode=0o700, parents=True, exist_ok=False)
        save(path, definition)
    elif load(path) != definition:
        raise ValueError("The cycle inputs changed. Start a new independent cycle.")
    return directory, definition


def ranges(numbers):
    spans = []
    for number in sorted(numbers):
        if spans and spans[-1][1] == number - 1:
            spans[-1][1] = number
        else:
            spans.append([number, number])
    return spans


def read_source(layer, side, path, snapshot):
    if side == "LEFT":
        ref = "" if layer == "unstaged" else snapshot["fork_sha"]
    elif layer in ("worktree", "untracked", "unstaged"):
        return Path(path).read_bytes()
    else:
        ref = "" if layer == "index" else snapshot["head_sha"]
    return os.fsencode(git("show", f"{ref}:{path}"))


def functions(tree, changed):
    """Index private/nested definitions and decorators as well as public APIs."""
    names = set()

    def visit(node, prefix):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            prefix = prefix + node.name + "."
            if not isinstance(node, ast.ClassDef):
                start = min([node.lineno] + [item.lineno for item in node.decorator_list])
                if any(start <= n <= node.end_lineno for n in changed):
                    names.add(prefix[:-1])
        for child in ast.iter_child_nodes(node):
            visit(child, prefix)

    visit(tree, "")
    return names


def communication_guards(tree, sites):
    """Collect review prompts for each term, including local flags used by later branches."""
    terms = set()

    def split(test):
        if isinstance(test, ast.BoolOp):
            for value in test.values:
                split(value)
        else:
            terms.add(f"{test.lineno}: {ast.unparse(test)}")

    def visit(node, assigned):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            assigned = {}
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    assigned[target.id] = node.value
        if isinstance(node, (ast.If, ast.IfExp)) and any(node.lineno <= line <= node.end_lineno for line in sites):
            test = node.test
            if isinstance(test, ast.Name):
                test = assigned.get(test.id, test)
            split(test)
        for child in ast.iter_child_nodes(node):
            visit(child, assigned)

    visit(tree, {})
    return sorted(terms)


def inventory(layer, hunks, snapshot):
    """Collect raw changes before window overlap. Keep both sides of deletions and renames."""
    files = {}
    for hunk in hunks:
        item = files.setdefault(
            hunk.path,
            {
                "layer": layer,
                "path": hunk.path,
                "old_path": hunk.old_path,
                "LEFT": set(),
                "RIGHT": set(),
                "lines": 0,
            },
        )
        for row in hunk.rows:
            if row.raw.startswith(("+", "-")):
                side = "LEFT" if row.old is not None else "RIGHT"
                item[side].add(row.old or row.new)
                item["lines"] += int(bool(row.raw[1:].strip()))
                if COMMUNICATION.search(row.raw[1:]):
                    item.setdefault("communication", []).append(f"{side}:{row.old or row.new}")

    for item in files.values():
        names = set()
        item["manual"] = False
        for side, path in (("LEFT", item["old_path"]), ("RIGHT", item["path"])):
            lines = item[side]
            item[side] = ranges(lines)
            if not lines:
                continue
            if not path.endswith((".py", ".pyi")):
                item["manual"] = True
                continue
            try:
                tree = ast.parse(read_source(layer, side, path, snapshot))
                names.update(functions(tree, lines))
                if side == "RIGHT" and item.get("communication"):
                    sites = [int(line[6:]) for line in item["communication"] if line.startswith("RIGHT:")]
                    item["guards"] = communication_guards(tree, sites)
            except (SyntaxError, ValueError, RecursionError, UnicodeError):
                item["manual"] = True
        item["functions"] = sorted(names)
    return list(files.values())


def checklist(manifest):
    files = {str(i): entry for i, entry in enumerate(manifest["inventory"], 1)}
    lines = sum(entry["lines"] for entry in files.values())
    names = [f"{key}/{name}" for key, entry in files.items() for name in entry["functions"]]
    template = {
        "files": dict.fromkeys(files, ""),
        "functions": dict.fromkeys(names, ""),
        "manual": {key: [] for key, entry in files.items() if entry["manual"]},
        "metadata": dict.fromkeys(map(str, range(1, len(manifest["metadata"]) + 1)), ""),
        "requirements": dict.fromkeys(manifest["cycle"]["requirements"], ""),
        "flows": "",
        "second_pass": "",
        "reuse": "",
        "tests": "",
        "tools": "",
        "independence": "",
        "probes": [],
        "candidates": [],
    }
    sites = [key for key, entry in files.items() if entry.get("communication")]
    if sites:
        template["participants"] = {
            key: {"decisions": "", "mixed_inputs": "", "evidence": ""} for key in sites
        }
        guards = [f"{key}/{term}" for key in sites for term in files[key].get("guards", [])]
        if guards:
            template["guards"] = dict.fromkeys(guards, "")
    return {
        "files": files,
        "metadata": manifest["metadata"],
        "lines": lines,
        "min_probes": max(math.ceil(lines / 100), math.ceil(len(names) / 5)),
        "template": template,
    }


def require_text(record, fields):
    if not isinstance(record, dict):
        raise TypeError("Expected an evidence object")
    for field in fields:
        value = record.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Missing evidence for {field}")


def validate_coverage(manifest, record):
    plan = checklist(manifest)
    require_text(record, ("flows", "second_pass", "reuse", "tests", "tools", "independence"))
    if "participants" in plan["template"]:
        sites = record.get("participants")
        expected = plan["template"]["participants"]
        if not isinstance(sites, dict) or sites.keys() != expected.keys():
            raise ValueError("Check differences between participants at each flagged path")
        for key, fields in expected.items():
            require_text(sites[key], fields)
    for key in ("files", "functions", "metadata", "requirements", "manual", "guards"):
        if key not in plan["template"]:
            continue
        expected = plan["template"][key]
        if not isinstance(record.get(key), dict) or record[key].keys() != expected.keys():
            raise ValueError(f"Coverage differs from the checklist for {key}")
        if key != "manual":
            require_text(record[key], expected)
    count = len(record["functions"])
    for items in record["manual"].values():
        if not isinstance(items, list):
            raise TypeError("List manually checked functions with their evidence")
        for item in items:
            require_text(item, ("name", "evidence"))
        count += len(items)
    expected = max(plan["min_probes"], math.ceil(count / 5))
    seen = set()
    if not isinstance(record.get("probes"), list):
        raise TypeError("List the risk probes")
    for probe in record["probes"]:
        require_text(probe, ("case", "expected", "evidence"))
        seen.add(" ".join(probe["case"].lower().split()))
    if len(seen) < expected:
        raise ValueError(f"Need {expected} distinct probes, got {len(seen)}")
    candidates = record.get("candidates")
    if not isinstance(candidates, list):
        raise TypeError("candidates must be an array, including for a clean review")
    for issue in candidates:
        require_text(issue, ("problem", "evidence"))
        if type(issue.get("id")) is not int or issue["id"] < 1:
            raise ValueError("Use positive integer candidate IDs")
    if len({item["id"] for item in candidates}) != len(candidates):
        raise ValueError("Repeated candidate IDs")


def current_coverage(run, state, evidence):
    """Bind probes and raw candidates to this exact set of notes, scan and assessment."""
    scan = run / "scan.json"
    try:
        results = load(scan)
    except (OSError, ValueError):
        results = {}
    key = fingerprint([evidence, results])
    path = run / "coverage" / f"{key}.json"
    state["coverage_path"] = str(path)
    state["scan_complete"] = False
    state["review_complete"] = False
    if isinstance(results, dict) and results.get("complete") is True:
        try:
            report = load(Path(results["report"]))
            state["scan_complete"] = (
                report["complete"] is True
                and fingerprint(report) == results["digest"]
                and report["snapshot"] == state["cycle"]["snapshot"]
                and all(
                    digest(Path(tool["log"]).read_text(errors="replace")) == tool["digest"]
                    for tool in report["tools"].values()
                )
            )
        except (AttributeError, KeyError, OSError, TypeError, ValueError):
            return
    if state["complete"] and state["scan_complete"] and path.is_file():
        try:
            validate_coverage(state, load(path))
        except (KeyError, OSError, TypeError, ValueError, AttributeError):
            return
        state["review_complete"] = True
