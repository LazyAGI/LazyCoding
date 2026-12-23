"""Resolve a checkout or PR to its fork family, keeping the actual target separate."""

import json
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import quote, urlsplit

from review_context import cache_root, digest, git, load, save


def remote_id(url):
    """Normalize HTTPS, SSH and scp-style remotes without storing credentials."""
    if "://" not in url:
        match = re.fullmatch(r"(?:[^@/]+@)?([^/:]+):(.+)", url)
        if match:
            url = f"ssh://{match[1]}/{match[2]}"
        elif not url.startswith(("/", ".", "~")):
            url = "https://" + url
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https", "ssh", "git") or not parsed.hostname:
        return None
    host = parsed.hostname.lower()
    defaults = {"http": 80, "https": 443, "ssh": 22, "git": 9418}
    if parsed.port and parsed.port != defaults[parsed.scheme]:
        host += f":{parsed.port}"
    path = parsed.path.strip("/").removesuffix(".git")
    if "/" not in path or any(part in ("", ".", "..") for part in path.split("/")):
        return None
    if host == "github.com":
        path = path.lower()
    return f"{host}/{path}"


def github_root(info):
    """GitHub's source is the root even for a fork of a fork."""
    root = info.get("source") or info.get("parent")
    if info.get("fork") and not root:
        raise ValueError("Missing GitHub fork source")
    return (root or info)["full_name"]


def host_root(remote):
    host, path = remote.split("/", 1)

    def api(cli, resource):
        response = subprocess.check_output(
            [cli, "api", "--hostname", host, resource], stderr=subprocess.DEVNULL, timeout=8
        )
        return json.loads(response)

    if host == "github.com" and re.fullmatch(r"[\w.-]+/[\w.-]+", path):
        info = api("gh", f"repos/{path}")
        if info["full_name"].lower() != path:
            raise ValueError("GitHub repository mismatch")
        return f"github.com/{github_root(info).lower()}"
    if host.startswith("gitlab."):
        seen = set()
        while path not in seen:
            seen.add(path)
            info = api("glab", f"projects/{quote(path, safe='')}")
            if info["path_with_namespace"].lower() != path.lower():
                raise ValueError("GitLab project mismatch")
            parent = info.get("forked_from_project")
            if not parent:
                return f"{host}/{info['path_with_namespace']}"
            path = parent["path_with_namespace"]
        raise ValueError("Cycle in GitLab fork metadata")
    return remote


def resolve_root(remote, read_only):
    path = cache_root() / "identities" / (digest(remote) + ".json")
    cached = load(path) if path.exists() else None
    if cached and time.time() - cached["checked"] < 86400:
        return cached["root"]
    try:
        root = host_root(remote)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError):
        return cached["root"] if cached else remote
    if not read_only:
        save(path, {"remote": remote, "root": root, "checked": time.time()})
    return root


def identity(pr=None, upstream=None, read_only=False):
    """Use explicit family declarations for private mirrors and offline reviews."""
    remotes = git("remote").splitlines()
    origin = "origin" if "origin" in remotes else remotes[0] if len(remotes) == 1 else None
    checkout = remote_id(git("remote", "get-url", origin).strip()) if origin else None
    target = "github.com/" + pr.split("#")[0].lower() if pr else checkout
    if not pr or target == checkout:
        upstream = upstream or git("config", "--default", "", "--get", "lazycoding.upstream").strip()
        if upstream:
            root = remote_id(upstream)
            if not root:
                raise ValueError("Use host/owner/repository for the canonical upstream")
            return {"repo_id": root, "source": target or root}
        if "upstream" in remotes:
            upstream = remote_id(git("remote", "get-url", "upstream").strip())
    else:
        upstream = None
    remote = upstream or target
    if remote:
        return {"repo_id": resolve_root(remote, read_only), "source": target or remote}
    directory = git("rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    return {"repo_id": str(Path(directory).resolve()), "source": None}
