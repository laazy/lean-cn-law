#!/usr/bin/env python3
"""Unit tests for Phase 1 State Council administrative regulations reconciliation.

Covers:
  - scripts/moj_admin_catalog.py (offline HTML search page parser & CSV validation)
  - scripts/china_law_mirror.py (README parsing, Git trailer & history walking,
    deterministic directory hashing, enactment-clause statutory basis extraction)
  - scripts/admin_reg_catalog.py (4-state Fail-Closed reconciliation, single-version
    without README, multi-version amendment + repeal, 全文.md + 序言.md layout,
    byte-for-byte determinism, and offline committed-artifact verification)
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from functools import partial
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import admin_reg_catalog as arc  # noqa: E402
import china_law_mirror as clm  # noqa: E402
import moj_admin_catalog as mac  # noqa: E402


def _git(repo: Path, *args: str, env_date: str | None = None) -> str:
    import os

    env = os.environ.copy()
    env.update({
        "GIT_AUTHOR_NAME": "Test Bot",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test Bot",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    })
    if env_date:
        env["GIT_AUTHOR_DATE"] = f"{env_date}T00:00:00+0800"
        env["GIT_COMMITTER_DATE"] = f"{env_date}T00:00:00+0800"
    return subprocess.check_output(
        ["git", "-C", str(repo), "-c", "core.quotepath=false", *args],
        text=True,
        encoding="utf-8",
        env=env,
    ).strip()


def _init_repo(repo: Path) -> None:
    _git(repo, "init")
    _git(repo, "config", "core.autocrlf", "false")
    _git(repo, "config", "core.quotepath", "false")


class MojCatalogParserTests(unittest.TestCase):
    def test_parse_search_page_fixture(self) -> None:
        html = """<!doctype html>
<html><body>
<input type="hidden" id="law-total" value="2" />
<input type="hidden" id="page-count" value="1" />
<ul class="searching-results-list">
  <li class="list-item">
    <div>1.</div>
    <div class="list-item-body">
      <div class="col-left">
        <div class="title">
          <span><a target="_blank" href="https://xzfg.moj.gov.cn/front/law/detail?LawID=1851">中华人民共和国档案法实施条例</a></span>
        </div>
        <ul class="info-list">
          <li class="publish-date">2026-10-29公布</li>
          <li class="implemented-date">2026-10-29施行</li>
        </ul>
      </div>
    </div>
    <div class="fold-con">
      <div class="incident-record" data-time="2024-01-12"><a href="#">v1</a></div>
      <div class="incident-record" data-time="2026-10-29"><a href="#">v2</a></div>
    </div>
  </li>
  <li class="list-item">
    <div>2.</div>
    <div class="list-item-body">
      <div class="col-left">
        <div class="title">
          <span><a target="_blank" href="https://xzfg.moj.gov.cn/front/law/detail?LawID=12">治安保卫委员会暂行组织条例</a></span>
        </div>
        <ul class="info-list">
          <li class="publish-date">1952-08-11公布</li>
        </ul>
      </div>
    </div>
    <div class="fold-con">
      <div class="incident-record" data-time="1952-08-11"><a href="#">v1</a></div>
    </div>
  </li>
