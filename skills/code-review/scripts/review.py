"""Prepare, resume and render reviews. Codex performs each reasoning pass."""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from review_context import (
    architecture,
    cache_root,
    digest,
    gh,
    git,
    history,
    load,
    related_api,
    save,
)
from review_depth import (
    checklist,
    current_coverage,
    inventory,
    open_cycle,
    validate_coverage,
)
from review_diff import batches, parse_patch
from review_identity import identity
from review_output import render
from review_project import (
    bind_dependencies,
    checkout,
    comparisons,
    discover,
    fingerprint,
    joint_run,
)
from review_scan import scan

DIFF = [
    "-c",
    "core.quotePath=true",
    "-c",
    "diff.suppressBlankEmpty=false",
    "diff",
    "--no-color",
    "--no-ext-diff",
    "--no-textconv",
    "--src-prefix=a/",
    "--dst-prefix=b/",
    "--submodule=short",
    "--unified=3",
]

DESIGN_FIELDS = {
    "evidence", "abstraction", "data_model", "boundaries", "evolution", "complexity", "consistency",
}


def revision(name):
    return git("rev-parse", "--verify", "--end-of-options", name + "^{commit}").strip()


def pr_info(target):
    repo, number = target.split("#")
    data = gh("api", f"repos/{repo}/pulls/{number}")
    if data["base"]["repo"]["full_name"].lower() != repo.lower():
        raise ValueError("PR base repository differs from the requested repository")
    return data


def untracked():
    for path in git("ls-files", "--others", "--exclude-standard", "-z").split("\0"):
        if not path:
            continue
        result = subprocess.run(
            ["git", *DIFF, "--no-index", "--", os.devnull, path], check=False, stdout=subprocess.PIPE
        )
        if result.returncode not in (0, 1):
            result.check_returncode()
        yield result.stdout.decode("utf-8", "surrogateescape")


def snapshot(args):
    """Read exact commit objects or the requested index/worktree layers."""
    patches = {}
    details = {}
    if args.pr:
        data = pr_info(args.pr)
        base = revision(data["base"]["sha"])
        head = revision(data["head"]["sha"])
        details["head_repo"] = (data["head"].get("repo") or {}).get("full_name")
        scope = "pr"
    elif args.commit:
        head = revision(args.commit)
        headers = git("cat-file", "commit", head).partition("\n\n")[0]
        parent = re.search(r"(?m)^parent ([a-f0-9]+)$", headers)
        base = revision(parent[1]) if parent else empty_tree()
        scope = "commit"
    elif args.base:
        base = revision(args.base)
        head = revision(args.head or "HEAD")
        scope = "worktree" if args.worktree else "branch"
    else:
        ref = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", "HEAD"],
            check=False,
            stdout=subprocess.PIPE,
            text=True,
        )
        if ref.returncode not in (0, 1):
            ref.check_returncode()
        head = ref.stdout.strip() or None
        base = head or empty_tree()
        scope = "staged" if args.staged else "uncommitted"
        if args.context_only:
            scope = "context"

    fork = git("merge-base", base, head).strip() if args.base or args.pr else base
    if scope in ("staged", "uncommitted"):
        patches["index"] = git(*DIFF, "--cached", base, "--")
        if scope == "uncommitted":
            patches["unstaged"] = git(*DIFF, "--")
    elif scope == "worktree":
        patches["worktree"] = git(*DIFF, fork, "--")
    elif scope != "context":
        patches[scope] = git(*DIFF, "--find-renames", fork, head, "--")
    if scope in ("worktree", "uncommitted"):
        patches["untracked"] = "".join(untracked())
    return {
        **details,
        "scope": scope,
        "pr": args.pr,
        "base_sha": base,
        "fork_sha": fork,
        "head_sha": head,
        "diffs": {k: digest(v) for k, v in patches.items()},
    }, patches


def empty_tree():
    oid = subprocess.check_output(["git", "hash-object", "-t", "tree", "--stdin"], input=b"")
    return oid.decode().strip()


def collect(args, upstream=None):
    snapshot_info, patches = snapshot(args)
    snapshot_info.update(identity(args.pr, upstream, args.read_only))
    units = []
    metadata = []
    if args.new_cycle or args.resume_cycle:
        snapshot_info.update(checkout=str(Path.cwd()), inventory=[])
    for layer, patch in patches.items():
        hunks, other = parse_patch(patch)
        if "inventory" in snapshot_info:
            snapshot_info["inventory"].extend(inventory(layer, hunks, snapshot_info))
        metadata.extend({"layer": layer, "change": item} for item in other)
        units.extend({"layer": layer, **unit} for unit in batches(hunks, args.budget))
    return {**snapshot_info, "metadata": metadata}, units


