"""Explicit multi-checkout membership, comparisons and joint review checkpoints."""

import json
import os
import re
import subprocess
from contextlib import contextmanager
from copy import copy
from pathlib import Path

from review_context import digest, load, save
from review_identity import identity, remote_id


@contextmanager
def checkout(path):
    previous = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(previous)


def git_root():
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    if result.returncode == 0:
        return Path(os.fsdecode(result.stdout).rstrip("\n")).resolve()
    return None


def project_file(requested):
    if requested:
        path = requested.resolve()
        return path / ".lazycoding/project.json" if path.is_dir() else path
    here = Path.cwd()
    for parent in (here, *here.parents):
        path = parent / ".lazycoding/project.json"
        if path.is_file():
            return path
    return None


def valid_name(name):
    return isinstance(name, str) and re.fullmatch(r"[\w-][\w.-]*", name)


def discover(requested):
    path = project_file(requested)
    if not path:
        return None
    root = path.parent.parent if path.parent.name == ".lazycoding" else path.parent
    definition = load(path)
    if not isinstance(definition, dict) or not valid_name(definition.get("id")):
        raise ValueError(f"{path} requires a stable project id")
    repos = definition.get("repos")
    if not isinstance(repos, dict) or not repos:
        raise ValueError(f"{path} requires a nonempty repos mapping")

    members = {}
    for name, entry in repos.items():
        if isinstance(entry, str):
            entry = {"path": entry}
        if not valid_name(name) or not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            raise ValueError(f"Invalid project member {name}")
        if set(entry) - {"path", "depends_on", "upstream"} or not isinstance(entry.get("upstream", ""), str):
            raise ValueError(f"Invalid options for project member {name}")
        depends = entry.get("depends_on", [])
        if not isinstance(depends, list) or any(not valid_name(dep) or dep not in repos for dep in depends):
            raise ValueError(f"Invalid dependencies for {name}")
        directory = (root / entry["path"]).resolve()
        members[name] = {**entry, "path": str(directory), "depends_on": sorted(set(depends))}

    current = git_root()
    focus = next((name for name, item in members.items() if item["path"] == str(current)), None)
    if not focus and Path.cwd() != root:
        # A sibling checkout of a fork can stand in for its declared member.
        if current and (requested or current.parent == root):
            active = identity(read_only=True)["repo_id"]
            for name, member in members.items():
                canonical = remote_id(member["upstream"]) if member.get("upstream") else None
                if not canonical and Path(member["path"]).is_dir():
                    with checkout(member["path"]):
                        if git_root() == Path(member["path"]):
                            canonical = identity(read_only=True)["repo_id"]
                if active == canonical:
                    member["path"] = str(current)
                    focus = name
                    break
        if not focus and not requested:
            return None

    paths = set()
    for name, member in members.items():
        directory = Path(member["path"])
        with checkout(directory):
            if git_root() != directory or directory in paths:
                raise ValueError(f"{name} must point to a distinct Git checkout root")
        paths.add(directory)
    return {"id": definition["id"], "repos": members, "focus": focus}


def comparisons(project, args):
    """Keep branch names and PR numbers local to the selected checkout."""
    repos = project["repos"]
    focused = args.member or args.base or args.commit or args.pr
    focus = (args.member or project["focus"]) if focused else None
    if focused and focus not in repos:
        raise ValueError("Choose a project member with --member NAME or run from its checkout")
    extra = {}
    for name, base, head in args.compare:
        if name not in repos or name in extra or name == focus:
            raise ValueError(f"Unknown or duplicate comparison for {name}")
        extra[name] = (base, head)
    if extra and (args.staged or args.uncommitted):
        raise ValueError("Use --compare for committed comparisons")
    selected = {}
    for name in repos:
        item = copy(args)
        if name in extra:
            item.base, item.head = extra[name]
            item.commit = item.pr = None
            item.worktree = False
        elif (focus or extra) and name != focus:
            item.context_only = True
            item.base = item.head = item.pr = item.commit = None
            item.worktree = False
        selected[name] = item
    return selected


def fingerprint(value):
    return digest(json.dumps(value, sort_keys=True))


def bind_dependencies(repos, snapshots):
    """Recheck consumers when any direct or transitive provider changes."""
    versions = {name: fingerprint(info) for name, info in snapshots.items()}
    for name, member in repos.items():
        seen = {name}
        stack = member["depends_on"].copy()
        while stack:
            dep = stack.pop()
            if dep not in seen:
                seen.add(dep)
                stack.extend(repos[dep]["depends_on"])
        if len(seen) > 1:
            snapshots[name]["dependencies"] = {dep: versions[dep] for dep in sorted(seen - {name})}


def joint_run(cache, project, states, cycle=None):
    repos = {}
    graph = {}
    baselines = {}
    for name, member in project["repos"].items():
        state = states[name]
        graph[name] = {"repo_id": state["repo_id"], "depends_on": member["depends_on"]}
        baselines[name] = state["fork_sha"]
        keys = ("run", "source", "scope", "pr", "base_sha", "fork_sha", "head_sha", "diffs")
        repos[name] = {**graph[name], "path": member["path"], **{k: state[k] for k in keys}}
    save(cache / "project.json", {"id": project["id"], "repos": graph})
    context = cache / "context" / fingerprint(graph)
    baseline = context / fingerprint(baselines)
    manifest = {
        "scope": "project",
        "project": project["id"],
        "repos": repos,
        "context": {
            "arch": str(baseline / "architecture.json"),
            "contracts": str(baseline / "contracts.json"),
            "rules": str(context / "review-rules.json"),
        },
    }
    if cycle:
        manifest["cycle"] = cycle
    run = cache / "reviews" / fingerprint(manifest)
    save(run / "manifest.json", manifest)
    return run
