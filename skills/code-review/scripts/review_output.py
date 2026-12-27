"""Build GitHub review drafts without posting or modifying the checkout."""

import re

from review_diff import positions


def plain_suggestion(text):
    # Only a verified replacement may create an actionable suggestion block.
    return re.sub(r"(?im)^([ \t]*)(?:`{3,}|~{3,})[ \t]*suggestion\b", r"\1```text", text)


def inline_comment(issue, body, anchors, warnings):
    path = issue["file"]
    side = issue.get("side") or "RIGHT"
    end = issue.get("line")
    start = issue.get("start_line")
    if start is None:
        start = end
    if end is None:
        return None
    if type(end) is not int or type(start) is not int or start < 1 or end < start:
        warnings.append(f"#{issue['id']} invalid range, included in review body")
        return None
    first = anchors.get((path, side, start))
    last = anchors.get((path, side, end))
    if (
        not first
        or not last
        or first[0] != last[0]
        or any((path, side, n) not in anchors for n in range(start, end))
    ):
        warnings.append(f"#{issue['id']} outside one visible hunk, included in review body")
        return None
    comment = {"path": path, "line": end, "side": side, "body": body}
    if start < end:
        comment.update(start_line=start, start_side=side)
    replacement = issue.get("replacement")
    if replacement is not None and side == "LEFT":
        warnings.append(f"#{issue['id']} deleted line, kept textual suggestion")
    elif replacement is not None:
        original = "\n".join(anchors[path, side, n][1] for n in range(start, end + 1))
        code = replacement["code"]
        if original == replacement["original"] and original != code and not re.search(r"(?m)^\s*`{3,}", code):
            comment["body"] += "\n\n```suggestion\n" + code + "\n```"
        else:
            warnings.append(f"#{issue['id']} unverified replacement, kept textual suggestion")
    return comment


def render(hunks, report, head):
    """Resolve coordinates against the original, unsplit comparison."""
    anchors = positions(hunks)
    general = [plain_suggestion(report["pr_info"]["summary"])]
    for field in ("checks", "limitations"):
        if report.get(field):
            items = "\n".join(f"- {plain_suggestion(item)}" for item in report[field])
            general.append(f"### {field.title()}\n\n{items}")
    comments = []
    warnings = []
    seen = {}
    placements = []
    for issue in report["issues"]:
        key = (
            issue["file"],
            issue.get("side"),
            issue.get("start_line"),
            issue.get("line"),
            issue["category"],
            issue["severity"],
            issue["problem"].strip(),
            issue["suggestion"].strip(),
            issue.get("evidence", "").strip(),
        )
        if key in seen:
            placements.append({"id": issue["id"], "duplicate_of": seen[key]})
            warnings.append(f"#{issue['id']} duplicate finding, retained in source report")
            continue
        seen[key] = issue["id"]
        body = plain_suggestion(
            f"**[{issue['severity']}] [{issue['category']}]** {issue['problem']}\n\n"
            f"{issue.get('evidence', '')}\n\n**Suggestion**\n\n{issue['suggestion']}"
        )
        comment = inline_comment(issue, body, anchors, warnings)
        if comment:
            placements.append({"id": issue["id"], "page": len(comments) // 30 + 1,
                               "comment": len(comments) % 30 + 1})
            comments.append(comment)
        else:
            placements.append({"id": issue["id"], "page": 1, "body": True})
            location = issue["file"] or "General"
            if issue.get("line"):
                location += f":{issue['line']}"
            general.append(f"### {location}\n\n{body}")

    payloads = []
    for start in range(0, max(len(comments), 1), 30):
        body = "\n\n".join(general).strip() if start == 0 else f"Review continued ({start // 30 + 1})."
        payloads.append(
            {"commit_id": head, "event": "COMMENT", "body": body, "comments": comments[start : start + 30]}
        )
    return {"warnings": warnings, "payloads": payloads, "placements": placements}
