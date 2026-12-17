#!/usr/bin/env python3
"""Synchronize the equal contributor wall across contributors.json and bilingual READMEs.

Collects ALL forms of open-source contribution equally (by interdisciplinary
community policy in `docs/decisions.md`, never exclude Issues, comments, or
Discussions—legal scholars and practitioners often contribute exclusively there):
  - Commit authors, committers, and `Co-authored-by:` trailers
  - Pull request authors, reviewers and GitHub-linked commit participants (including unmerged PRs)
  - Commit comment authors, public Project #1 card creators and draft authors
  - Issue authors
  - Issue & PR conversation comment authors (`issues/comments`)
  - Inline PR review comment authors (`pulls/comments`)
  - GitHub Discussions authors, comment authors, and nested reply authors (via GraphQL)

Excludes bots, mannequins, organizations, and configured automated agent accounts,
sorts contributors alphabetically by handle (case-insensitive), and updates:
  - site/assets/contributors.json
  - README.md (between <!-- contributors:start --> and <!-- contributors:end -->)
  - README_EN.md (between <!-- contributors:start --> and <!-- contributors:end -->)
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "site" / "assets" / "contributors.json"
README_PATHS = (ROOT / "README.md", ROOT / "README_EN.md")

DEFAULT_REPO = "lean-cn-law/lean-cn-law"
DEFAULT_EXCLUDE = (
    "claude",
    "codex",
    "copilot",
    "cursoragent",
    "dependabot",
    "github-actions",
    "renovate",
    "web-flow",
)
START_MARKER = "<!-- contributors:start -->"
END_MARKER = "<!-- contributors:end -->"
AVATAR_SIZE = 52
LINK_NEXT_RE = re.compile(r'<([^>]+)>;\s*rel="next"')
COAUTHOR_RE = re.compile(r"(?im)^[ \t]*Co-authored-by:[ \t]*(?P<name>[^<\r\n]*?)[ \t]*<(?P<email>[^>\s]+)>[ \t]*$")
NOREPLY_GITHUB_RE = re.compile(
    r"^(?:(?P<uid>\d+)\+)?(?P<login>[a-z0-9](?:[a-z0-9-]{0,37}[a-z0-9])?(?:\[bot\])?)@users\.noreply\.github\.com$",
    re.IGNORECASE,
)
AT_HANDLE_RE = re.compile(r"^@([A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)$")

PR_ACTOR = """
fragment ActorFields on Actor {
  __typename login avatarUrl url
  ... on User { databaseId }
}
"""

PR_COMMIT = """
fragment CommitFields on Commit {
  id
  committer { user { ...ActorFields } }
  authors(first: 5) {
    pageInfo { hasNextPage endCursor }
    nodes { user { ...ActorFields } }
  }
}
"""

PR_QUERY = """
query($owner: String!, $name: String!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    pullRequests(first: 100, after: $cursor) {
      pageInfo { hasNextPage endCursor }
      nodes {
        id
        author { ...ActorFields }
        reviews(first: 100) {
          pageInfo { hasNextPage endCursor }
          nodes { author { ...ActorFields } }
        }
        commits(first: 10) {
          pageInfo { hasNextPage endCursor }
          nodes { commit { ...CommitFields } }
        }
      }
    }
  }
}
""" + PR_ACTOR + PR_COMMIT

PR_REVIEWS_MORE_QUERY = """
query($id: ID!, $cursor: String!) {
  node(id: $id) {
    ... on PullRequest {
      reviews(first: 100, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes { author { ...ActorFields } }
      }
    }
  }
}
""" + PR_ACTOR

PR_COMMITS_MORE_QUERY = """
query($id: ID!, $cursor: String!) {
  node(id: $id) {
    ... on PullRequest {
      commits(first: 100, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes { commit { ...CommitFields } }
      }
    }
  }
}
""" + PR_ACTOR + PR_COMMIT

COMMIT_AUTHORS_MORE_QUERY = """
query($id: ID!, $cursor: String!) {
  node(id: $id) {
    ... on Commit {
      authors(first: 100, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes { user { ...ActorFields } }
      }
    }
  }
}
""" + PR_ACTOR

DISCUSSIONS_QUERY = """
query($owner: String!, $name: String!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    hasDiscussionsEnabled
    discussions(first: 50, after: $cursor) {
      pageInfo { hasNextPage endCursor }
      nodes {
        number
        author {
          __typename
          login
          avatarUrl
          url
          ... on User { databaseId }
        }
        comments(first: 50) {
          pageInfo { hasNextPage endCursor }
          nodes {
            id
            author {
              __typename
              login
              avatarUrl
              url
              ... on User { databaseId }
            }
            replies(first: 50) {
              pageInfo { hasNextPage endCursor }
              nodes {
                author {
                  __typename
                  login
                  avatarUrl
                  url
                  ... on User { databaseId }
                }
              }
            }
          }
        }
      }
    }
  }
}
"""

DISCUSSION_COMMENTS_MORE_QUERY = """
query($owner: String!, $name: String!, $number: Int!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    discussion(number: $number) {
      comments(first: 50, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes {
          id
          author {
            __typename
            login
            avatarUrl
            url
            ... on User { databaseId }
          }
          replies(first: 50) {
            pageInfo { hasNextPage endCursor }
            nodes {
              author {
                __typename
                login
                avatarUrl
                url
                ... on User { databaseId }
              }
            }
          }
        }
      }
    }
  }
}
"""

DISCUSSION_REPLIES_MORE_QUERY = """
query($id: ID!, $cursor: String) {
  node(id: $id) {
    ... on DiscussionComment {
      replies(first: 50, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes {
          author {
            __typename
            login
            avatarUrl
            url
            ... on User { databaseId }
          }
        }
      }
    }
  }
}
"""


def is_excluded_user(user: dict[str, Any] | None, exclude_set: set[str]) -> bool:
    if not isinstance(user, dict):
        return True
    login = str(user.get("login") or "").strip()
    if not login:
        return True
    user_type = str(user.get("type") or "").strip()
    lower = login.lower()
    if user_type in {"Bot", "Mannequin", "Organization"} or lower.endswith("[bot]"):
        return True
    if lower in exclude_set:
        return True
    return False


def normalize_contributor(user: dict[str, Any]) -> dict[str, Any]:
    login = str(user["login"]).strip()
    uid = user.get("id")
    avatar_url = str(user.get("avatar_url") or "").strip()
    if not avatar_url and uid is not None:
        avatar_url = f"https://avatars.githubusercontent.com/u/{uid}?v=4"
    elif not avatar_url:
        avatar_url = f"https://github.com/{login}.png"
    html_url = str(user.get("html_url") or f"https://github.com/{login}").strip()
    record: dict[str, Any] = {
        "login": login,
        "avatar_url": avatar_url,
        "html_url": html_url,
    }
    if uid is not None:
        record["id"] = int(uid)
    return record


def _record_quality(rec: dict[str, Any]) -> tuple[int, int]:
    has_id = 1 if "id" in rec else 0
    has_cdn_avatar = 1 if "avatars.githubusercontent.com" in str(rec.get("avatar_url", "")) else 0
    return (has_id, has_cdn_avatar)


def merge_and_sort_contributors(
    users: list[dict[str, Any] | None],
    exclude: list[str] | set[str] | tuple[str, ...],
) -> list[dict[str, Any]]:
    exclude_set = {x.strip().lower() for x in exclude if str(x).strip()}
    by_lower: dict[str, dict[str, Any]] = {}
    for user in users:
        if is_excluded_user(user, exclude_set):
            continue
        assert isinstance(user, dict)
        rec = normalize_contributor(user)
        key = rec["login"].lower()
        existing = by_lower.get(key)
        if existing is None or _record_quality(rec) > _record_quality(existing):
            by_lower[key] = rec
    return sorted(by_lower.values(), key=lambda c: (c["login"].lower(), c["login"]))


def render_avatar_url(base_url: str, size: int) -> str:
    sep = "&" if "?" in base_url else "?"
    return f"{base_url}{sep}s={size}"


def _readme_lang(path: Path) -> str:
    return "en" if path.stem.endswith("_EN") else "zh"


def render_readme_table(
    contributors: list[dict[str, Any]],
    *,
    lang: str = "zh",
    avatar_size: int = AVATAR_SIZE,
) -> str:
    if not contributors:
        return "<!-- no contributors found -->"
    avatar_lines = ["<p>"]
    directory_links: list[str] = []
    for c in contributors:
        login = c["login"]
        href = html.escape(c["html_url"], quote=True)
        img = html.escape(render_avatar_url(c["avatar_url"], 96), quote=True)
        handle_attr = html.escape(f"@{login}", quote=True)
        handle_text = html.escape(f"@{login}")
        avatar_lines.append(
            f'  <a href="{href}" title="{handle_attr}">'
            f'<img src="{img}" width="{avatar_size}" height="{avatar_size}" alt="{handle_attr}" /></a>'
        )
        directory_links.append(f'<a href="{href}">{handle_text}</a>')
    avatar_lines.append("</p>")
    count = len(contributors)
    summary = (
        f"Browse all {count} contributors alphabetically"
        if lang == "en"
        else f"按字母查看全部 {count} 位贡献者名单"
    )
    lines = [
        *avatar_lines,
        "<details>",
        f"  <summary>{summary}</summary>",
        "  <p>" + " · ".join(directory_links) + "</p>",
        "</details>",
    ]
    return "\n".join(lines)


def replace_marked_block(content: str, rendered_block: str) -> str:
    start_idx = content.find(START_MARKER)
    end_idx = content.find(END_MARKER)
    if start_idx == -1 or end_idx == -1 or end_idx < start_idx:
        raise ValueError(
            f"Missing or malformed {START_MARKER} ... {END_MARKER} markers"
        )
    before = content[: start_idx + len(START_MARKER)]
    after = content[end_idx:]
    return f"{before}\n{rendered_block}\n{after}"


def resolve_github_token() -> str | None:
    for env_key in ("GITHUB_TOKEN", "GH_TOKEN"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return val
    try:
        out = subprocess.check_output(
            ["gh", "auth", "token"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=10,
        ).strip()
        return out or None
    except (OSError, subprocess.SubprocessError):
        return None


def _api_headers(token: str | None) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "lean-cn-law-sync-contributors",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def fetch_paginated_api(url: str, token: str | None) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    next_url: str | None = url
    headers = _api_headers(token)

    while next_url:
        req = urllib.request.Request(next_url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read().decode("utf-8")
                link_header = resp.headers.get("Link", "")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(
                f"GitHub API request failed ({exc.code}) for {next_url}: {body}"
            ) from exc
        payload = json.loads(raw)
        if not isinstance(payload, list):
            raise RuntimeError(f"Expected JSON list from {next_url}")
        items.extend(payload)
        match = LINK_NEXT_RE.search(link_header)
        next_url = match.group(1) if match else None
    return items


def fetch_user_profile(login: str, token: str | None) -> dict[str, Any] | None:
    url = f"https://api.github.com/users/{login}"
    req = urllib.request.Request(url, headers=_api_headers(token))
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            return payload if isinstance(payload, dict) else None
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub user lookup failed ({exc.code}) for {login}: {body}") from exc


def fetch_graphql(
    query: str,
    variables: dict[str, Any],
    token: str,
) -> dict[str, Any]:
    headers = _api_headers(token)
    headers["Content-Type"] = "application/json"
    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request("https://api.github.com/graphql", data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub GraphQL request failed ({exc.code}): {err_body}") from exc
    if not isinstance(payload, dict):
        raise RuntimeError("Expected JSON object from GitHub GraphQL API")
    if payload.get("errors"):
        raise RuntimeError(f"GitHub GraphQL errors: {payload['errors']}")
    data = payload.get("data")
    if not isinstance(data, dict):
        raise RuntimeError("Missing 'data' field in GitHub GraphQL response")
    return data


def graphql_actor_to_user(actor: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(actor, dict):
        return None
    login = str(actor.get("login") or "").strip()
    if not login:
        return None
    user: dict[str, Any] = {
        "login": login,
        "type": str(actor.get("__typename") or "User"),
        "avatar_url": str(actor.get("avatarUrl") or "").strip(),
        "html_url": str(actor.get("url") or f"https://github.com/{login}").strip(),
    }
    db_id = actor.get("databaseId")
    if db_id is not None:
        user["id"] = int(db_id)
    return user


def parse_coauthored_by_trailers(
    message: str,
    email_to_user: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Extract GitHub contributor records from `Co-authored-by:` commit trailers."""
    found: list[dict[str, Any]] = []
    if not message:
        return found
    message = message.replace("\r\n", "\n").replace("\r", "\n")
    for match in COAUTHOR_RE.finditer(message):
        name = match.group("name").strip()
        email_raw = match.group("email").strip()
        email_lower = email_raw.lower()
        noreply = NOREPLY_GITHUB_RE.fullmatch(email_raw)
        if noreply:
            login = noreply.group("login")
            uid_str = noreply.group("uid")
            rec: dict[str, Any] = {
                "login": login,
                "type": "Bot" if login.lower().endswith("[bot]") else "User",
                "html_url": f"https://github.com/{login}",
            }
            if uid_str is not None:
                uid = int(uid_str)
                rec["id"] = uid
                rec["avatar_url"] = f"https://avatars.githubusercontent.com/u/{uid}?v=4"
            found.append(rec)
            continue
        if email_to_user and email_lower in email_to_user:
            found.append(email_to_user[email_lower])
            continue
        at_match = AT_HANDLE_RE.fullmatch(name)
        if at_match:
            login = at_match.group(1)
            found.append(
                {
                    "login": login,
                    "type": "User",
                    "html_url": f"https://github.com/{login}",
                }
            )
    return found