def persist(root, args, snapshot_info, units):
    repo_id = snapshot_info["repo_id"]
    cache = root / "repos" / digest(repo_id)
    index = architecture(cache, snapshot_info["fork_sha"])
    sample = None
    warning = None
    if args.pr and args.history:
        target, number = args.pr.split("#")
        repo = repo_id.removeprefix("github.com/") if repo_id.startswith("github.com/") else target
        current = int(number) if repo.lower() == target.lower() else None
        try:
            sample = history(root, repo, current, args.history)
        except (subprocess.SubprocessError, OSError, ValueError) as error:
            warning = f"History unavailable. Verify current rules from source. {error}"
    elif args.history and repo_id.startswith("github.com/"):
        # Local reviews can reuse the last completed synthesis without fetching PRs.
        directory = root / "history" / digest(repo_id.removeprefix("github.com/"))
        rules = max(directory.glob("*/rules.json"), key=lambda path: path.stat().st_mtime_ns, default=None)
        if rules and rules.with_name("sample.json").exists():
            sample = rules.with_name("sample.json")

    manifest = {
        **snapshot_info,
        "budget": args.budget,
        "index": str(index),
        "history": str(sample) if sample else None,
        "units": len(units),
    }
    run = cache / "runs" / fingerprint(manifest)
    if not (run / "manifest.json").exists():
        for i, unit in enumerate(units, 1):
            save(run / f"unit-{i}.json", unit)
        save(run / "manifest.json", manifest)
    result = status(run)
    if warning:
        result["warning"] = warning
    return result


def read_only_result(project, snapshots, units, number):
    for name, items in units.items():
        snapshots[name]["unit_count"] = len(items)
    total = sum(len(items) for items in units.values())
    if number is not None and not 1 <= number <= total:
        raise ValueError(f"Requested unit {number} of {total}")
    if project:
        result = {"scope": "project", "project": project["id"], "repos": snapshots, "unit_count": total}
    else:
        result = snapshots[None]
    offset = 0
    for name, items in units.items():
        if number is None:
            snapshots[name]["units"] = items
        elif number <= offset + len(items):
            if project:
                result.update(member=name, member_unit=number - offset)
            return {**result, "unit": number, **items[number - offset - 1]}
        offset += len(items)
    return result


def prepare(args):
    root = cache_root()
    project = discover(args.project)
    if project:
        root = root / "projects" / project["id"]
        members = project["repos"]
        selected = comparisons(project, args)
    else:
        if args.member or args.compare:
            raise ValueError("--member and --compare require a project")
        members = {None: {"path": git("rev-parse", "--show-toplevel").rstrip("\n")}}
        selected = {None: args}

    snapshots, units = {}, {}
    for name, member in members.items():
        with checkout(member["path"]):
            info, units[name] = collect(selected[name], member.get("upstream"))
        if project and args.read_only:
            info.update(path=member["path"], depends_on=member["depends_on"])
        snapshots[name] = info
    if args.read_only:
        return read_only_result(project, snapshots, units, args.unit)
    if project:
        bind_dependencies(members, snapshots)
    cycle = None
    if args.new_cycle or args.resume_cycle:
        root, cycle = open_cycle(root, args, project, snapshots)
        for info in snapshots.values():
            info["cycle"] = cycle
    states = {}
    for name, member in members.items():
        with checkout(member["path"]):
            states[name] = persist(root, selected[name], snapshots[name], units[name])
    if not project:
        return states[None]
    run = joint_run(root, project, states, cycle)
    result = status(run)
    for name, state in states.items():
        if "warning" in state:
            result["repos"][name]["warning"] = state["warning"]
    return result


def context_paths(manifest):
    if manifest["scope"] == "project":
        return {key: Path(path) for key, path in manifest["context"].items()}
    paths = {"arch": Path(manifest["index"]).with_name("architecture.json")}
    if manifest["history"]:
        paths["rules"] = Path(manifest["history"]).with_name("rules.json")
    return paths


def read_note(path, field=None):
    """Missing or damaged evidence should reopen the review and allow a replacement."""
    try:
        note = load(path)
    except (FileNotFoundError, ValueError):
        return None
    if field is not None:
        note = note.get(field) if isinstance(note, dict) else None
    return note if isinstance(note, str) and note.strip() else None


def read_context(paths):
    notes = {}
    for key, path in paths.items():
        note = read_note(path)
        if note is not None:
            notes[key] = note
    return notes, sorted(paths.keys() - notes.keys())


