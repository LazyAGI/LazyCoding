"""Capture recoverable working copies, compare endpoint line counts and score labeled reviews."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from review_context import git, load, save
from review_project import checkout
from review_scan import CPP, PYTHON, is_test

OTHER_CODE = {".go", ".rs", ".sh", ".java", ".js", ".jsx", ".ts", ".tsx", ".cu", ".cuh", ".swift", ".rb"}


def file_hash(path):
    if path.is_symlink():
        return "link:" + os.readlink(path)
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    return str(path.stat().st_mode) + ":" + checksum.hexdigest()


def git_state():
    if git("ls-files", "--unmerged"):
        raise ValueError("Resolve the unmerged index before taking a snapshot")
    ids = git("rev-parse", "--revs-only", "HEAD").strip()
    patch = subprocess.check_output(["git", "diff", "--cached", "--binary", "--no-ext-diff", "--no-textconv"])
    names = set(git("ls-files", "--cached", "-z").split("\0"))
    extras = set(git("ls-files", "--others", "--exclude-standard", "-z").split("\0"))
    return ids, patch, sorted(names - {""}), sorted(extras - {""})


def snapshot(destination):
    root = Path(git("rev-parse", "--show-toplevel").rstrip("\n")).resolve()
    destination = destination.resolve()
    if destination.is_relative_to(root) or destination.exists():
        raise ValueError("Choose a new private snapshot directory outside the repository")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with checkout(root), tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        folder = Path(temp) / "snapshot"
        files = folder / "files"
        files.mkdir(parents=True, mode=0o700)
        initial = git_state()
        head, patch, tracked, extras = initial
        hashes = {}
        missing = []
        for name in sorted(set(tracked + extras)):
            source = root / name
            if source.parent.resolve() != source.parent:
                raise ValueError(f"Check replaced directory before snapshot: {name}")
            if not source.is_symlink() and not source.exists():
                missing.append(name)
                continue
            if not source.is_symlink() and not source.is_file():
                raise ValueError(f"Capture submodules or special paths separately: {name}")
            target = files / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target, follow_symlinks=False)
            hashes[name] = file_hash(target)
        if initial != git_state() or any(file_hash(root / path) != value for path, value in hashes.items()):
            raise ValueError("Files changed during capture. Retry with a stable checkout.")
        (folder / "index.patch").write_bytes(patch)
        save(
            folder / "manifest.json",
            {
                "root": str(root),
                "head": head,
                "hashes": hashes,
                "missing": missing,
                "untracked": extras,
                "index_sha256": hashlib.sha256(patch).hexdigest(),
            },
        )
        folder.rename(destination)
    return {"snapshot": str(destination), "head": head, "files": len(hashes), "missing": missing}


def verified(folder):
    manifest = load(folder / "manifest.json")
    if hashlib.sha256((folder / "index.patch").read_bytes()).hexdigest() != manifest["index_sha256"]:
        raise ValueError("Index patch changed")
    files = folder / "files"
    hashes = {
        str(path.relative_to(files)): file_hash(path)
        for path in files.rglob("*")
        if path.is_symlink() or path.is_file()
    }
    if hashes != manifest["hashes"]:
        raise ValueError(f"Snapshot changed: {folder}")
    return hashes


def classify(name, roles):
    suffix = Path(name).suffix
    if suffix in PYTHON:
        language = "Python"
    elif suffix in CPP:
        language = "C/C++"
    else:
        language = "other"
    role = "test" if is_test(name) else "production"
    if language == "other" and suffix not in OTHER_CODE:
        role = "other"
    return roles.get(name, role), language


def line_counts(old, new):
    cmd = [
        "git",
        "diff",
        "--no-index",
        "--no-ext-diff",
        "--no-textconv",
        "--numstat",
        "--no-renames",
        "-z",
        "--",
        str(old),
        str(new),
    ]
    output = subprocess.run(cmd, check=False, stdout=subprocess.PIPE)
    if output.returncode not in (0, 1):
        output.check_returncode()
    fields = iter(os.fsdecode(output.stdout).split("\0"))
    for line in fields:
        if not line:
            continue
        added, removed, filename = line.split("\t", 2)
        if not filename:
            left, right = next(fields), next(fields)
            filename = left if right == os.devnull else right
        path = Path(filename)
        base = old if path.is_relative_to(old) else new
        yield str(path.relative_to(base)), added, removed


def compare(before, after, roles):
    before, after = before.resolve(), after.resolve()
    old, new = verified(before), verified(after)
    if set(roles.values()) - {"production", "test", "other"}:
        raise ValueError("Use production, test or other for file roles")
    deleted = defaultdict(list)
    for name in sorted(old.keys() - new.keys()):
        deleted[old[name]].append(name)
    moves = {}
    for name in sorted(new.keys() - old.keys()):
        if deleted[new[name]]:
            moves[deleted[new[name]].pop()] = name
    moved = set(moves) | set(moves.values())
    result = {"moves": moves, "binary": [], "groups": {}, "source": {"added": 0, "deleted": 0, "net": 0}}
    for name, added, removed in line_counts(before / "files", after / "files"):
        if name in moved:
            continue
        if added == "-":
            result["binary"].append(name)
            continue
        role, language = classify(name, roles)
        totals = result["groups"].setdefault(role, {})
        stats = totals.setdefault(language, {"added": 0, "deleted": 0, "net": 0})
        for group in [stats] if role == "other" else [stats, result["source"]]:
            group["added"] += int(added)
            group["deleted"] += int(removed)
            group["net"] = group["added"] - group["deleted"]
    return result


def rate(found, total):
    return len(found) / len(total) if total else None


def score(data):
    positive, negative = set(data["positive"]), set(data["negative"])
    if positive & negative:
        raise ValueError("Positive and negative labels must be disjoint")
    result = {}
    previous = None
    for name, outcome in data["runs"].items():
        hits = set(outcome["hits"])
        false = set(outcome["false_alarms"])
        unknown = set(outcome.get("unknown", []))
        if not hits <= positive or not false <= negative or not unknown <= positive | negative:
            raise ValueError("Outcome contains unregistered labels")
        if (hits | false) & unknown:
            raise ValueError("A decided outcome cannot also be unknown")
        controls = negative - unknown
        stats = {
            "tp": len(hits),
            "positives": len(positive),
            "recall": rate(hits, positive),
            "missed": sorted(positive - hits),
            "unknown": sorted(unknown),
            "fp": len(false),
            "tn": len(controls - false),
            "fpr": rate(false, controls),
        }
        if "stages" in outcome:
            stages = {}
            prior = positive
            for stage in ("candidates", "confirmed", "visible"):
                found = set(outcome["stages"][stage])
                if not found <= prior:
                    raise ValueError(f"Trace every {stage} hit back to the preceding stage")
                stages[stage] = {
                    "hits": len(found),
                    "recall": rate(found, positive),
                    "lost": sorted(prior - found),
                }
                prior = found
            if hits != prior:
                raise ValueError("Visible hits must match the scored report")
            stats["stages"] = stages
        for key in ("cases", "groups"):
            rates = {}
            for group, labels in data.get(key, {}).items():
                ids = set(labels)
                if not ids <= positive | negative:
                    raise ValueError("Unregistered group label")
                rates[group] = {
                    "recall": rate(hits & ids, positive & ids),
                    "fpr": rate(false & ids, controls & ids),
                }
            stats[key] = rates
        available = [row["recall"] for row in stats["cases"].values() if row["recall"] is not None]
        stats["macro_recall"] = sum(available) / len(available) if available else None
        if previous is not None:
            stats.update(gained=sorted(hits - previous), lost=sorted(previous - hits))
        previous = hits
        result[name] = stats
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    take = commands.add_parser("snapshot")
    take.add_argument("directory", type=Path)
    diff = commands.add_parser("compare")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    diff.add_argument("--roles", type=Path)
    metrics = commands.add_parser("score")
    metrics.add_argument("labels", type=Path)
    args = parser.parse_args()
    if args.action == "snapshot":
        return snapshot(args.directory)
    if args.action == "compare":
        return compare(args.before, args.after, load(args.roles) if args.roles else {})
    return score(load(args.labels))


if __name__ == "__main__":
    try:
        print(json.dumps(main(), ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        sys.exit(f"Review measurement: {exc}")
