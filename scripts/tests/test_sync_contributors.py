#!/usr/bin/env python3
"""Unit tests for scripts/sync_contributors.py."""

from __future__ import annotations

import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import sync_contributors as sc  # noqa: E402


class SyncContributorsTests(unittest.TestCase):
    def test_coauthors_are_independent_of_line_endings(self) -> None:
        lines = [
            "feat: sample",
            "",
            "Co-authored-by: Alice <101+Alice@users.noreply.github.com>",
            "Co-authored-by: Bob <Bob@users.noreply.github.com>",
            "",
        ]
        for sep in ("\n", "\r\n", "\r"):
            with self.subTest(sep=sep):
                authors = sc.parse_coauthored_by_trailers(sep.join(lines))
                self.assertEqual([a["login"] for a in authors], ["Alice", "Bob"])

    def test_rest_sources_including_coauthors_and_commit_comments(self) -> None:
        api = "https://api.github.com/repos/example/law"
        pages = {
            f"{api}/contributors?per_page=100": [{"login": "Committer", "id": 1}],
            f"{api}/commits?per_page=100": [
                {
                    "author": {"login": "CommitAuthor", "id": 2},
                    "committer": {"login": "web-flow", "id": 19864447},
                    "commit": {
                        "author": {"email": "commitauthor@example.org"},
                        "committer": {"email": "noreply@github.com"},
                        "message": (
                            "feat: sample\n\n"
                            "Co-authored-by: Alice <101+CoAuthorId@users.noreply.github.com>\n"
                            "Co-authored-by: Bob <CoAuthorPlain@users.noreply.github.com>\n"
                            "Co-authored-by: @AtHandleAuthor <someone@example.org>\n"
                            "Co-authored-by: KnownEmail <commitauthor@example.org>\n"
                            "Co-authored-by: Claude <noreply@anthropic.com>\n"
                            "Co-authored-by: Devin <158243242+devin-ai-integration[bot]@users.noreply.github.com>\n"
                        ),
                    },
                },
            ],
            f"{api}/comments?per_page=100": [
                {"user": {"login": "CommitCommenter", "id": 4}, "body": "@mentions are not authors"},
                {"user": {"login": "review-bot[bot]", "type": "Bot"}},
            ],
            f"{api}/issues?state=all&per_page=100": [{"user": {"login": "IssueAuthor", "id": 5}}],
            f"{api}/issues/comments?per_page=100": [
                {"user": {"login": "DiscussionReader", "id": 6}, "body": "@mentions are not authors"},
                {"user": {"login": "Automation", "type": "Bot"}},
                {"user": None},
            ],
            f"{api}/pulls/comments?per_page=100": [
                {"user": {"login": "CodeReviewer", "id": 7}},
                {"user": {"login": "discussionreader"}},
                {"user": {"login": "codex"}},
            ],
        }
        with (
            patch.object(sc, "fetch_paginated_api", side_effect=lambda url, token: pages[url]),
            patch.object(sc, "fetch_pr_users_graphql", return_value=[]),
            patch.object(sc, "fetch_discussion_users_graphql", return_value=[]),
            patch.object(sc, "fetch_user_profile", side_effect=lambda login, token: {
                "login": login, "id": {"CoAuthorId": 101, "CoAuthorPlain": 102, "AtHandleAuthor": 103}[login]
            }),
        ):
            users = sc.fetch_all_github_users("example/law", "token")
        people = sc.merge_and_sort_contributors(users, sc.DEFAULT_EXCLUDE)
        self.assertEqual(
            [p["login"] for p in people],
            [
                "AtHandleAuthor",
                "CoAuthorId",
                "CoAuthorPlain",
                "CodeReviewer",
                "CommitAuthor",
                "CommitCommenter",
                "Committer",
                "DiscussionReader",
                "IssueAuthor",
            ],
        )
        by_login = {p["login"]: p for p in people}
        self.assertEqual(by_login["CoAuthorId"]["id"], 101)
        self.assertIn("avatars.githubusercontent.com/u/101", by_login["CoAuthorId"]["avatar_url"])
        self.assertEqual(by_login["DiscussionReader"]["id"], 6)

    def test_current_identity_wins_over_renamed_or_forged_trailers_in_same_sync(self) -> None:
        message = (
            "Co-authored-by: Old Name <56+OldName@users.noreply.github.com>\n"
            "Co-authored-by: Forged <56+Imposter@users.noreply.github.com>\n"
            "Co-authored-by: Wrong ID <999+NewName@users.noreply.github.com>\n"
            "Co-authored-by: Wrong prefix <99+Mismatch@users.noreply.github.com>\n"
        )

        def rest(url: str, token: str) -> list:
            return [{"commit": {"message": message}}] if "/commits?" in url else []

        with (
            patch.object(sc, "fetch_paginated_api", side_effect=rest),
            patch.object(sc, "fetch_pr_users_graphql", return_value=[{"login": "NewName", "id": 56}]),
            patch.object(sc, "fetch_discussion_users_graphql", return_value=[]),
            patch.object(sc, "fetch_user_profile", return_value={"login": "Mismatch", "id": 100}) as lookup,
        ):
            users = sc.fetch_all_github_users("example/law", "token")
        lookup.assert_called_once_with("Mismatch", "token")
        self.assertEqual(users, [{"login": "NewName", "id": 56}])
        self.assertEqual(sc.merge_and_sort_contributors(users, ["newname"]), [])

    def test_authenticated_graphql_reviews_discussions_and_profile_hydration(self) -> None:
        api = "https://api.github.com/repos/example/law"
        rest_pages = {
            f"{api}/contributors?per_page=100": [{"login": "Committer", "id": 1}],
            f"{api}/commits?per_page=100": [
                {
                    "author": {"login": "Committer", "id": 1},
                    "committer": {"login": "web-flow", "id": 19864447},
                    "commit": {
                        "message": "fix: edge case\n\nCo-authored-by: Carol <carolhandle@users.noreply.github.com>\n",
                    },
                }
            ],
            f"{api}/comments?per_page=100": [],
            f"{api}/issues?state=all&per_page=100": [{"user": {"login": "IssueAuthor", "id": 3}}],
            f"{api}/issues/comments?per_page=100": [{"user": {"login": "IssueCommenter", "id": 4}}],
            f"{api}/pulls/comments?per_page=100": [{"user": {"login": "InlineReviewer", "id": 5}}],
        }

        def fake_graphql(query: str, variables: dict, token: str) -> dict:
            self.assertEqual(token, "tok-123")

            def page(nodes: list, next_cursor: str | None = None) -> dict:
                return {"pageInfo": {"hasNextPage": bool(next_cursor), "endCursor": next_cursor}, "nodes": nodes}

            if query == sc.PR_QUERY:
                if variables["cursor"] is None:
                    pr = {
                        "id": "PR7",
                        "author": {"login": "PrAuthor", "databaseId": 2},
                        "reviews": page([{"author": {"login": "GraphQLReviewer1", "databaseId": 11}}], "rev-p1"),
                        "commits": page([{"commit": {
                            "id": "C1",
                            "committer": {"user": {"login": "PrCommitter", "databaseId": 31}},
                            "authors": page([{"user": {"login": "PrCommitAuthor", "databaseId": 32}}], "authors-p1"),
                        }}], "commits-p1"),
                    }
                    return {"repository": {"pullRequests": page([pr], "pr-p1")}}
                self.assertEqual(variables["cursor"], "pr-p1")
                pr = {
                    "id": "PR8", "author": None, "commits": page([]),
                    "reviews": page([{"author": {"__typename": "Bot", "login": "ci-bot"}}]),
                }
                return {"repository": {"pullRequests": page([pr])}}
            if query == sc.PR_REVIEWS_MORE_QUERY:
                self.assertEqual(variables, {"id": "PR7", "cursor": "rev-p1"})
                return {"node": {"reviews": page([{"author": {"login": "GraphQLReviewer2", "databaseId": 12}}])}}
            if query == sc.PR_COMMITS_MORE_QUERY:
                self.assertEqual(variables, {"id": "PR7", "cursor": "commits-p1"})
                commit = {
                    "id": "C2", "committer": None,
                    "authors": page([{"user": None}, {"user": {"login": "PrOverflow", "databaseId": 33}}]),
                }
                return {"node": {"commits": page([{"commit": commit}])}}
            if query == sc.COMMIT_AUTHORS_MORE_QUERY:
                self.assertEqual(variables, {"id": "C1", "cursor": "authors-p1"})
                return {"node": {"authors": page([{"user": {"login": "PrCoAuthor", "databaseId": 34}}])}}
            if query == sc.DISCUSSIONS_QUERY:
                return {
                    "repository": {
                        "hasDiscussionsEnabled": True,
                        "discussions": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "number": 100,
                                    "author": {
                                        "__typename": "User",
                                        "login": "DiscussionAuthor",
                                        "databaseId": 20,
                                        "avatarUrl": "https://avatars.githubusercontent.com/u/20?v=4",
                                        "url": "https://github.com/DiscussionAuthor",
                                    },
                                    "comments": {
                                        "pageInfo": {"hasNextPage": True, "endCursor": "dc-p1"},
                                        "nodes": [
                                            {
                                                "id": "DC_1",
                                                "author": {
                                                    "__typename": "User",
                                                    "login": "DiscussionCommenter1",
                                                    "databaseId": 21,
                                                    "avatarUrl": "https://avatars.githubusercontent.com/u/21?v=4",
                                                    "url": "https://github.com/DiscussionCommenter1",
                                                },
                                                "replies": {
                                                    "pageInfo": {"hasNextPage": True, "endCursor": "dr-p1"},
                                                    "nodes": [
                                                        {
                                                            "author": {
                                                                "__typename": "User",
                                                                "login": "DiscussionReplier1",
                                                                "databaseId": 22,
                                                                "avatarUrl": "https://avatars.githubusercontent.com/u/22?v=4",
                                                                "url": "https://github.com/DiscussionReplier1",
                                                            }
                                                        }
                                                    ],
                                                },
                                            }
                                        ],
                                    },
                                }
                            ],
                        },
                    }
                }
            if query == sc.DISCUSSION_COMMENTS_MORE_QUERY:
                self.assertEqual(variables["number"], 100)
                return {
                    "repository": {
                        "discussion": {
                            "comments": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    {
                                        "id": "DC_2",
                                        "author": {
                                            "__typename": "User",
                                            "login": "DiscussionCommenter2",
                                            "databaseId": 23,
                                            "avatarUrl": "https://avatars.githubusercontent.com/u/23?v=4",
                                            "url": "https://github.com/DiscussionCommenter2",
                                        },
                                        "replies": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []},
                                    },
                                    {
                                        "id": "DC_3",
                                        "author": {"__typename": "Mannequin", "login": "ghost-import"},
                                        "replies": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []},
                                    },
                                ],
                            }
                        }
                    }
                }
            if query == sc.DISCUSSION_REPLIES_MORE_QUERY:
                self.assertEqual(variables["id"], "DC_1")
                return {
                    "node": {
                        "replies": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {
                                    "author": {
                                        "__typename": "User",
                                        "login": "DiscussionReplier2",
                                        "databaseId": 24,
                                        "avatarUrl": "https://avatars.githubusercontent.com/u/24?v=4",
                                        "url": "https://github.com/DiscussionReplier2",
                                    }
                                }
                            ],
                        }
                    }
                }
            raise AssertionError(f"Unexpected GraphQL query: {query[:40]}")

        def fake_profile(login: str, token: str | None) -> dict | None:
            self.assertEqual(login, "carolhandle")
            return {
                "login": "CarolHandle",
                "id": 99,
                "type": "User",
                "avatar_url": "https://avatars.githubusercontent.com/u/99?v=4",
                "html_url": "https://github.com/CarolHandle",
            }

        with (
            patch.object(sc, "fetch_paginated_api", side_effect=lambda url, token: rest_pages[url]),
            patch.object(sc, "fetch_graphql", side_effect=fake_graphql),
            patch.object(sc, "fetch_user_profile", side_effect=fake_profile),
        ):
            users = sc.fetch_all_github_users("example/law", "tok-123")

        people = sc.merge_and_sort_contributors(users, sc.DEFAULT_EXCLUDE)
        self.assertEqual(
            [p["login"] for p in people],
            [
                "CarolHandle",
                "Committer",
                "DiscussionAuthor",
                "DiscussionCommenter1",
                "DiscussionCommenter2",
                "DiscussionReplier1",
                "DiscussionReplier2",
                "GraphQLReviewer1",
                "GraphQLReviewer2",
                "InlineReviewer",
                "IssueAuthor",
                "IssueCommenter",
                "PrAuthor",
                "PrCoAuthor",
                "PrCommitAuthor",
                "PrCommitter",
                "PrOverflow",
            ],
        )
        carol = next(p for p in people if p["login"] == "CarolHandle")
        self.assertEqual(carol["id"], 99)

    def test_public_project_credits_card_creators_and_draft_authors(self) -> None:
        items = [
            {"content_type": "DraftIssue", "creator": {"login": "CardCreator"},
             "content": {"user": {"login": "DraftAuthor"}, "assignees": [{"login": "Assigned"}]}},
            {"content_type": "Issue", "creator": {"login": "Coordinator"},
             "content": {"html_url": f"https://github.com/{sc.DEFAULT_REPO}/issues/123"}},
            {"content_type": "Issue", "creator": {"login": "Unrelated"},
             "content": {"html_url": "https://github.com/example/other/issues/123"}},
            {"content_type": "Redacted", "creator": {"login": "Hidden"}, "content": None},
        ]
        with patch.object(sc, "fetch_paginated_api", return_value=items) as api:
            users = sc.fetch_project_users()
        api.assert_called_once_with("https://api.github.com/orgs/lean-cn-law/projectsV2/1/items?per_page=100", None)
        self.assertEqual([u["login"] for u in users], ["DraftAuthor", "CardCreator", "Coordinator"])

    def test_live_sync_preserves_history_on_project_failure_but_respects_renames_and_exclusions(self) -> None:
        cfg = sc.build_payload(sc.DEFAULT_REPO, ["excluded"], [
            {"login": "Historical", "id": 1},
            {"login": "Old", "id": 2},
            {"login": "Excluded", "id": 3},
            {"login": "cursoragent", "id": 4},
        ])
        with (
            patch.object(sc, "load_config", return_value=cfg),
            patch.object(sc, "resolve_github_token", return_value="token"),
            patch.object(sc, "fetch_paginated_api", return_value=[]),
            patch.object(sc, "fetch_pr_users_graphql", return_value=[{"login": "New", "id": 2}]),
            patch.object(sc, "fetch_discussion_users_graphql", return_value=[]),
            patch.object(sc, "fetch_project_users", side_effect=RuntimeError("unavailable")),
            patch.object(sc, "write_lf", return_value=False) as write,
            patch.object(sys, "stderr", new_callable=io.StringIO) as errors,
            patch.object(sys, "stdout", new_callable=io.StringIO),
        ):
            self.assertEqual(sc.main([]), 0)
        self.assertIn("Project #1 unavailable", errors.getvalue())
        self.assertEqual(write.call_args_list[0].args[0], sc.DATA_PATH)
        payload = json.loads(write.call_args_list[0].args[1])
        self.assertIn("cursoragent", payload["exclude"])
        self.assertIn("excluded", payload["exclude"])
        people = payload["contributors"]
        self.assertEqual([p["login"] for p in people], ["Historical", "New"])

    def test_unauthenticated_live_sync_never_writes_a_partial_wall(self) -> None:
        with (
            patch.object(sc, "resolve_github_token", return_value=None),
            patch.object(sc, "fetch_all_github_users") as fetch,
            patch.object(sc, "write_lf") as write,
            patch.object(sys, "stderr", new_callable=io.StringIO) as errors,
            self.assertRaises(SystemExit),
        ):
            sc.main([])
        fetch.assert_not_called()
        write.assert_not_called()
        self.assertIn("--check", errors.getvalue())

    def test_from_json_renders_without_network_or_authentication(self) -> None:
        with (
            patch.object(sc, "resolve_github_token") as auth,
            patch.object(sc, "fetch_all_github_users") as fetch,
            patch.object(sc, "write_lf", return_value=False) as write,
            patch.object(sys, "stdout", new_callable=io.StringIO),
        ):
            self.assertEqual(sc.main(["--from-json"]), 0)
        auth.assert_not_called()
        fetch.assert_not_called()
        self.assertEqual([call.args[0] for call in write.call_args_list], [sc.DATA_PATH, *sc.README_PATHS])

    def test_disabled_discussions_returns_empty(self) -> None:
        with patch.object(
            sc,
            "fetch_graphql",
            return_value={"repository": {"hasDiscussionsEnabled": False, "discussions": {"nodes": []}}},
        ):
            self.assertEqual(sc.fetch_discussion_users_graphql("example/law", "tok"), [])

    def test_filters_bots_and_excluded_agents_and_sorts_case_insensitive(self) -> None:
        raw = [
            {"login": "Zhen1999", "id": 64884652, "type": "User", "avatar_url": "https://avatars.githubusercontent.com/u/64884652?v=4"},
            {"login": "codex", "id": 267193182, "type": "User", "avatar_url": "https://avatars.githubusercontent.com/u/267193182?v=4"},
            {"login": "cursoragent", "id": 206951365, "type": "User", "avatar_url": "https://avatars.githubusercontent.com/u/206951365?v=4"},
            {"login": "dependabot[bot]", "id": 49699333, "type": "Bot", "avatar_url": "https://avatars.githubusercontent.com/u/49699333?v=4"},
            {"login": "lean-cn-law", "id": 1, "type": "Organization"},
            {"login": "YinkaiYu", "id": 104674783, "type": "User", "avatar_url": "https://avatars.githubusercontent.com/u/104674783?v=4"},
            {"login": "crazywoola", "id": 100913391, "type": "User", "avatar_url": "https://avatars.githubusercontent.com/u/100913391?v=4"},
            {"login": "yinkaiyu", "type": "User"},  # duplicate differing only by case
            None,
        ]
        result = sc.merge_and_sort_contributors(raw, sc.DEFAULT_EXCLUDE)
        self.assertEqual([c["login"] for c in result], ["crazywoola", "YinkaiYu", "Zhen1999"])
        self.assertEqual(result[1]["id"], 104674783)

    def test_renders_responsive_avatar_wall_and_bilingual_directory(self) -> None:
        contribs = [
            {
                "login": f"user{i}",
                "id": i,
                "avatar_url": f"https://avatars.githubusercontent.com/u/{i}?v=4",
                "html_url": f"https://github.com/user{i}",
            }
            for i in range(1, 8)
        ]
        zh_wall = sc.render_readme_table(contribs, lang="zh")
        en_wall = sc.render_readme_table(contribs, lang="en")
        for wall in (zh_wall, en_wall):
            self.assertNotIn("<table", wall)
            self.assertNotIn('width="145"', wall)
            self.assertEqual(wall.count('width="52" height="52"'), 7)
            self.assertIn('title="@user1"', wall)
            self.assertIn('alt="@user7"', wall)
            self.assertIn('<a href="https://github.com/user1">@user1</a>', wall)
            self.assertIn('<a href="https://github.com/user7">@user7</a>', wall)
            self.assertIn("&amp;s=96", wall)
        self.assertIn("<summary>按字母查看全部 7 位贡献者名单</summary>", zh_wall)
        self.assertIn("<summary>Browse all 7 contributors alphabetically</summary>", en_wall)
        self.assertEqual(sc.render_readme_table([]), "<!-- no contributors found -->")

    def test_replace_marked_block_preserves_surrounding_blank_lines(self) -> None:
        src = (
            "Intro\n\n"
            "<!-- contributors:start -->\nold\n<!-- contributors:end -->\n\n"
            "- **License**: Apache 2.0\n"
        )
        out = sc.replace_marked_block(src, "<table>\n</table>")
        self.assertIn("</table>\n<!-- contributors:end -->\n\n- **License**", out)
        # Idempotent on second application
        self.assertEqual(sc.replace_marked_block(out, "<table>\n</table>"), out)

    def test_replace_marked_block_fails_closed_when_markers_missing(self) -> None:
        with self.assertRaises(ValueError):
            sc.replace_marked_block("No markers here\n", "<table></table>")

    def test_repo_files_pass_offline_check(self) -> None:
        self.assertEqual(sc.main(["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
