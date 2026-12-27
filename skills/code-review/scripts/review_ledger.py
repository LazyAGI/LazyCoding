"""Record evidence and issue history outside the checkout. One coordinator per task."""

import argparse
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from review import status
from review_context import load, save
from review_depth import require_text
from review_project import fingerprint

ALLOWED = {
    "investigate": {"pending", "investigate", "confirm", "failed"},
    "confirm": {"pending", "investigate", "failed"},
    "reject": {"pending", "investigate", "confirm", "failed"},
    "duplicate": {"pending", "investigate", "confirm"},
    "fix": {"confirm", "failed"},
    "verify": {"fix", "failed"},
    "failed": {"fix"},
    "reopen": {"verify", "reject", "duplicate"},
}
CLOSED = {"verify", "reject"}


def new_task():
    return {"batches": {}, "items": {}, "finished": {}, "accepted": None}


def read_batch(args):
    if args.report:
        if not args.cycle or not args.revision or args.cross:
            raise ValueError("Import reports with --cycle and --revision")
        return args.cycle, {"revision": args.revision, "reports": {"local": load(args.report)}}
    state = status(args.run.resolve(), True)
    if not state.get("review_complete"):
        raise ValueError("Archive only completed independent assessments")
    cycle = state["cycle"]
    if cycle["project"] and state["scope"] != "project":
        raise ValueError("Use the completed joint run for a project")
    sources = {"local": state}
    reports = {}
    if state["scope"] == "project":
        if not args.cross:
            raise ValueError(
                "Supply --cross with the joint findings, including an empty issues array if clean"
            )
        sources = {name: status(Path(info["run"]), True) for name, info in state["repos"].items()}
        reports["@joint"] = load(args.cross)
    elif args.cross:
        raise ValueError("--cross requires a joint review")
    for name, member in sources.items():
        reports[name] = {
            "pr_info": {
                "branch": None,
                "base": None,
                "base_sha": member["base_sha"],
                "head_sha": member["head_sha"],
                "scope": member["scope"],
                "summary": f"Review of {member['repo_id']}",
            },
            "checks": [member["coverage_path"]],
            "issues": member["coverage"]["candidates"],
        }
    return cycle["number"], {
        "revision": cycle["snapshot"],
        "run": state["run"],
        "reports": reports,
        "task": cycle["task"],
        "evidence": fingerprint(state),
    }


def ingest(task, args):
    cycle, batch = read_batch(args)
    key = f"{cycle}.{args.round}"
    batches = task["batches"]
    if key in batches:
        if batches[key] != batch:
            raise ValueError("This batch already has a different input")
        return
    if cycle < 1 or args.round < 1:
        raise ValueError("Cycle and round numbers start at 1")
    if any(int(saved.split(".")[0]) > cycle for saved in batches):
        raise ValueError("Record follow-up evidence in the current cycle")
    if args.round > 1 and f"{cycle}.{args.round - 1}" not in batches:
        raise ValueError("Missing preceding batch")
    if cycle > 1 and str(cycle - 1) not in task["finished"]:
        raise ValueError("Finish the preceding cycle first")
    if task.get("task") and args.round == 1 and not batch.get("run"):
        raise ValueError("Start each independent cycle from its completed assessment")
    if batch.get("task") and task.setdefault("task", batch["task"]) != batch["task"]:
        raise ValueError("A ledger belongs to one task")
    for name, report in batch["reports"].items():
        if not isinstance(report.get("issues"), list):
            raise TypeError("Expected an issues array")
        for index, issue in enumerate(report["issues"], 1):
            require_text(issue, ("problem",))
            # Source IDs may repeat across imports, locations may move.
            uid = f"{key}/{name}/{index}"
            task["items"][uid] = {
                "batch": key,
                "member": name,
                "index": index,
                "state": "pending",
                "events": [],
            }
    batches[key] = batch
    task["finished"].pop(str(cycle), None)
    task["accepted"] = None


def resolve(items, uid):
    item = items[uid]
    if item["state"] == "duplicate":
        return item["events"][-1]["related"]
    return uid


def apply(task, events):
    if not isinstance(events, list):
        raise TypeError("Submit a JSON array of events")
    items = task["items"]
    for event in events:
        require_text(event, ("id", "action", "revision", "evidence"))
        uid, action = event["id"], event["action"]
        item = items[uid]
        history = item["events"]
        if event in history:
            continue
        if item["state"] not in ALLOWED.get(action, set()):
            raise ValueError(f"{uid}: cannot {action} after {item['state']}")
        if action in ("confirm", "reject"):
            require_text(event, ("counterevidence",))
        if action == "duplicate":
            related = event["related"]
            if related == uid or related != resolve(items, related):
                raise ValueError("Link to a distinct root issue")
            if any(resolve(items, other) == uid for other in items if other != uid):
                raise ValueError("Reassign dependent duplicates before merging a root")
        if action == "fix":
            require_text(event, ("patch", "before"))
            if event["before"] == event["revision"]:
                raise ValueError("Record the distinct versions before and after the patch")
        if action in ("verify", "failed") and event["revision"] != history[-1]["revision"]:
            raise ValueError("Verify the fixed revision")
        if action == "verify" and item["state"] == "failed":
            require_text(event, ("retry_reason",))
        if action == "reopen":
            require_text(event, ("new_evidence",))
            if any(event["new_evidence"] in (old["evidence"], old.get("new_evidence")) for old in history):
                raise ValueError("Reopening requires new evidence")
        history.append(event)
        item["state"] = "investigate" if action == "reopen" else action
        task["accepted"] = None
        # Old observations survive. The current cycle must revalidate any new decision.
        current = max(int(key.split(".")[0]) for key in task["batches"])
        task["finished"].pop(str(current), None)


