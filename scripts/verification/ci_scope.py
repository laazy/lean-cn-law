"""Decide whether a PR merge can use the documentation and governance checks. Run from the repository root."""

import os
import re
import subprocess


def is_document(path: str) -> bool:
    if not path.isprintable() or "\\" in path or any(
        part in {"", ".", ".."} or part != part.strip() for part in path.split("/")
    ):
        return False
    if path in {
        "README.md", "README_EN.md", "CONTRIBUTING.md", "CONTRIBUTING_EN.md",
        "AGENTS.md", "GOVERNANCE.md", ".github/PULL_REQUEST_TEMPLATE.md",
    }:
        return True
    # Official Agent Skill Markdown files run doc/infra/brief/RSI-evidence checks
    # without Lean compilation; non-Markdown files under .agents/skills/ stay full CI.
    if path.startswith(".agents/skills/") and path.endswith(".md") and not path.endswith("/.md"):
        return True
    # Only the HTML counterparts of documentation are eligible under site/.
    if re.fullmatch(r"site/(?:en/)?docs/[^/]+\.html", path):
        return not path.endswith("/dashboard.html")
    if not path.startswith("docs/") or not path.endswith(".md"):
        return False
    relative = path.removeprefix("docs/").removeprefix("en/")
    # Mapping shards and calibration reports are checked against model evidence.
    return not relative.startswith("mapping/") and relative not in {
        "legal-mapping.md", "guiding-case-calibration.md",
    }


# Existing regular files only. The lightweight job executes this exact
# governance test and the site checks. New paths and deletions stay full.
PRESENTATION_FILES = frozenset({
    ".github/CODEOWNERS",
    "scripts/tests/test_triage_and_rsi.py",
    "site/assets/wechat-group-qr.png",
    "site/wechat/uplocal/qrcode.png",
    "site/assets/style.css",
    "site/assets/review.css",
    "site/assets/cross-review.css",
    "site/assets/theorem-map/theorem-map.css",
})


def docs_only(event: str, root=".") -> bool:
    if event != "pull_request":
        return False
    try:
        # Match verify_all --ci. Keep deletions visible even for cross-tree renames.
        subprocess.check_output(["git", "rev-parse", "--quiet", "--verify", "HEAD^2"], cwd=root)
        raw = subprocess.check_output(
            ["git", "diff", "--raw", "-z", "--no-renames", "HEAD^1", "HEAD", "--"], cwd=root,
        )
        records = raw.decode("utf-8").split("\0")
        if not raw or records.pop() or len(records) % 2:
            return False
        for header, path in zip(records[::2], records[1::2]):
            old, new, _, _, status = header.split()
            if (old, new, status) == (":100644", "100644", "M") and path in PRESENTATION_FILES:
                continue
            if (old, new, status) not in {
                (":000000", "100644", "A"), (":100644", "100644", "M"), (":100644", "000000", "D"),
            } or not is_document(path):
                return False
        return True
    except (OSError, subprocess.CalledProcessError, ValueError):
        return False


if __name__ == "__main__":
    print("docs_only=" + str(docs_only(os.environ.get("GITHUB_EVENT_NAME", ""))).lower())