def require_context(missing):
    if missing:
        raise ValueError(f"Record missing context first: {', '.join(missing)}")


def note_path(run, manifest, name, *, recording=False):
    paths = context_paths(manifest)
    if name in paths:
        return paths[name]
    if name.isdigit() and 1 <= int(name) <= manifest.get("units", 0):
        notes, missing = read_context(paths)
        if recording:
            require_context(missing)
        return run / fingerprint(notes) / f"review-{int(name)}.json"
    raise ValueError(f"Unknown checkpoint {name}")


def project_status(run, manifest, include_findings):
    notes, missing = read_context(context_paths(manifest))
    members, findings, checkpoints, designs = {}, {}, {}, {}
    for name, member in manifest["repos"].items():
        state = status(Path(member["run"]), include_findings=True)
        findings[name] = state.pop("findings")
        designs[name] = state.pop("design")
        checkpoints[name] = state["checkpoint"]
        members[name] = {**member, **state}
    # A revised contract, unit or design assessment reopens the joint pass.
    inputs = [notes, checkpoints, findings, designs]
    if "cycle" in manifest:
        inputs.append({key: state.pop("coverage", None) for key, state in members.items()})
        inputs.append({key: state["coverage_path"] for key, state in members.items()})
    version = fingerprint(inputs)
    path = run / "checkpoints" / version / "findings.json"
    incomplete = [name for name, member in members.items()
                  if not member.get("review_complete", member["complete"])]
    cross = read_note(path, "cross") if not missing and not incomplete else None
    result = {
        "run": str(run),
        **manifest,
        "repos": members,
        "pending": {name: state["pending"] for name, state in members.items() if state["pending"]},
        "missing_context": missing,
        "incomplete_members": incomplete,
        "checkpoint": str(path),
        "cross_pending": cross is None,
        "complete": cross is not None,
    }
    if "cycle" in manifest:
        result["review_complete"] = result["complete"]
    if include_findings:
        result["notes"] = notes
        result["designs"] = designs
        result["findings"] = {"repos": findings, "cross": cross}
    return result


def status(run, include_findings=False):
    manifest = load(run / "manifest.json")
    if manifest["scope"] == "project":
        return project_status(run, manifest, include_findings)
    notes, missing = read_context(context_paths(manifest))
    folder = run / fingerprint(notes)
    pending = []
    findings = {}
    for number in range(1, manifest["units"] + 1):
        key = f"review-{number}"
        note = read_note(folder / f"{key}.json")
        if note is None:
            pending.append(number)
        else:
            findings[key] = note
    needs_design = bool(manifest["units"] or manifest["metadata"])
    # A baseline can span many changes. Bind the assessment to this run and its exact unit evidence.
    design_path = folder / "design" / f"{fingerprint(findings)}.json"
    design = None
    if needs_design and not pending and design_path.is_file():
        try:
            design = validate_design(load(design_path))
        except ValueError:
            # An incomplete cached assessment must remain replaceable with "record design".
            pass
    design_pending = needs_design and design is None
    result = {
        "run": str(run),
        **manifest,
        "pending": pending,
        "missing_context": missing,
        "design_pending": design_pending,
        "complete": not pending and not missing and not design_pending,
    }
    if "cycle" in manifest:
        current_coverage(run, result, [notes, findings, design])
        if include_findings and result["review_complete"]:
            result["coverage"] = load(Path(result["coverage_path"]))
    if include_findings:
        result["checkpoint"] = folder.name
        result["findings"] = findings
        result["design_checkpoint"] = str(design_path)
        result["design"] = design
    return result


def require_inputs(state):
    if state["pending"]:
        raise ValueError(f"Review outstanding units first: {state['pending']}")
    require_context(state["missing_context"])
    if state.get("incomplete_members"):
        raise ValueError(f"Finish member reviews first: {state['incomplete_members']}")


def validate_design(review):
    if not isinstance(review, dict) or review.keys() != DESIGN_FIELDS:
        raise ValueError(f"Expected design JSON with fields: {', '.join(sorted(DESIGN_FIELDS))}")
    for key, value in review.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Provide a conclusion or an applicability reason for {key}")
    return review