def _connection_nodes(
    node: dict[str, Any], field: str, query: str, token: str,
) -> Iterator[dict[str, Any]]:
    """Read the embedded first page and fetch only overflow pages by node ID."""
    page = node[field]
    while True:
        yield from page["nodes"]
        info = page["pageInfo"]
        if not info["hasNextPage"]:
            return
        variables = {"id": node["id"], "cursor": info["endCursor"]}
        page = fetch_graphql(query, variables, token)["node"][field]


def fetch_pr_users_graphql(repo: str, token: str) -> list[dict[str, Any]]:
    """Batch all PR states, including commits absent from main after squash or closure."""
    owner, name = repo.split("/", 1)
    collected: list[dict[str, Any]] = []
    cursor: str | None = None

    def add(actor: dict[str, Any] | None) -> None:
        user = graphql_actor_to_user(actor)
        if user:
            collected.append(user)

    while True:
        data = fetch_graphql(PR_QUERY, {"owner": owner, "name": name, "cursor": cursor}, token)
        prs = data["repository"]["pullRequests"]
        for pr in prs["nodes"]:
            add(pr.get("author"))
            for review in _connection_nodes(pr, "reviews", PR_REVIEWS_MORE_QUERY, token):
                add(review.get("author"))
            for entry in _connection_nodes(pr, "commits", PR_COMMITS_MORE_QUERY, token):
                commit = entry["commit"]
                add((commit.get("committer") or {}).get("user"))
                for author in _connection_nodes(commit, "authors", COMMIT_AUTHORS_MORE_QUERY, token):
                    add(author.get("user"))
        if not prs["pageInfo"]["hasNextPage"]:
            return collected
        cursor = prs["pageInfo"]["endCursor"]


