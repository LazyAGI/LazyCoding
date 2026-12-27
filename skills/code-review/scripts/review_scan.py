"""Read-only static tool adapters. Keep full output off the reviewed checkout."""

import re
import subprocess
import tempfile
from pathlib import Path

from review_context import digest, git, load, save
from review_diff import filename
from review_project import fingerprint

CPP = {".cpp", ".cc", ".c", ".cxx", ".hpp", ".hh", ".h", ".hxx"}
PYTHON = {".py", ".pyi"}


def is_test(name):
    path = Path(name)
    return (
        bool({"test", "tests", "testing", "__tests__"}.intersection(path.parts))
        or path.stem.startswith("test_")
        or path.stem.endswith(("_test", "_tests"))
    )


def sources():
    names = git("ls-files", "--cached", "--others", "--exclude-standard", "-z")
    return sorted({p for p in names.split("\0") if p and Path(p).is_file() and not Path(p).is_symlink()})


def execute(directory, label, command, success=(0,), errors=None):
    output = directory / (label + ".log")
    result = {"command": command, "log": str(output), "ok": False}
    try:
        version = subprocess.run(command[:1] + ["--version"], capture_output=True, timeout=15, check=False)
        result["version"] = (version.stdout + version.stderr).decode(errors="replace").strip()
        with output.open("wb") as stream:
            proc = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, timeout=600, check=False)
        data = output.read_text(errors="replace")
        result["exit"] = proc.returncode
        result["digest"] = digest(data)
        result["ok"] = proc.returncode in success and not (errors and re.search(errors, data, re.MULTILINE))
        if not result["ok"]:
            result["error"] = "Tool failure or incomplete analysis, inspect log"
    except (OSError, subprocess.TimeoutExpired) as exc:
        result["error"] = str(exc)
    return result


def python_scans(directory, files):
    targets = ["./" + name for name in files]
    prod = [
        "./" + name
        for name in files
        if not is_test(name) and not {"examples", "tools"}.intersection(Path(name).parts)
    ]
    checks = {}
    if prod and prod != targets:
        checks["vulture-prod"] = execute(
            directory, "vulture-prod", ["vulture", "--min-confidence", "60", *prod], (0, 3)
        )
    checks["vulture"] = execute(directory, "vulture", ["vulture", "--min-confidence", "60", *targets], (0, 3))
    checks["ruff"] = execute(
        directory,
        "ruff",
        [
            "ruff",
            "check",
            "--no-cache",
            "--no-fix",
            "--select",
            "F401,F841",
            "--output-format",
            "json",
            *targets,
        ],
        (0, 1),
        r"^warning:.*(?:parse|read|failed)",
    )
    return checks


def cpp_scans(directory, database, changed):
    if not database:
        return {"cpp": {"ok": False, "error": "Provide the target's --compdb compile_commands.json"}}
    if database.is_dir():
        database = database / "compile_commands.json"
    if database.name != "compile_commands.json":
        return {
            "cpp": {"ok": False, "error": "Clang-Tidy requires compile_commands.json in its build directory"}
        }
    try:
        commands = load(database)
        units = {str((Path(row["directory"]) / row["file"]).resolve()) for row in commands}
    except (KeyError, OSError, TypeError, ValueError) as exc:
        return {"cpp": {"ok": False, "error": f"Invalid compilation database: {exc}"}}
    missing = sorted(
        name
        for name in changed
        if Path(name).suffix in {".c", ".cc", ".cpp", ".cxx"}
        and Path(name).is_file()
        and str(Path(name).resolve()) not in units
    )
    if not units or missing:
        return {"cpp": {"ok": False, "error": "Missing compilation units", "missing": missing}}
    return {
        "cppcheck": execute(
            directory,
            "cppcheck",
            ["cppcheck", "--project=" + str(database), "--enable=unusedFunction", "-j1"],
            errors=r"\[(?:syntaxError|internalError|missingInclude|preprocessorErrorDirective)\]",
        ),
        "clang-tidy": execute(
            directory,
            "clang-tidy",
            [
                "clang-tidy",
                "-p",
                str(database.parent),
                "--checks=-*,misc-unused-parameters,clang-analyzer-deadcode.DeadStores",
                *sorted(units),
            ],
            errors=r"Error while processing|Skipping .*Compile command not found",
        ),
    }


def references(directory, inventory):
    names = {name.split(".")[-1] for entry in inventory for name in entry["functions"]}
    if not names:
        return None
    keys = directory / "symbols.txt"
    keys.write_text("\n".join(sorted(names)) + "\n", encoding="utf-8")
    return execute(
        directory,
        "references",
        [
            "git",
            "grep",
            "--untracked",
            "-n",
            "-I",
            "-w",
            "-F",
            "-f",
            str(keys),
            "--",
            ".",
        ],
        (0, 1),
    )


def scan(run, manifest, database, cpd, full=False):
    paths = sources()
    changed = {entry[key] for entry in manifest["inventory"] for key in ("path", "old_path")}
    for metadata in manifest["metadata"]:
        lines = metadata["change"].splitlines()
        for line in lines[1:]:
            if line.startswith(("rename from ", "rename to ", "copy from ", "copy to ")):
                changed.add(filename("+++ " + line.split(" ", 2)[2]))
        if " b/" in lines[0]:
            changed.add(lines[0].rsplit(" b/", 1)[1])
    changed.discard("/dev/null")
    languages = {Path(path).suffix for path in (paths if full else changed)}
    directory = Path(tempfile.mkdtemp(prefix="scan-", dir=run))
    tools = {}
    callsites = references(directory, manifest["inventory"])
    if callsites:
        tools["references"] = callsites
    if languages & PYTHON:
        files = [name for name in paths if Path(name).suffix in PYTHON]
        if files:
            tools.update(python_scans(directory, files))
    if languages & CPP or database:
        tools.update(cpp_scans(directory, database, changed))
    if cpd:
        for name, extensions in (("python", PYTHON), ("cpp", CPP)):
            if extensions & languages:
                key = "cpd-" + name
                tools[key] = execute(
                    directory,
                    key,
                    [
                        "pmd",
                        "cpd",
                        "--minimum-tokens",
                        "100",
                        "--language",
                        name,
                        "--dir",
                        ".",
                        "--format",
                        "xml",
                    ],
                    (0, 4),
                )
    report = {
        "sources": paths,
        "tools": tools,
        "complete": all(item["ok"] for item in tools.values()),
        "changed": sorted(changed),
        "snapshot": manifest["cycle"]["snapshot"],
        "full": full,
    }
    save(directory / "results.json", report)
    return {
        "complete": report["complete"],
        "report": str(directory / "results.json"),
        "digest": fingerprint(report),
        "tools": {key: {k: v for k, v in item.items() if k != "command"} for key, item in tools.items()},
    }