def record(run, name):
    manifest = load(run / "manifest.json")
    note = sys.stdin.read().strip()
    if not note:
        raise ValueError("Provide review findings or context on stdin")
    if name == "coverage" and "inventory" in manifest:
        state = status(run)
        if not state["complete"] or not state["scan_complete"]:
            raise ValueError("Finish the review checkpoints and static scans first")
        assert_current(state)
        note = json.loads(note)
        validate_coverage(manifest, note)
        path = Path(state["coverage_path"])
    elif name == "design" and manifest["scope"] != "project":
        state = status(run, include_findings=True)
        require_inputs(state)
        if not (state["units"] or state["metadata"]):
            raise ValueError("No changes to assess. Record the baseline with arch.")
        path = Path(state["design_checkpoint"])
        note = validate_design(json.loads(note))
    elif manifest["scope"] == "project" and name == "cross":
        state = project_status(run, manifest, include_findings=True)
        require_inputs(state)
        path = Path(state["checkpoint"])
        note = {**state["findings"], "cross": note}
    else:
        path = note_path(run, manifest, name, recording=True)
    save(path, note)
    return {"saved": str(path)}


def show(run, name):
    if name == "findings":
        return status(run, include_findings=True)
    manifest = load(run / "manifest.json")
    if "inventory" in manifest and name == "checklist":
        return checklist(manifest)
    if "inventory" in manifest and name == "coverage":
        return status(run, True).get("coverage")
    path = note_path(run, manifest, name)
    previous = read_note(path)
    if not name.isdigit():
        if previous is not None:
            return previous
        if manifest["scope"] == "project":
            return manifest["repos"]
        if name == "rules":
            return load(Path(manifest["history"]))
        index = load(Path(manifest["index"]))
        index.pop("symbols")
        return index

    unit = load(run / f"unit-{int(name)}.json")
    index = load(Path(manifest["index"]))
    hits = related_api(index, unit["path"], unit["diff"], limit=None)
    unit["baseline_api"] = hits[:40]
    unit["related_omitted"] = max(0, len(hits) - 40)
    notes, _ = read_context(context_paths(manifest))
    unit.update(notes)
    if previous is not None:
        unit["previous_findings"] = previous
    return unit


def assert_current(state):
    """A scan reads live files. Match them to the prepared comparison on both sides of a scan."""
    for path, expected in state["cycle"]["basis"].items():
        if digest(Path(path).read_bytes().decode("utf-8", "surrogateescape")) != expected:
            raise ValueError("The review basis changed. Prepare a new cycle.")
    with checkout(state["checkout"]):
        scope = state["scope"]
        if scope in ("pr", "branch", "commit", "context"):
            if revision("HEAD") != state["head_sha"] or git("status", "--porcelain", "--untracked-files=all"):
                raise ValueError("Use a clean checkout of the prepared head for this scan")
            return
        if scope == "staged" and (git(*DIFF, "--") or git("ls-files", "--others", "--exclude-standard")):
            raise ValueError("A staged scan needs a checkout matching the index")
        live, _ = snapshot(argparse.Namespace(
            pr=None, commit=None, base=state["base_sha"] if scope == "worktree" else None,
            head=None, worktree=scope == "worktree", staged=scope == "staged", context_only=False,
        ))
        if any(live[key] != state[key] for key in live):
            raise ValueError("Checkout changed. Prepare a new cycle.")


def scan_run(run, database, cpd, full):
    run = run.resolve()
    manifest = load(run / "manifest.json")
    if "inventory" not in manifest:
        raise ValueError("Scan the member run of an independent cycle")
    save(run / "scan.json", {"complete": False})
    assert_current(manifest)
    with checkout(manifest["checkout"]):
        results = scan(run, manifest, database, cpd, full)
    assert_current(manifest)
    save(run / "scan.json", results)
    return results