def _collect_discussion_comment_node(
    comment: dict[str, Any] | None,
    token: str,
    collected: list[dict[str, Any]],
) -> None:
    if not isinstance(comment, dict):
        return
    c_user = graphql_actor_to_user(comment.get("author"))
    if c_user:
        collected.append(c_user)

    replies = comment.get("replies") or {}
    for reply in replies.get("nodes") or []:
        r_user = graphql_actor_to_user((reply or {}).get("author"))
        if r_user:
            collected.append(r_user)

    rep_page = replies.get("pageInfo") or {}
    rep_cursor = rep_page.get("endCursor") if rep_page.get("hasNextPage") else None
    comment_id = comment.get("id")
    while rep_cursor and comment_id:
        more = fetch_graphql(
            DISCUSSION_REPLIES_MORE_QUERY,
            {"id": comment_id, "cursor": rep_cursor},
            token,
        )
        more_replies = (more.get("node") or {}).get("replies") or {}
        for reply in more_replies.get("nodes") or []:
            r_user = graphql_actor_to_user((reply or {}).get("author"))
            if r_user:
                collected.append(r_user)
        rp = more_replies.get("pageInfo") or {}
        rep_cursor = rp.get("endCursor") if rp.get("hasNextPage") else None


def fetch_discussion_users_graphql(repo: str, token: str) -> list[dict[str, Any]]:
    """Collect GitHub Discussions authors, comment authors, and nested reply authors via GraphQL."""
    owner, name = repo.split("/", 1)
    collected: list[dict[str, Any]] = []
    cursor: str | None = None

    while True:
        data = fetch_graphql(
            DISCUSSIONS_QUERY,
            {"owner": owner, "name": name, "cursor": cursor},
            token,
        )
        repo_data = data.get("repository") or {}
        if not repo_data.get("hasDiscussionsEnabled", True):
            return collected
        discussions = repo_data.get("discussions") or {}
        for disc in discussions.get("nodes") or []:
            if not isinstance(disc, dict):
                continue
            d_user = graphql_actor_to_user(disc.get("author"))
            if d_user:
                collected.append(d_user)
            comments = disc.get("comments") or {}
            for comment in comments.get("nodes") or []:
                _collect_discussion_comment_node(comment, token, collected)

            c_page = comments.get("pageInfo") or {}
            c_cursor = c_page.get("endCursor") if c_page.get("hasNextPage") else None
            while c_cursor:
                more = fetch_graphql(
                    DISCUSSION_COMMENTS_MORE_QUERY,
                    {"owner": owner, "name": name, "number": int(disc["number"]), "cursor": c_cursor},
                    token,
                )
                more_comments = ((more.get("repository") or {}).get("discussion") or {}).get("comments") or {}
                for comment in more_comments.get("nodes") or []:
                    _collect_discussion_comment_node(comment, token, collected)
                cp = more_comments.get("pageInfo") or {}
                c_cursor = cp.get("endCursor") if cp.get("hasNextPage") else None

        page_info = discussions.get("pageInfo") or {}
        if not page_info.get("hasNextPage"):
            break
        cursor = page_info.get("endCursor")

    return collected