def progress(task):
    items = task["items"]
    totals = {key: Counter() for key in task["batches"]}
    for uid, item in items.items():
        counts = totals[item["batch"]]
        counts["raw"] += 1
        counts[item["state"]] += 1
        for action in {event["action"] for event in item["events"]}:
            counts["ever_" + action] += 1
        if items[resolve(items, uid)]["state"] not in CLOSED:
            counts["unresolved"] += 1
    patches = {
        event["patch"] for item in items.values() for event in item["events"] if event["action"] == "fix"
    }
    return {
        "rounds": {
            key: {**counts, "round_complete": not counts["unresolved"]} for key, counts in totals.items()
        },
        "states": {uid: item["state"] for uid, item in items.items()},
        "distinct": len({resolve(items, uid) for uid in items}),
        "patches": len(patches),
        "finished": task["finished"],
        "accepted": bool(task["accepted"]),
    }


def depth_check(task, cycle, target):
    """A shortfall requests investigation. It never determines acceptance."""
    if target < 0 or f"{cycle}.1" not in task["batches"]:
        raise ValueError("Specify an existing cycle and a nonnegative target")
    roots = set()
    for uid, item in task["items"].items():
        if item["batch"].split(".")[0] != str(cycle):
            continue
        batch = task["batches"][item["batch"]]
        issue = batch["reports"][item["member"]]["issues"][item["index"] - 1]
        if item["state"] in ("duplicate", "reject") or issue.get("severity") == "suggestion":
            continue
        if issue.get("evidence") or item["events"]:
            roots.add(uid)
    return {
        "cycle": cycle,
        "target": target,
        "candidates": len(roots),
        "shortfall": max(0, target - len(roots)),
        "ids": sorted(roots),
    }


def finish(task, args):
    rounds = progress(task)["rounds"]
    if any(not batch["round_complete"] for batch in rounds.values()):
        raise ValueError("Investigate pending items and verify all fixes")
    if args.action == "finish":
        if f"{args.cycle}.1" not in rounds:
            raise ValueError("Missing first batch")
        if args.cycle != max(int(key.split(".")[0]) for key in rounds):
            raise ValueError("Only finish the current cycle")
        evidence = {
            "revision": args.revision,
            "regression": args.regression,
            "checks": args.checks,
            "patch_review": args.patch_review,
        }
        require_text(evidence, evidence)
        key = str(args.cycle)
        if task["finished"].get(key) != evidence:
            task["finished"][key] = evidence
            task["accepted"] = None
        return
    expected = {str(i) for i in range(1, args.cycles + 1)}
    actual = {key.split(".")[0] for key in rounds}
    if not expected or actual != expected or task["finished"].keys() != expected:
        raise ValueError("All requested cycles must have completed checks")
    if task["finished"][str(args.cycles)]["revision"] != args.revision:
        raise ValueError("Acceptance must use the final verified revision")
    evidence = {"revision": args.revision, "acceptance": args.acceptance, "scans": args.scans}
    require_text(evidence, evidence)
    task["accepted"] = evidence


def report_issue(uid, source, item):
    detail = dict(source)
    for event in item["events"]:
        if event["action"] == "confirm":
            detail.setdefault("evidence", event["evidence"])
            detail.update(event.get("issue", {}))
    require_text(detail, ("problem", "evidence", "suggestion", "severity", "category"))
    if detail["severity"] == "medium":
        detail["severity"] = "normal"
    if detail["severity"] not in ("critical", "normal", "suggestion"):
        raise ValueError(f"{uid}: invalid severity")
    if detail["category"] not in ("correctness", "performance", "architecture", "style", "maintainability"):
        raise ValueError(f"{uid}: invalid category")
    result = {
        key: detail.get(key)
        for key in ("start_line", "line", "side", "severity", "category", "problem", "evidence", "suggestion")
    }
    result.update(id=item["index"], file=detail.get("file") or "", replacement=detail.get("replacement"))
    replacement = result["replacement"]
    if replacement is not None:
        require_text(replacement, ("original",))
        if not isinstance(replacement.get("code"), str) or replacement.keys() != {"original", "code"}:
            raise ValueError(f"{uid}: supply a valid replacement or null")
    if result["side"] not in ("LEFT", "RIGHT", None) or any(
        value is not None and (type(value) is not int or value < 1)
        for value in (result["start_line"], result["line"])
    ):
        result.update(side=None, start_line=None, line=None, replacement=None)
    return result


