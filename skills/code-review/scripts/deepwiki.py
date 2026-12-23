# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp>=1.10,<2"]
# ///
"""Optional public-repository background for a Codex review."""

import argparse
import asyncio
import json
import re
import time

from review_context import cache_root, digest, gh, load, save
from review_identity import github_root


async def query(repo, question):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    async with (
        streamablehttp_client("https://mcp.deepwiki.com/mcp") as (reader, writer, _),
        ClientSession(reader, writer) as session,
    ):
        await session.initialize()
        args = {"repoName": repo}
        name = "read_wiki_contents"
        if question:
            available = {tool.name for tool in (await session.list_tools()).tools}
            name = "ask_wiki_question" if "ask_wiki_question" in available else "ask_question"
            args["question"] = question
        result = await session.call_tool(name, args)
        text = "\n".join(part.text for part in result.content if part.type == "text").strip()
        if result.isError or not text:
            raise ValueError(text[:300] or "Empty DeepWiki response")
        return text


def lookup(repo, question, refresh=False):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise ValueError("Use a public GitHub owner/repository")
    ttl = (30 if question else 90) * 86400
    path = cache_root() / "wiki" / digest(repo.lower()) / (digest(question) + ".json")
    if path.exists() and not refresh:
        entry = load(path)
        if time.time() - entry["fetched_at"] < ttl:
            return dict(entry, cached=True)
    info = gh("api", "--hostname", "github.com", f"repos/{repo}")
    if info.get("visibility") != "public" or info["full_name"].lower() != repo.lower():
        raise ValueError("DeepWiki requires a verified public GitHub repository")
    root = github_root(info)
    if root.lower() != repo.lower():
        return lookup(root, question, refresh)
    answer = asyncio.run(asyncio.wait_for(query(info["full_name"], question), timeout=45))
    entry = {"repo": root, "question": question, "fetched_at": time.time(), "answer": answer}
    save(path, entry)
    return dict(entry, cached=False)


def excerpt(answer, question):
    """Keep a long wiki from consuming the review context."""
    budget = 4000 if question else 20000
    if len(answer) <= budget or question:
        return answer[:budget]
    pages = re.split(r"(?m)(?=^# Page: )", answer)
    pages = [page for page in pages if page.strip()]
    length = max(1, budget // len(pages) - 2)
    return "\n\n".join(re.sub(r"(?s)<details>.*?</details>", "", page)[:length] for page in pages)[:budget]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("--question", default="", help="Omit for the repository overview")
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    result = lookup(args.repo, args.question.strip(), args.refresh)
    result["source_chars"] = len(result["answer"])
    result["answer"] = excerpt(result["answer"], result["question"])
    print(json.dumps(result, ensure_ascii=False))