</ul>
</body></html>
"""
        total, page_count, items = mac.parse_search_page(html)
        self.assertEqual((total, page_count), (2, 1))
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["law_id"], "1851")
        self.assertEqual(items[0]["title"], "中华人民共和国档案法实施条例")
        self.assertEqual(items[0]["promulgated"], "2026-10-29")
        self.assertEqual(items[0]["effective"], "2026-10-29")
        self.assertEqual(items[0]["history_count"], "2")
        self.assertEqual(items[0]["history_dates"], "2024-01-12;2026-10-29")
        self.assertEqual(items[1]["law_id"], "12")
        self.assertEqual(items[1]["effective"], "")
        mac.validate_catalog(items, expected_total=2)


class StatutoryBasisTests(unittest.TestCase):
    def test_single_chained_parenthetical_self_and_non_enactment(self) -> None:
        text = (
            "第一条 根据《中华人民共和国个人所得税法》(以下简称个人所得税法)，制定本条例。\n"
            "第二条 本条例参照《企业会计准则》执行，不作为制定依据。"
        )
        basis = clm.extract_statutory_basis(text, self_title="中华人民共和国个人所得税法实施条例")
        self.assertEqual([b["title"] for b in basis], ["中华人民共和国个人所得税法"])
        self.assertEqual(basis[0]["short_title"], "个人所得税法")

        chained = (
            "第一条 为了规范专职守护、押运工作，根据《中华人民共和国枪支管理法》和"
            "《中华人民共和国人民警察使用警械和武器条例》，制定本条例。"
        )
        c_basis = clm.extract_statutory_basis(chained, self_title="专职守护押运人员枪支使用管理条例")
        self.assertEqual(
            [b["title"] for b in c_basis],
            ["中华人民共和国枪支管理法", "中华人民共和国人民警察使用警械和武器条例"],
        )

        # Self-reference is excluded; repeal mentions without 制定本... are ignored.
        self_and_repeal = (
            "第一条 根据《测试暂行条例》和《中华人民共和国行政许可法》，制定本条例。\n"
            "第三十条 本条例施行时，《旧测试条例》同时废止。"
        )
        s_basis = clm.extract_statutory_basis(self_and_repeal, self_title="中华人民共和国测试暂行条例")
        self.assertEqual([b["title"] for b in s_basis], ["中华人民共和国行政许可法"])


class SyntheticMirrorAndReconciliationTests(unittest.TestCase):
    def test_shallow_mirror_cannot_write_truncated_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            source.mkdir()
            _init_repo(source)
            article = source / "行政法规" / "测试条例" / "第001条.md"
            article.parent.mkdir(parents=True)
            for year, kind in [(2020, "enactment"), (2021, "amendment")]:
                article.write_text(f"第一条 测试{year}。\n", encoding="utf-8")
                _git(source, "add", "行政法规/测试条例")
                _git(source, "commit", "-m", f"测试条例\n\nKind: {kind}\nPromulgated: {year}-01-01",
                     env_date=f"{year}-01-01")
            head = _git(source, "rev-parse", "HEAD")
            full, shallow = root / "full", root / "shallow"
            _git(root, "clone", source.as_uri(), str(full))
            _git(root, "clone", "--depth=1", source.as_uri(), str(shallow))
            for mirror in (full, shallow):
                clm.verify_pinned_mirror(mirror, scopes=(arc.SCOPE,), commit=head)

            lock = arc.build_lockfile_from_mirror(full, commit=head)
            self.assertEqual(lock["counts"]["archived_versions_total"], 2)
            lock_path, report_path = root / "lock.json", root / "report.md"
            argv = ["admin_reg_catalog.py", "--mirror", str(shallow), "--write",
                    "--lock-output", str(lock_path), "--report-output", str(report_path)]
            build = partial(arc.build_lockfile_from_mirror, commit=head)
            with patch.object(sys, "argv", argv), patch.object(arc, "build_lockfile_from_mirror", build):
                with self.assertRaisesRegex(ValueError, "shallow.*fetch --unshallow"):
                    arc.main()
            self.assertFalse(lock_path.exists())
            self.assertFalse(report_path.exists())
            _git(shallow, "fetch", "--unshallow")
            self.assertEqual(arc.build_lockfile_from_mirror(shallow, commit=head), lock)

    def test_single_version_no_readme_multiversion_repeal_and_fulltext_preface(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "china-law"
            repo.mkdir()
            _init_repo(repo)

            # 1. Single-version directory WITHOUT README.md (and with leading date prefix in commit subject)
            d1 = repo / "行政法规" / "单版本测试条例"
            d1.mkdir(parents=True)
            (d1 / "第001条.md").write_text(
                "<!-- INFO END -->\n\n第一条 根据《中华人民共和国税收征收管理法》，制定本条例。\n",
                encoding="utf-8",
                newline="\n",
            )
            _git(repo, "add", "行政法规/单版本测试条例")
            _git(
                repo,
                "commit",
                "-m",
                "2020-06-01: 中华人民共和国单版本测试条例（国务院令第100号）\n\n"
                "Kind: enactment\n"
                "Issuer: 国务院\n"
                "Doc-No: 国务院令第100号\n"
                "Promulgated: 2020-05-01\n"
                "In-force: 2020-06-01\n"
                "Status: 有效\n",
                env_date="2020-06-01",
            )

            # 2. Multi-version directory with amendment + repeal (with README repeal notice)
            d2 = repo / "行政法规" / "历史废止条例"
            d2.mkdir(parents=True)
            (d2 / "第001条.md").write_text(
                "<!-- INFO END -->\n\n第一条 初版正文。\n", encoding="utf-8", newline="\n"
            )
            _git(repo, "add", "行政法规/历史废止条例")
            _git(
                repo,
                "commit",
                "-m",
                "历史废止条例（国务院令第10号）\n\n"
                "Kind: enactment\n"
                "Issuer: 国务院\n"
                "Promulgated: 1990-01-01\n"
                "In-force: 1990-02-01\n"
                "Status: 已修改\n",
                env_date="1990-02-01",
            )

            (d2 / "第001条.md").write_text(
                "<!-- INFO END -->\n\n第一条 修订版正文。\n", encoding="utf-8", newline="\n"
            )
            _git(repo, "add", "行政法规/历史废止条例")
            _git(
                repo,
                "commit",
                "-m",
                "历史废止条例（2000年修订）\n\n"
                "Kind: amendment\n"
                "Issuer: 国务院\n"
                "Promulgated: 2000-03-01\n"
                "In-force: 2000-03-01\n"
                "Status: 已修改\n",
                env_date="2000-03-01",
            )

            (d2 / "第001条.md").unlink()
            (d2 / "README.md").write_text(
                "# 历史废止条例\n\n"
                "已废止：2015-05-01，由《新替代条例》废止（行政法规/新替代条例）。\n",
                encoding="utf-8",
                newline="\n",
            )
            _git(repo, "add", "-A", "行政法规/历史废止条例")
            _git(
                repo,
                "commit",
                "-m",
                "历史废止条例（废止）\n\n"
                "Kind: repeal\n"
                "In-force: 2015-05-01\n"
                "Repealed-By: 新替代条例\n"
                "Repealed-By-Path: 行政法规/新替代条例\n"
                "Status: 已废止\n",
                env_date="2015-05-01",
            )

            # 3. Unnumbered 全文.md + 序言.md layout without README or 第001条.md
            d3 = repo / "行政法规" / "全文序言规定"
            d3.mkdir(parents=True)
            (d3 / "序言.md").write_text(
                "<!-- INFO END -->\n\n1997年7月1日国务院发布\n", encoding="utf-8", newline="\n"
            )
            (d3 / "全文.md").write_text(
                "<!-- INFO END -->\n\n根据《中华人民共和国国旗法》的有关规定，现作如下规定：\n本规定自1997年7月1日起施行。\n",
                encoding="utf-8",
                newline="\n",
            )
            _git(repo, "add", "行政法规/全文序言规定")
            _git(
                repo,
                "commit",
                "-m",
                "全文序言规定（国发〔1997〕1号）\n\n"
                "Kind: enactment\n"
                "Issuer: 国务院\n"
                "Doc-No: 国发〔1997〕1号\n"
                "Promulgated: 1997-07-01\n"
                "In-force: 1997-07-01\n"
                "Status: 有效\n",
                env_date="1997-07-01",
            )

            head = _git(repo, "rev-parse", "HEAD")
            moj_csv = Path(tmp) / "moj.csv"
            mac.write_moj_catalog(
                moj_csv,
                [
                    {
                        "serial": "1",
                        "law_id": "1001",
                        "title": "中华人民共和国单版本测试条例",
                        "promulgated": "2020-05-01",
                        "effective": "2020-06-01",
                        "history_count": "1",
                        "history_dates": "2020-05-01",
                        "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=1001",
                    },
                    {
                        "serial": "2",
                        "law_id": "1002",
                        "title": "全文序言规定",
                        "promulgated": "1997-07-01",
                        "effective": "1997-07-01",
                        "history_count": "1",
                        "history_dates": "1997-07-01",
                        "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=1002",
                    },
                ],
            )

            lock1 = arc.build_lockfile_from_mirror(repo, moj_csv, commit=head)
            lock2 = arc.build_lockfile_from_mirror(repo, moj_csv, commit=head)
            self.assertEqual(clm.encode_json_bytes(lock1), clm.encode_json_bytes(lock2))

            by_path = {i["path"]: i for i in lock1["instruments"]}

            # Case 1 assertions (leading date prefix stripped in title/short_title, preserved in versions[].subject)
            i1 = by_path["行政法规/单版本测试条例"]
            self.assertFalse(i1["has_readme"])
            self.assertEqual(i1["title"], "中华人民共和国单版本测试条例")
            self.assertEqual(i1["short_title"], "单版本测试条例")
            self.assertEqual(i1["versions"][0]["subject"], "2020-06-01: 中华人民共和国单版本测试条例（国务院令第100号）")
            self.assertEqual(i1["status"], "in_force")
            self.assertEqual(i1["date_source"], "git_trailer")
            self.assertEqual(i1["doc_no"], "国务院令第100号")
            self.assertEqual([b["title"] for b in i1["statutory_basis"]], ["中华人民共和国税收征收管理法"])
            self.assertEqual([v["version_status"] for v in i1["versions"]], ["in_force"])

            # Case 2 assertions
            i2 = by_path["行政法规/历史废止条例"]
            self.assertEqual(i2["status"], "repealed")
            self.assertEqual(i2["mirror_state"], "repeal_notice")
            self.assertEqual(i2["repealed_on"], "2015-05-01")
            self.assertEqual(i2["repealed_by"], "新替代条例")
            self.assertEqual(i2["repealed_by_path"], "行政法规/新替代条例")
            self.assertEqual(i2["last_amended"], "2000-03-01")
            self.assertEqual([v["version_status"] for v in i2["versions"]], ["amended", "amended", "repealed"])

            # Case 3 assertions
            i3 = by_path["行政法规/全文序言规定"]
            self.assertTrue(i3["has_full_text"])
            self.assertTrue(i3["has_preface"])
            self.assertEqual(i3["article_count"], 0)
            self.assertEqual(i3["title"], "全文序言规定")
            self.assertIsNotNone(i3["body_sha256"])
            self.assertEqual([b["title"] for b in i3["statutory_basis"]], ["中华人民共和国国旗法"])

            # Reversed file enumeration yields identical body/tree digests
            files_fwd = sorted(d3.glob("*.md"))
            snap_fwd = clm.read_directory_snapshot(repo, d3, files_fwd)
            snap_rev = clm.read_directory_snapshot(repo, d3, list(reversed(files_fwd)))
            self.assertEqual(snap_fwd["body_sha256"], snap_rev["body_sha256"])
            self.assertEqual(snap_fwd["tree_sha256"], snap_rev["tree_sha256"])

    def test_four_states_and_fail_closed_invariants(self) -> None:
        def _item(
            name: str,
            *,
            eff: str = "2020-01-01",
            prom: str = "2020-01-01",
            mirror_state: str = "text",
            repealed: bool = False,
            verified: str = "",
        ) -> dict:
            return {
                "path": f"行政法规/{name}",
                "dir_name": name,
                "title": name,
                "short_title": name,
                "mirror_state": mirror_state,
                "has_readme": False,
                "has_toc": False,
                "has_preface": False,
                "has_full_text": False,
                "article_count": 1 if mirror_state == "text" else 0,
                "body_files_count": 1 if mirror_state == "text" else 0,
                "attachments": [],
                "body_sha256": "a" * 64 if mirror_state == "text" else None,
                "tree_sha256": "b" * 64,
                "issuer": "国务院",
                "doc_no": "",
                "promulgated": prom,
                "effective": eff,
                "last_amended": "",
                "repealed_on": "2021-01-01" if repealed else "",
                "repealed_by": "",
                "repealed_by_path": "",
                "date_source": "git_trailer" if eff else "none",
                "verified_against": verified,
                "latest_kind": "repeal" if repealed else "enactment",
                "latest_mirror_status": "已废止" if repealed else "有效",
                "mirror_marked_repealed": repealed,
                "statutory_basis": [],
                "versions": [
                    {
                        "commit": "0" * 40,
                        "author_date": eff,
                        "kind": "repeal" if repealed else "enactment",
                        "subject": name,
                        "issuer": "国务院",
                        "doc_no": "",
                        "promulgated": prom,
                        "in_force": eff,
                        "mirror_status": "已废止" if repealed else "有效",
                        "version_status": "",
                    }
                ],
            }

        official = [
            {"serial": "1", "law_id": "1", "title": "现行条例", "promulgated": "2020-01-01", "effective": "2020-01-01", "history_count": "1", "history_dates": "2020-01-01", "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=1"},
            {"serial": "2", "law_id": "2", "title": "滞后条例", "promulgated": "2026-10-29", "effective": "2026-10-29", "history_count": "2", "history_dates": "2020-01-01;2026-10-29", "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=2"},
            {"serial": "3", "law_id": "3", "title": "冲突标废条例", "promulgated": "2020-01-01", "effective": "2020-01-01", "history_count": "1", "history_dates": "2020-01-01", "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=3"},
            {"serial": "4", "law_id": "4", "title": "镜像更晚条例", "promulgated": "2020-01-01", "effective": "2020-01-01", "history_count": "1", "history_dates": "2020-01-01", "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=4"},
            {"serial": "5", "law_id": "5", "title": "同版日期差条例", "promulgated": "2020-01-01", "effective": "2020-06-01", "history_count": "1", "history_dates": "2020-01-01", "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=5"},
            {"serial": "6", "law_id": "6", "title": "单版口径差条例", "promulgated": "1992-09-10", "effective": "1992-09-10", "history_count": "1", "history_dates": "1992-09-10", "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=6"},
            {"serial": "7", "law_id": "7", "title": "缺日期条例", "promulgated": "", "effective": "", "history_count": "1", "history_dates": "", "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=7"},
            {"serial": "8", "law_id": "8", "title": "重名条例", "promulgated": "2020-01-01", "effective": "2020-01-01", "history_count": "1", "history_dates": "2020-01-01", "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=8"},
            {"serial": "9", "law_id": "9", "title": "中华人民共和国重名条例", "promulgated": "2021-01-01", "effective": "2021-01-01", "history_count": "1", "history_dates": "2021-01-01", "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=9"},
            {"serial": "10", "law_id": "10", "title": "待施行修订条例", "promulgated": "2026-10-13", "effective": "2027-01-01", "history_count": "2", "history_dates": "2004-03-08;2026-10-13", "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=10"},
            {"serial": "11", "law_id": "11", "title": "待施行未核实条例", "promulgated": "2026-10-13", "effective": "2027-01-01", "history_count": "2", "history_dates": "2005-01-01;2026-10-13", "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=11"},
            {"serial": "12", "law_id": "12", "title": "镜像未生效条例", "promulgated": "2026-10-13", "effective": "2027-01-01", "history_count": "1", "history_dates": "2026-10-13", "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=12"},
            {"serial": "13", "law_id": "13", "title": "仅官方未生效条例", "promulgated": "2026-11-23", "effective": "2027-01-01", "history_count": "1", "history_dates": "2026-11-23", "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=13"},
            {"serial": "14", "law_id": "14", "title": "空施行日未生效条例", "promulgated": "2026-12-01", "effective": "", "history_count": "1", "history_dates": "2026-12-01", "detail_url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=14"},
        ]
        mirror_items = [
            _item("现行条例"),
            _item("滞后条例", eff="2020-01-01", prom="2020-01-01"),
            _item("冲突标废条例", repealed=True),
            _item("镜像更晚条例", eff="2022-01-01", prom="2022-01-01"),
            _item("同版日期差条例", eff="2020-01-01", prom="2020-01-01"),
            _item("单版口径差条例", eff="1992-08-06", prom="1992-08-06"),
            _item("缺日期条例", eff="", prom=""),
            _item("重名条例"),
            _item("待施行修订条例", eff="2004-06-01", prom="2004-03-08"),
            _item("待施行未核实条例", eff="2004-06-01", prom="2004-03-08"),
            _item("镜像未生效条例", eff="2027-01-01", prom="2026-10-13"),
            _item("空施行日未生效条例", eff="2027-01-01", prom="2026-12-01"),
            _item("空目录条例", mirror_state="no_text"),
            _item("确认废止条例", repealed=True, mirror_state="repeal_notice"),
            _item("待核未匹配条例", verified="pending (verify-queue.csv)"),
            _item("缺废止标记条例", verified="pending (verify-queue.csv)"),
        ]

        known_rep = {
            "行政法规/缺废止标记条例": {
                "repealed_on": "2017-11-19",
                "repealed_by": "国务院令第691号",
                "source": "https://www.gov.cn/example",
            }
        }
        lock = arc.reconcile_instruments(
            official, mirror_items, aliases={}, known_repealed=known_rep
        )
        by_name = {i["title"]: i for i in lock["instruments"]}

        self.assertEqual((by_name["现行条例"]["status"], by_name["现行条例"]["reconciliation_reason"]), ("in_force", "official_match_exact_effective"))
        self.assertEqual((by_name["滞后条例"]["status"], by_name["滞后条例"]["reconciliation_reason"]), ("amended", "mirror_superseded_by_official"))
        self.assertEqual((by_name["冲突标废条例"]["status"], by_name["冲突标废条例"]["reconciliation_reason"]), ("undetermined", "repeal_conflict_with_official"))
        self.assertEqual((by_name["镜像更晚条例"]["status"], by_name["镜像更晚条例"]["reconciliation_reason"]), ("undetermined", "date_discrepancy_mirror_newer"))
        self.assertEqual((by_name["同版日期差条例"]["status"], by_name["同版日期差条例"]["reconciliation_reason"]), ("undetermined", "date_discrepancy_same_edition"))
        self.assertEqual((by_name["单版口径差条例"]["status"], by_name["单版口径差条例"]["reconciliation_reason"]), ("undetermined", "date_discrepancy_single_edition"))
        self.assertEqual((by_name["缺日期条例"]["status"], by_name["缺日期条例"]["reconciliation_reason"]), ("undetermined", "missing_comparable_date"))
        self.assertEqual((by_name["重名条例"]["status"], by_name["重名条例"]["reconciliation_reason"]), ("undetermined", "ambiguous_official_match"))
        self.assertEqual((by_name["待施行修订条例"]["status"], by_name["待施行修订条例"]["reconciliation_reason"]), ("in_force", "official_match_pre_effective_amendment"))
        self.assertEqual(by_name["待施行修订条例"]["pending_amendment"]["effective"], "2027-01-01")
        self.assertNotIn("待施行修订条例", {e["title"] for e in lock["errata"] if e["kind"] == "stale_version_in_mirror"})
        self.assertEqual((by_name["待施行未核实条例"]["status"], by_name["待施行未核实条例"]["reconciliation_reason"]), ("undetermined", "pre_effective_amendment_unverified"))
        self.assertEqual((by_name["镜像未生效条例"]["status"], by_name["镜像未生效条例"]["reconciliation_reason"]), ("undetermined", "mirror_edition_not_yet_effective"))
        self.assertEqual((by_name["空施行日未生效条例"]["status"], by_name["空施行日未生效条例"]["reconciliation_reason"]), ("undetermined", "mirror_edition_not_yet_effective"))
        self.assertEqual((by_name["空目录条例"]["status"], by_name["空目录条例"]["reconciliation_reason"]), ("undetermined", "no_text"))
        self.assertEqual((by_name["确认废止条例"]["status"], by_name["确认废止条例"]["reconciliation_reason"]), ("repealed", "mirror_repeal_confirmed"))
        self.assertEqual((by_name["待核未匹配条例"]["status"], by_name["待核未匹配条例"]["reconciliation_reason"]), ("undetermined", "absent_from_official_no_repeal_marker"))
        self.assertEqual((by_name["缺废止标记条例"]["status"], by_name["缺废止标记条例"]["reconciliation_reason"]), ("repealed", "official_repeal_missing_in_mirror"))

        off_only = {o["title"]: o for o in lock["official_only"]}
        self.assertEqual(off_only["仅官方未生效条例"]["gap_kind"], "official_only_not_yet_effective")
        self.assertFalse(off_only["仅官方未生效条例"]["effective_as_of"])

        # Determinism under reversed input order
        lock_rev = arc.reconcile_instruments(
            list(reversed(official)), list(reversed(mirror_items)), aliases={}, known_repealed=known_rep
        )
        self.assertEqual(clm.encode_json_bytes(lock), clm.encode_json_bytes(lock_rev))


class CommittedArtifactsOfflineTests(unittest.TestCase):
    def test_rejects_swapped_or_altered_catalog_links(self) -> None:
        lock = json.loads(arc.LOCK_PATH.read_bytes())
        rows = [i for i in lock["instruments"] if i["official_match"] is not None]
        first, second = rows[:2]
        only = lock["official_only"][0]
        pending = next(i for i in rows if i["pending_amendment"])
        # Keep the CSV and counts fixed, and regenerate the report from each
        # altered lock. Aggregate and file-format checks alone cannot detect this.
        cases = [
            (first["official_match"], "law_id", "999999999", "official_match"),
            (first["official_match"], "history_dates", ["2000-01-01"], "official_match"),
            (first["official_match"], "history_count", True, "official_match"),
            (first, "official_match", None, "official_match"),
            (only, "law_id", first["official_match"]["law_id"], "official_only"),
            (only, "effective_as_of", not only["effective_as_of"], "official_only"),
            (pending["pending_amendment"], "official_url", "", "pending_amendment"),
            (lock, "aliases", {"unregistered": {"path": first["path"], "source": "example"}}, "aliases"),
            (second, "path", first["path"], "Duplicate mirror path"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            lock_path, report = Path(tmp) / "lock.json", Path(tmp) / "report.md"

            def check_rejected(field: str) -> None:
                lock_path.write_bytes(arc.encode_json_bytes(lock))
                report.write_bytes(arc.render_errata_report(lock).encode("utf-8"))
                with self.assertRaisesRegex(ValueError, field):
                    arc.verify_committed_artifacts(lock_path=lock_path, errata_path=report)

            for row, key, bad_value, field in cases:
                with self.subTest(field=field, key=key):
                    original = row[key]
                    row[key] = bad_value
                    try:
                        check_rejected(field)
                    finally:
                        row[key] = original

            # Each complete row is still in the CSV, but attached to the wrong path.
            first["official_match"], second["official_match"] = second["official_match"], first["official_match"]
            check_rejected("official_match")

    def test_repeated_checks_read_current_lock_bytes_and_return_fresh_records(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / "lock.json"
            raw = arc.LOCK_PATH.read_bytes()
            lock.write_bytes(raw)
            first = arc.verify_committed_artifacts(lock_path=lock)
            first["instruments"].clear()
            self.assertTrue(arc.verify_committed_artifacts(lock_path=lock)["instruments"])
            lock.write_bytes(raw + b"\n")
            with self.assertRaisesRegex(ValueError, "formatting differs"):
                arc.verify_committed_artifacts(lock_path=lock)

    def test_committed_moj_lockfile_and_errata_report_valid(self) -> None:
        lock = arc.verify_committed_artifacts()
        c = lock["counts"]
        self.assertEqual(c["mirror_directories"], 716)
        self.assertEqual(c["official_total"], 603)
        self.assertEqual(c["official_effective_as_of"], 599)
        self.assertEqual(c["official_not_yet_effective_as_of"], 4)
        self.assertEqual(c["by_status"], {"in_force": 584, "amended": 15, "repealed": 99, "undetermined": 18})
        self.assertEqual(c["without_readme"], c["without_readme_single_version"] + c["without_readme_multi_version"])
        self.assertGreater(c["without_readme_multi_version"], 0)
        self.assertEqual(c["pending_amendments"], 2)
        self.assertEqual(c["archived_versions_total"], 1318)
        self.assertEqual(c["archived_text_versions"], 1301)
        self.assertEqual(c["archived_repeal_events"], 17)
        self.assertEqual(
            hashlib.sha256(arc.MOJ_CATALOG_PATH.read_bytes()).hexdigest(),
            lock["official_catalog"]["sha256"],
        )
        by_path = {i["path"]: i for i in lock["instruments"]}
        road = by_path["行政法规/道路交通管理条例"]
        self.assertEqual(road["status"], "repealed")
        self.assertEqual(road["reconciliation_reason"], "official_repeal_missing_in_mirror")
        self.assertEqual(road["repealed_on"], "2004-05-01")


if __name__ == "__main__":
    unittest.main()