def fetch_project_users() -> list[dict[str, Any]]:
    """Use the public feed only, even when the local account can read private cards."""
    url = "https://api.github.com/orgs/lean-cn-law/projectsV2/1/items?per_page=100"
    users = []
    for item in fetch_paginated_api(url, None):
        content = item.get("content")
        if not content:
            continue
        if item.get("content_type") == "DraftIssue":
            users.append(content.get("user"))
        elif not str(content.get("html_url", "")).startswith(f"https://github.com/{DEFAULT_REPO}/"):
            continue
        users.append(item.get("creator"))
    return [user for user in users if isinstance(user, dict)]


def fetch_all_github_users(repo: str, token: str) -> list[dict[str, Any]]:
    """Collect all human contribution forms equally across commits, PRs, reviews, issues, comments, and Discussions."""
    api_base = f"https://api.github.com/repos/{repo}"
    collected: list[dict[str, Any]] = []

    # 1. Repository contributors summary
    for item in fetch_paginated_api(f"{api_base}/contributors?per_page=100", token):
        collected.append(item)

    # 2. Full commits feed (authors, committers, and Co-authored-by trailers)
    commits = fetch_paginated_api(f"{api_base}/commits?per_page=100", token)
    email_to_user: dict[str, dict[str, Any]] = {}
    for rec in commits:
        commit_meta = rec.get("commit") if isinstance(rec.get("commit"), dict) else {}
        for role in ("author", "committer"):
            gh_user = rec.get(role)
            if isinstance(gh_user, dict):
                collected.append(gh_user)
                meta_actor = commit_meta.get(role) if isinstance(commit_meta.get(role), dict) else {}
                email = str(meta_actor.get("email") or "").strip().lower()
                if email:
                    email_to_user.setdefault(email, gh_user)
    trailers = []
    for rec in commits:
        commit_meta = rec.get("commit") if isinstance(rec.get("commit"), dict) else {}
        message = str(commit_meta.get("message") or "")
        trailers.extend(parse_coauthored_by_trailers(message, email_to_user))

    # 3. PR authors, reviewers and commit participants
    collected.extend(fetch_pr_users_graphql(repo, token))

    # 4. Issues, issue/PR conversation comments, inline reviews and commit comments
    endpoints = (
        "issues?state=all&per_page=100",
        "issues/comments?per_page=100",
        "pulls/comments?per_page=100",
        "comments?per_page=100",
    )
    for endpoint in endpoints:
        for record in fetch_paginated_api(f"{api_base}/{endpoint}", token):
            user = record.get("user")
            if isinstance(user, dict):
                collected.append(user)

    # 5. GitHub Discussions and the public organization board
    collected.extend(fetch_discussion_users_graphql(repo, token))
    if repo.lower() == DEFAULT_REPO:
        try:
            collected.extend(fetch_project_users())
        except (OSError, RuntimeError, ValueError):
            print("Warning: public Project #1 unavailable. Retaining previous credits.", file=sys.stderr)

    # 6. A trailer is user-supplied text. Prefer the current GitHub account for
    # an ID even if a historical email still contains its pre-rename handle.
    github_ids = {u["id"] for u in collected if u.get("id") is not None}
    known_logins = {u["login"].lower() for u in collected if u.get("login")}
    profiles = {}
    for trailer in trailers:
        uid = trailer.get("id")
        if uid in github_ids or is_excluded_user(trailer, set()):
            continue
        login = trailer["login"]
        key = login.lower()
        if key in known_logins:
            continue
        if key not in profiles:
            profiles[key] = fetch_user_profile(login, token)
        profile = profiles[key]
        # Never let an invented numeric prefix replace another person's credit.
        if not profile or (uid is not None and uid != profile.get("id")):
            continue
        if profile["id"] not in github_ids:
            collected.append(profile)
            github_ids.add(profile["id"])
        known_logins.add(key)

    return collected