def export(task, directory, key):
    batch = task["batches"][key]
    items = task["items"]
    rows = [
        "# Review progress",
        "",
        "| ID | Source | Severity | Category | Location | Problem | State | Root | Evidence |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    mapping = {}
    for uid, item in items.items():
        source = task["batches"][item["batch"]]["reports"][item["member"]]["issues"][item["index"] - 1]
        location = f"{source.get('file', '')}:{source.get('line') or '-'}"
        history = []
        for event in item["events"]:
            details = [event["evidence"]]
            for field in ("counterevidence", "patch", "new_evidence", "decision", "reply"):
                if field in event:
                    details.append(f"{field}={event[field]}")
            history.append(f"{event['action']}@{event['revision']} " + " / ".join(details))
        row = [
            uid,
            source.get("id", "-"),
            source.get("severity", "-"),
            source.get("category", "-"),
            location,
            source["problem"],
            item["state"],
            resolve(items, uid),
            " / ".join(history) or source.get("evidence", "-"),
        ]
        rows.append("| " + " | ".join(str(v).replace("|", r"\|").replace("\n", " ") for v in row) + " |")
    for member, source in batch["reports"].items():
        issues = []
        for index, issue in enumerate(source["issues"], 1):
            uid = f"{key}/{member}/{index}"
            item = items[uid]
            mapping[uid] = {
                "source": issue.get("id"),
                "root": resolve(items, uid),
                "state": item["state"],
                "report_id": None,
            }
            if item["state"] in ("confirm", "fix", "verify", "failed"):
                issues.append(report_issue(uid, issue, item))
                mapping[uid]["report_id"] = index
        info = source.get("pr_info", {})
        pr = {k: info.get(k) for k in ("branch", "base", "base_sha", "head_sha")}
        pr.update(scope=info.get("scope") or "local", summary=info.get("summary") or f"Review {key}")
        stats = dict.fromkeys(("critical", "normal", "suggestion"), 0)
        for issue in issues:
            stats[issue["severity"]] += 1
        report = {
            "pr_info": pr,
            "stats": {**stats, "total": len(issues)},
            "issues": issues,
            "checks": source.get("checks", []),
            "limitations": source.get("limitations", []),
        }
        target = directory if member == "local" and len(batch["reports"]) == 1 else directory / member
        save(target / "review.json", report)
    save(directory / "mapping.json", mapping)
    with tempfile.TemporaryDirectory(dir=directory) as scratch:
        table = Path(scratch) / "fix_progress.md"
        table.write_text("\n".join(rows) + "\n", encoding="utf-8")
        table.replace(directory / table.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    commands = parser.add_subparsers(dest="action", required=True)
    add = commands.add_parser("ingest")
    sources = add.add_mutually_exclusive_group(required=True)
    sources.add_argument("--run", type=Path)
    sources.add_argument("--report", type=Path)
    add.add_argument("--cross", type=Path)
    add.add_argument("--revision")
    add.add_argument("--cycle", type=int)
    add.add_argument("--round", type=int, required=True)
    commands.add_parser("apply")
    summary = commands.add_parser("status")
    summary.add_argument("--cycle", type=int)
    summary.add_argument("--target", type=int)
    out = commands.add_parser("export")
    out.add_argument("directory", type=Path)
    out.add_argument("--cycle", type=int, required=True)
    out.add_argument("--round", type=int, required=True)
    end = commands.add_parser("finish")
    end.add_argument("--cycle", type=int, required=True)
    end.add_argument("--revision", required=True)
    end.add_argument("--regression", required=True)
    end.add_argument("--checks", required=True)
    end.add_argument("--patch-review", required=True)
    accept = commands.add_parser("accept")
    accept.add_argument("--cycles", type=int, required=True)
    accept.add_argument("--revision", required=True)
    accept.add_argument("--acceptance", required=True)
    accept.add_argument("--scans", required=True)
    args = parser.parse_args()
    if args.action in ("status", "export"):
        return update(args)
    # Serialize concurrent retries. OS locks are released if the coordinator is interrupted.
    args.file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with args.file.with_name(args.file.name + ".lock").open("a+b") as lock:
        if sys.platform == "win32":
            import msvcrt

            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX)
        return update(args)


def update(args):
    task = new_task() if args.action == "ingest" and not args.file.exists() else load(args.file)
    if args.action == "ingest":
        ingest(task, args)
    elif args.action == "apply":
        apply(task, json.load(sys.stdin))
    elif args.action in ("finish", "accept"):
        finish(task, args)
    elif args.action == "export":
        export(task, args.directory, f"{args.cycle}.{args.round}")
    if args.action not in ("status", "export"):
        save(args.file, task)
    result = progress(task)
    if args.action == "status" and args.target is not None:
        result["depth"] = depth_check(task, args.cycle, args.target)
    return result


if __name__ == "__main__":
    try:
        print(json.dumps(main(), ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"Review ledger: {exc}")