def draft(run, report_path, joint=None):
    state = status(run)
    if state["scope"] == "project":
        raise ValueError("Render each member report from its own checkout and run")
    if state["scope"] not in ("pr", "branch", "commit"):
        raise ValueError("GitHub drafts require a committed comparison")
    require_inputs(state)
    if state["design_pending"]:
        raise ValueError("Record the design assessment before rendering")
    if not state.get("review_complete", True):
        raise ValueError("Finish the cycle coverage first")
    # Project and standalone reviews share the v1 manifest format and use separate cache roots.
    if (run.resolve().match("projects/*/repos/*/runs/*") or state.get("cycle", {}).get("project")) and not joint:
        raise ValueError("Supply the project's completed review with --joint")
    if joint:
        project = status(joint)
        if project["scope"] != "project" or not any(
            Path(member["run"]).resolve() == run.resolve() for member in project["repos"].values()
        ):
            raise ValueError("The joint review does not include this member run")
        require_inputs(project)
        if project["cross_pending"]:
            raise ValueError("Record the cross-repository review before rendering")
    report = load(report_path)
    base, head = state["base_sha"], state["head_sha"]
    info = report["pr_info"]
    if info["head_sha"] != head or info["base_sha"] != base:
        raise ValueError("Report revisions differ from the review snapshot")
    if state["pr"]:
        current = pr_info(state["pr"])
        if current["head"]["sha"] != head or current["base"]["sha"] != base:
            raise ValueError("PR moved. Prepare the new snapshot and recheck the findings.")
    os.chdir(git("rev-parse", "--show-toplevel").rstrip("\n"))
    patch = git(*DIFF, "--find-renames", state["fork_sha"], head, "--")
    if digest(patch) != state["diffs"][state["scope"]]:
        raise ValueError("Current comparison differs from the original patch")
    hunks, _ = parse_patch(patch)
    result = render(hunks, report, head)
    if state["pr"]:
        result["pr"] = state["pr"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    prep = commands.add_parser("prepare", help="Snapshot the requested Git changes")
    prep.set_defaults(context_only=False)
    cycles = prep.add_mutually_exclusive_group()
    for option in ("--new-cycle", "--resume-cycle"):
        cycles.add_argument(option, nargs=2, metavar=("TASK", "N"))
    prep.add_argument("--basis", type=Path, action="append", default=[], help="Plan or rules to fingerprint")
    prep.add_argument("--require", action="append", default=[], help="Requirement to check, repeatable")
    prep.add_argument("--project", type=Path, help="Project directory or explicit project.json")
    prep.add_argument("--member", help="Focus a project review on one member")
    prep.add_argument(
        "--compare",
        nargs=3,
        action="append",
        default=[],
        metavar=("MEMBER", "BASE", "HEAD"),
        help="Add a member-specific comparison (repeatable)",
    )
    target = prep.add_mutually_exclusive_group()
    target.add_argument("--base", help="Target branch or SHA for a merge-base comparison")
    target.add_argument("--pr", help="GitHub owner/repo#number, with both SHAs available locally")
    target.add_argument("--commit")
    target.add_argument("--staged", action="store_true")
    target.add_argument("--uncommitted", action="store_true", help="Default, includes untracked files")
    prep.add_argument("--head", help="Branch head for --base, default HEAD")
    prep.add_argument("--worktree", action="store_true", help="Include local edits against --base")
    prep.add_argument("--budget", type=int, default=60000, help="Diff characters per unit")
    prep.add_argument(
        "--history", type=int, default=5, help="Merged PRs to sample for --pr, 0 disables history"
    )
    prep.add_argument("--read-only", action="store_true", help="Print numbered units without caching")
    prep.add_argument("--unit", type=int, help="Print one unit in read-only mode, starting at 1")
    for command in ("status", "show", "record", "render", "scan"):
        sub = commands.add_parser(command)
        sub.add_argument("run", type=Path)
        if command in ("show", "record"):
            sub.add_argument(
                "name", help="Unit number, arch, rules, contracts, design/cross, findings, checklist or coverage"
            )
        if command == "scan":
            sub.add_argument("--compdb", type=Path)
            sub.add_argument("--cpd", action="store_true", help="Also run PMD CPD")
            sub.add_argument("--full", action="store_true", help="Scan all supported languages in this checkout")
        if command == "render":
            sub.add_argument("report", type=Path)
            sub.add_argument("--joint", type=Path, help="Completed project run for a member review")
    args = parser.parse_args()
    if args.action == "prepare":
        if args.new_cycle or args.resume_cycle:
            if args.read_only:
                prep.error("Independent cycles require a writable review cache")
            args.history = 0
        elif args.basis or args.require:
            prep.error("Use --basis and --require with an independent cycle")
        if args.unit is not None and not args.read_only:
            prep.error("--unit requires --read-only")
        if args.pr and not re.fullmatch(r"[\w.-]+/[\w.-]+#[1-9]\d*", args.pr):
            prep.error("--pr requires owner/repo#number")
        if ((args.head or args.worktree) and not args.base) or (args.head and args.worktree):
            prep.error("Use --head or --worktree only with --base, one at a time")
        if args.budget < 256 or args.history < 0:
            prep.error("Budget must be >= 256 and history >= 0")
        return prepare(args)
    if args.action == "status":
        return status(args.run)
    if args.action == "scan":
        database = args.compdb.resolve() if args.compdb else None
        return scan_run(args.run, database, args.cpd, args.full)
    if args.action == "record":
        return record(args.run, args.name)
    if args.action == "show":
        return show(args.run, args.name)
    return draft(args.run, args.report, args.joint)


if __name__ == "__main__":
    try:
        print(json.dumps(main(), ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        sys.exit(f"Review helper: {exc}")