def load_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {
            "repo": DEFAULT_REPO,
            "exclude": list(DEFAULT_EXCLUDE),
            "contributors": [],
        }
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def build_payload(
    repo: str,
    exclude: list[str],
    contributors: list[dict[str, Any]],
) -> dict[str, Any]:
    clean_exclude = sorted({x.strip().lower() for x in exclude if str(x).strip()})
    return {
        "repo": repo,
        "exclude": clean_exclude,
        "contributors": contributors,
    }


def write_lf(path: Path, text: str) -> bool:
    normalized = text.replace("\r\n", "\n")
    old = path.read_text(encoding="utf-8") if path.exists() else None
    if old == normalized:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(normalized)
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Sync contributors.json and README contributor tables."
    )
    parser.add_argument(
        "--from-json",
        action="store_true",
        help="Offline mode: render README tables from existing site/assets/contributors.json.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Offline sync check: verify contributors.json and README tables match without writing.",
    )
    parser.add_argument(
        "--repo",
        default=None,
        help="Override GitHub owner/repo (defaults to repo in contributors.json).",
    )
    args = parser.parse_args(argv)

    cfg = load_config(DATA_PATH)
    repo = args.repo or str(cfg.get("repo") or DEFAULT_REPO)
    exclude = list(cfg.get("exclude") or DEFAULT_EXCLUDE)

    if args.from_json or args.check:
        raw_contributors = cfg.get("contributors")
        if not isinstance(raw_contributors, list):
            raise ValueError(f"{DATA_PATH} must contain a 'contributors' list")
        contributors = merge_and_sort_contributors(raw_contributors, exclude)
    else:
        # Always merge built-in bot/agent exclusions during live sync so newly
        # added DEFAULT_EXCLUDE entries take effect automatically without hand-editing
        # site/assets/contributors.json in topic PRs.
        exclude = sorted({*DEFAULT_EXCLUDE, *exclude})
        token = resolve_github_token()
        if not token:
            parser.error(
                "Live sync needs GitHub authentication for PRs and Discussions. "
                "Use gh auth login, GITHUB_TOKEN or GH_TOKEN. For offline use, pass --check or --from-json."
            )
        raw_users = fetch_all_github_users(repo, token)
        if repo.lower() == str(cfg.get("repo", "")).lower():
            # A removed card or unavailable source must not erase past contributions.
            # Prefer current logins for renamed accounts and keep respecting exclusions.
            current_ids = {u["id"] for u in raw_users if u.get("id") is not None}
            raw_users.extend(u for u in cfg["contributors"] if u.get("id") not in current_ids)
        contributors = merge_and_sort_contributors(raw_users, exclude)

    payload = build_payload(repo, exclude, contributors)
    expected_json = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"

    if args.check:
        mismatches: list[str] = []
        actual_json = (
            DATA_PATH.read_text(encoding="utf-8").replace("\r\n", "\n")
            if DATA_PATH.exists()
            else ""
        )
        if actual_json != expected_json:
            mismatches.append(str(DATA_PATH.relative_to(ROOT)))
        for readme in README_PATHS:
            actual_md = readme.read_text(encoding="utf-8").replace("\r\n", "\n")
            rendered_wall = render_readme_table(contributors, lang=_readme_lang(readme))
            expected_md = replace_marked_block(actual_md, rendered_wall)
            if actual_md != expected_md:
                mismatches.append(str(readme.relative_to(ROOT)))
        if mismatches:
            print(
                "Contributor wall out of sync in: " + ", ".join(mismatches),
                file=sys.stderr,
            )
            return 1
        print(
            f"Contributor wall sync check passed ({len(contributors)} contributors)."
        )
        return 0

    changed_files: list[str] = []
    if write_lf(DATA_PATH, expected_json):
        changed_files.append(str(DATA_PATH.relative_to(ROOT)))
    for readme in README_PATHS:
        actual_md = readme.read_text(encoding="utf-8").replace("\r\n", "\n")
        rendered_wall = render_readme_table(contributors, lang=_readme_lang(readme))
        updated_md = replace_marked_block(actual_md, rendered_wall)
        if write_lf(readme, updated_md):
            changed_files.append(str(readme.relative_to(ROOT)))

    if changed_files:
        print(
            f"Synced {len(contributors)} contributors; updated: {', '.join(changed_files)}"
        )
    else:
        print(f"Contributors already up to date ({len(contributors)} contributors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
