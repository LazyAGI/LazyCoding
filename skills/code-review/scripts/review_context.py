"""Revision-scoped repository context shared between Codex reviews."""

import ast
import hashlib
import json
import os
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path


def digest(text):
    return hashlib.sha256(text.encode("utf-8", "surrogateescape")).hexdigest()


def cache_root():
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base).resolve() / "lazycoding" / "code-review" / "v1"


def save(path, value):
    """An interrupted or concurrent writer must never expose a partial JSON file."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(dir=path.parent) as scratch:
        temp = Path(scratch) / path.name
        data = json.dumps(value, ensure_ascii=False, indent=2)
        temp.write_bytes(data.encode("utf-8", "backslashreplace"))
        temp.chmod(0o600)
        temp.replace(path)


def load(path):
    return json.loads(path.read_bytes())


def git(*args):
    return subprocess.check_output(["git", *args]).decode("utf-8", "surrogateescape")


def gh(*args):
    return json.loads(subprocess.check_output(["gh", *args], timeout=45))


def python_api(source):
    def scan(body, prefix=""):
        for node in body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if node.name.startswith("_"):
                continue
            name = prefix + node.name
            if isinstance(node, ast.ClassDef):
                yield [node.lineno, name, "class " + name]
                yield from scan(node.body, name + ".")
            else:
                kind = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
                signature = f"{kind} {name}({ast.unparse(node.args)})"
                if node.returns:
                    signature += " -> " + ast.unparse(node.returns)
                yield [node.lineno, name, signature]

    return list(scan(ast.parse(source).body))


# A navigation index for other languages. Check the source for full type information.
PATTERNS = {
    ".py": r"^(?:async\s+)?(?:def|class)\s+([^\W_]\w*)",
    ".go": r"^(?:func (?:\([^)]+\)\s+)?|type )([A-Z]\w*)",
    ".js": r"^export\s+(?:default\s+)?(?:async\s+)?(?:function|class|const|interface|type|enum)\s+(\w+)",
    ".rs": r"^\s*pub\s+(?:async\s+)?(?:fn|struct|trait|enum|type)\s+(\w+)",
    ".java": r"^\s*(?:public|protected)\s+[\w<>\[\], ]+?\s+(\w+)\s*[(<{ ]",
    ".h": r"^(?:(?:class|struct|enum)\s+|[\w:*&<> ]+\s+(?=\w+\s*\())(\w+)",
}
ALIASES = {
    ".pyi": ".py",
    ".tsx": ".js",
    ".jsx": ".js",
    ".ts": ".js",
    ".cc": ".h",
    ".cpp": ".h",
    ".c": ".h",
    ".hpp": ".h",
}


def declarations(language, data):
    if language == ".py":
        try:
            return python_api(data)
        except (SyntaxError, ValueError, RecursionError):
            pass  # A newer grammar may be in use. Keep the line-level index.
    pattern = re.compile(PATTERNS[language])
    result = []
    for number, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
        match = pattern.match(line)
        if match:
            result.append([number, match[1], line.strip()[:500]])
    return result


def architecture(cache, revision):
    """Index the baseline directly from Git objects, never from a dirty checkout."""
    directory = cache / "architecture" / revision
    target = directory / "index.json"
    if target.exists():
        return target
    modules = Counter()
    references = []
    symbols = {}
    skipped = []
    pending = []
    for entry in git("ls-tree", "-rlz", revision).split("\0"):
        if not entry:
            continue
        meta, path = entry.split("\t", 1)
        mode, _, oid, size = meta.split()
        if not mode.startswith("100"):
            continue
        file = Path(path)
        modules[file.parts[0] if len(file.parts) > 1 else "."] += 1
        if file.name.lower() in {
            "agents.md",
            "readme.md",
            "architecture.md",
            "pyproject.toml",
            "package.json",
            "cargo.toml",
            "go.mod",
            "cmakelists.txt",
        }:
            references.append(path)
        language = ALIASES.get(file.suffix, file.suffix)
        if language not in PATTERNS:
            continue
        if int(size) > 1_000_000:
            skipped.append(path)
            continue
        pending.append((path, language, oid))
    # Bound memory even in large repositories. cat-file speaks a length-prefixed protocol.
    for offset in range(0, len(pending), 32):
        group = pending[offset : offset + 32]
        ids = "".join(f"{oid}\n" for _, _, oid in group)
        blobs = subprocess.check_output(["git", "cat-file", "--batch"], input=ids.encode())
        pos = 0
        for path, language, oid in group:
            end = blobs.index(b"\n", pos)
            actual, kind, size = blobs[pos:end].decode().split()
            if actual != oid or kind != "blob":
                raise ValueError(f"Unexpected Git object for {path}")
            pos = end + 1
            entries = declarations(language, blobs[pos : pos + int(size)])
            if entries:
                symbols[path] = entries
            pos += int(size) + 1
    save(
        target,
        {
            "revision": revision,
            "modules": modules,
            "references": references,
            "symbols": symbols,
            "skipped_large_sources": skipped,
        },
    )
    return target


def related_api(index, path, diff, limit=40):
    words = set(re.findall(r"\b\w+\b", diff))
    hits = []
    for file, symbols in index["symbols"].items():
        for line, name, signature in symbols:
            if name.rsplit(".", 1)[-1] in words:
                hits.append((file != path, file, line, signature))
    return [f"{file}:{line} {sig}" for _, file, line, sig in sorted(hits)[:limit]]


def fetch_comments(repo, number):
    comments = []
    for kind, resource in [
        ("inline", f"pulls/{number}/comments"),
        ("review", f"pulls/{number}/reviews"),
        ("discussion", f"issues/{number}/comments"),
    ]:
        pages = gh("api", "--paginate", "--slurp", f"repos/{repo}/{resource}?per_page=100")
        for page in pages:
            for item in page:
                if not (item.get("body") or "").strip():
                    continue
                author = item.get("user") or {}
                comments.append(
                    {
                        "kind": kind,
                        "id": item["id"],
                        "author": author.get("login"),
                        "bot": author.get("type") == "Bot",
                        "role": item.get("author_association"),
                        "url": item.get("html_url"),
                        "path": item.get("path"),
                        "line": item.get("line"),
                        "body": item["body"],
                    }
                )
    return comments


def history(cache, repo, current, limit):
    """Refresh changed PRs only. A failed request cannot mark a partial sample complete."""
    pulls = gh(
        "pr",
        "list",
        "--repo",
        repo,
        "--state",
        "merged",
        "--limit",
        str(limit + 1),
        "--json",
        "number,title,updatedAt,mergedAt",
    )
    selected = [p for p in pulls if p["number"] != current][:limit]
    directory = cache / "history" / digest(repo.lower())
    for pr in selected:
        number = pr["number"]
        path = directory / f"{number}-{digest(pr['updatedAt'])}.json"
        if not path.exists():
            save(path, fetch_comments(repo, number))
        pr["comments"] = str(path)
    sample = directory / digest(json.dumps(selected, sort_keys=True)) / "sample.json"
    if not sample.exists():
        save(sample, selected)
    return sample
