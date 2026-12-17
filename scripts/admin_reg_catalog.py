#!/usr/bin/env python3
"""Reconcile pinned `lexifina/china-law` State Council administrative regulations
against the official MOJ 国家行政法规库 catalog and emit a SHA-256 lockfile.

Outputs (generated deterministically; do not hand-edit):
  - corpus/catalog/admin_regulations_lock.json
  - reports/admin_regs_upstream_errata.md

Usage:
  python scripts/admin_reg_catalog.py --mirror <CHECKOUT> --write
  python scripts/admin_reg_catalog.py --mirror <CHECKOUT> --check
  python scripts/admin_reg_catalog.py --check
"""

from __future__ import annotations

import argparse
import collections
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from china_law_mirror import (  # noqa: E402
    PINNED_COMMIT,
    batch_git_directory_history,
    encode_json_bytes,
    extract_statutory_basis,
    normalize_title_key,
    read_directory_snapshot,
    strip_prc_prefix,
    verify_pinned_mirror,
)
from moj_admin_catalog import (  # noqa: E402
    AS_OF,
    CATALOG_URL,
    PORTAL_URL,
    load_moj_catalog,
)

SCHEMA_VERSION = "cnlaw.admin_reg_lock.v1"
SCOPE = "行政法规"
MIRROR_REPO = "https://github.com/lexifina/china-law"
MIRROR_CUTOFF_DATE = "2026-11-21"

MOJ_CATALOG_PATH = ROOT / "corpus/catalog/moj_xzfg_20261212.csv"
LOCK_PATH = ROOT / "corpus/catalog/admin_regulations_lock.json"
ERRATA_REPORT_PATH = ROOT / "reports/admin_regs_upstream_errata.md"

VALID_STATUSES = ("in_force", "amended", "repealed", "undetermined")
VALID_MIRROR_STATES = ("text", "repealed_text", "repeal_notice", "no_text")

# Verified title aliases backed by official xzfg.moj.gov.cn detail URLs.
# Populated only after explicit verification against official MOJ records.
ALIASES: dict[str, dict[str, str]] = {}

# Explicitly source-cited administrative regulations known to be repealed by official
# State Council decree or NPC statute where the pinned mirror lacks a repeal marker.
KNOWN_REPEALED_ADMIN_REGS: dict[str, dict[str, str]] = {
    "行政法规/营业税暂行条例": {
        "repealed_on": "2017-11-19",
        "repealed_by": "《国务院关于废止〈中华人民共和国营业税暂行条例〉和修改〈中华人民共和国增值税暂行条例〉的决定》（国务院令第691号）",
        "source": "https://www.gov.cn/zhengce/content/2017-11/30/content_5243579.htm",
    },
    "行政法规/道路交通管理条例": {
        "repealed_on": "2004-05-01",
        "repealed_by": "《中华人民共和国道路交通安全法实施条例》第一百一十五条",
        "source": "https://www.samr.gov.cn/zljds/zcfg/art/2023/art_5c212e15369443b3b2bea4e17a1c565b.html",
    },
}

_SUBJECT_DATE_PREFIX_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\s*[:：]\s*")
_SUBJECT_ANNOTATION_RE = re.compile(
    r"(?:（(?:废止|\d{4}年(?:修订|修正|修改)?|[^）]*(?:令第\d+号|发〔\d{4}〕\d+号|修订|修正)|第[一二三四五六七八九十百0-9]+次[^）]*)）"
    r"|\([^)]*(?:废止|\d{4}年|令第\d+号|发〔\d{4}〕\d+号)[^)]*\))\s*$"
)


def clean_commit_subject_title(subject: str) -> str:
    """Strip leading date prefix and trailing edition/repeal annotations from a commit subject."""
    s = _SUBJECT_DATE_PREFIX_RE.sub("", subject.strip()).strip()
    while True:
        updated = _SUBJECT_ANNOTATION_RE.sub("", s).strip()
        if updated == s:
            break
        s = updated
    return s


def _is_effective_as_of(row: dict[str, str], as_of: str) -> bool:
    """Return True if an official catalog entry is effective on or before `as_of`."""
    eff = (row.get("effective") or "").strip()
    if eff:
        return eff <= as_of
    prom = (row.get("promulgated") or "").strip()
    return bool(prom) and prom <= as_of


def _select_substantive_commits(commits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Filter chronological commit list to substantive version/repeal events."""
    out: list[dict[str, Any]] = []
    for c in commits:
        kind = c["trailers"].get("kind", "")
        if kind == "correction":
            continue
        if kind == "repeal" or not c.get("touched_readme_only", False):
            out.append(c)
    return out


def _marked_repealed(mirror_state: str, latest_kind: str, latest_status: str) -> bool:
    return (
        mirror_state in {"repeal_notice", "repealed_text"}
        or latest_kind == "repeal"
        or latest_status == "已废止"
    )


def _build_mirror_instrument(
    mirror: Path,
    directory: Path,
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    """Combine directory filesystem snapshot and chronological Git commit history."""
    files = sorted(
        (p for p in directory.rglob("*") if p.is_file() or p.is_symlink()),
        key=lambda p: p.relative_to(directory).as_posix(),
    )
    snap = read_directory_snapshot(mirror, directory, files)
    readme_meta = snap["readme_meta"]
    substantive = _select_substantive_commits(history)
    latest = substantive[-1] if substantive else (history[-1] if history else None)
    latest_t = latest["trailers"] if latest else {}

    # Canonical title preference: latest substantive commit subject -> README heading -> dir name
    title = ""
    if latest and latest.get("subject"):
        cleaned = clean_commit_subject_title(latest["subject"])
        if cleaned:
            title = cleaned
    if not title and readme_meta["title"]:
        title = readme_meta["title"]
    if not title:
        title = directory.name

    # Effective date provenance (fail-closed explicit date_source)
    effective = ""
    date_source = "none"
    if readme_meta["readme_effective"]:
        effective = readme_meta["readme_effective"]
        date_source = "readme"
    elif latest_t.get("in_force"):
        effective = latest_t["in_force"]
        date_source = "git_trailer"
    elif latest and latest.get("author_date"):
        effective = latest["author_date"]
        date_source = "git_commit_date"

    promulgated = latest_t.get("promulgated", "")
    issuer = latest_t.get("issuer", "")
    doc_no = latest_t.get("doc_no", "")
    verified_against = latest_t.get("verified_against", "")

    # Last amended date across substantive amendment/revision commits
    last_amended = ""
    for c in substantive:
        t = c["trailers"]
        if t.get("kind") in {"amendment", "revision"}:
            last_amended = t.get("in_force") or t.get("promulgated") or c.get("author_date", "")

    # Repeal metadata from README or latest Kind: repeal commit
    repealed_on = readme_meta["repealed_on"]
    repealed_by = readme_meta["repealed_by"]
    repealed_by_path = readme_meta["repealed_by_path"]
    for c in reversed(substantive):
        t = c["trailers"]
        if t.get("kind") == "repeal":
            if not repealed_on:
                repealed_on = t.get("in_force") or c.get("author_date", "")
            if not repealed_by:
                repealed_by = t.get("repealed_by", "")
            if not repealed_by_path:
                repealed_by_path = t.get("repealed_by_path", "")
            break

    latest_kind = latest_t.get("kind", "")
    latest_mirror_status = latest_t.get("status", "")
    mirror_marked_repealed = _marked_repealed(snap["mirror_state"], latest_kind, latest_mirror_status)

    statutory_basis = extract_statutory_basis(snap["opening_text"], self_title=title)

    # Compact per-version history (version_status finalized after reconciliation)
    raw_versions: list[dict[str, Any]] = []
    for c in substantive:
        t = c["trailers"]
        raw_versions.append({
            "commit": c["commit"],
            "author_date": c["author_date"],
            "kind": t.get("kind", ""),
            "subject": c["subject"],
            "issuer": t.get("issuer", ""),
            "doc_no": t.get("doc_no", ""),
            "promulgated": t.get("promulgated", ""),
            "in_force": t.get("in_force", ""),
            "mirror_status": t.get("status", ""),
            "version_status": "",
        })

    return {
        "path": snap["path"],
        "dir_name": snap["dir_name"],
        "title": title,
        "short_title": strip_prc_prefix(title),
        "mirror_state": snap["mirror_state"],
        "has_readme": snap["has_readme"],
        "has_toc": snap["has_toc"],
        "has_preface": snap["has_preface"],
        "has_full_text": snap["has_full_text"],
        "article_count": snap["article_count"],
        "body_files_count": snap["body_files_count"],
        "attachments": snap["attachments"],
        "body_sha256": snap["body_sha256"],
        "tree_sha256": snap["tree_sha256"],
        "issuer": issuer,
        "doc_no": doc_no,
        "promulgated": promulgated,
        "effective": effective,
        "last_amended": last_amended,
        "repealed_on": repealed_on,
        "repealed_by": repealed_by,
        "repealed_by_path": repealed_by_path,
        "date_source": date_source,
        "verified_against": verified_against,
        "latest_kind": latest_kind,
        "latest_mirror_status": latest_mirror_status,
        "mirror_marked_repealed": mirror_marked_repealed,
        "statutory_basis": statutory_basis,
        "versions": raw_versions,
    }


def _version_status(kind: str, *, is_last: bool, status: str) -> str:
    if kind == "repeal":
        return "repealed"
    return status if is_last else "amended"


def _verify_version_history(inst: dict[str, Any]) -> None:
    path = inst["path"]
    versions = inst.get("versions")
    if not isinstance(versions, list):
        raise ValueError(f"{path} versions: expected list")
    count = inst.get("version_count")
    if type(count) is not int or count != len(versions):
        raise ValueError(f"{path} version_count: expected integer {len(versions)}, got {count!r}")
    seen: set[str] = set()
    for idx, v in enumerate(versions):
        where = f"{path} versions[{idx}]"
        if not isinstance(v, dict):
            raise ValueError(f"{where}: expected object")
        kind = v.get("kind")
        if not isinstance(kind, str):
            raise ValueError(f"{where}: kind must be a string")
        if kind == "correction":
            raise ValueError(f"{where}: correction is not a substantive version kind")
        commit = v.get("commit")
        if not isinstance(commit, str) or re.fullmatch(r"[0-9a-f]{40}", commit) is None:
            raise ValueError(f"{where}: invalid commit {commit!r}")
        if commit in seen:
            raise ValueError(f"{where}: duplicate commit {commit}")
        seen.add(commit)
        expected = _version_status(kind, is_last=idx + 1 == count, status=inst["status"])
        if v.get("version_status") != expected:
            raise ValueError(f"{where}: version_status expected {expected!r}, got {v.get('version_status')!r}")


def reconcile_instruments(
    official_rows: list[dict[str, str]],
    mirror_items: list[dict[str, Any]],
    *,
    aliases: dict[str, dict[str, str]] | None = None,
    known_repealed: dict[str, dict[str, str]] | None = None,
    official_catalog_meta: dict[str, Any] | None = None,
    as_of: str = AS_OF,
    mirror_commit: str = PINNED_COMMIT,
) -> dict[str, Any]:
    """Reconcile mirror administrative regulations against the official MOJ catalog (Fail-Closed)."""
    alias_map = ALIASES if aliases is None else aliases
    repeal_map = KNOWN_REPEALED_ADMIN_REGS if known_repealed is None else known_repealed

    # Validate aliases require non-empty official source URLs
    alias_by_path: dict[str, list[str]] = collections.defaultdict(list)
    for official_title, entry in alias_map.items():
        if not entry.get("path") or not entry.get("source"):
            raise ValueError(f"unverified alias for {official_title!r}: requires path and official source URL")
        alias_by_path[entry["path"]].append(official_title)

    # Index official MOJ rows by normalized title key and exact title
    official_by_key: dict[str, list[dict[str, str]]] = collections.defaultdict(list)
    official_by_title: dict[str, dict[str, str]] = {}
    for row in official_rows:
        official_by_key[normalize_title_key(row["title"])].append(row)
        official_by_title[row["title"]] = row

    matched_law_ids: set[str] = set()
    instruments_out: list[dict[str, Any]] = []
    errata: list[dict[str, Any]] = []

    for item in sorted(mirror_items, key=lambda x: x["path"]):
        path = item["path"]
        title = item["title"]
        dir_name = item.get("dir_name") or Path(path).name

        # Collect candidate official matches via alias, title key, or directory-name key
        cand_by_id: dict[str, dict[str, str]] = {}
        for alias_title in alias_by_path.get(path, []):
            if alias_title in official_by_title:
                row = official_by_title[alias_title]
                cand_by_id[row["law_id"]] = row
        for k in {normalize_title_key(title), normalize_title_key(dir_name)}:
            for row in official_by_key.get(k, []):
                cand_by_id[row["law_id"]] = row

        candidates = sorted(cand_by_id.values(), key=lambda r: int(r["serial"]))
        mirror_state = item["mirror_state"]
        mirror_marked_repealed = bool(item["mirror_marked_repealed"])
        m_eff = item["effective"]
        m_prom = item["promulgated"]
        repealed_on = item["repealed_on"]
        repealed_by = item["repealed_by"]
        repealed_by_path = item["repealed_by_path"]

        official_match: dict[str, Any] | None = None
        pending_amendment: dict[str, Any] | None = None
        status = "undetermined"
        reason = "undetermined"

        if mirror_state == "no_text":
            status = "undetermined"
            reason = "no_text"
        elif len(candidates) > 1:
            status = "undetermined"
            reason = "ambiguous_official_match"
            errata.append({
                "kind": "ambiguous_official_match",
                "path": path,
                "title": title,
                "detail": f"Matched multiple official MOJ entries: {[c['law_id'] for c in candidates]}",
            })
        elif len(candidates) == 1:
            off = candidates[0]
            matched_law_ids.add(off["law_id"])
            o_eff = off.get("effective", "")
            o_prom = off.get("promulgated", "")
            o_hist_dates = [d.strip() for d in off.get("history_dates", "").split(";") if d.strip()]
            official_match = {
                "serial": int(off["serial"]),
                "law_id": off["law_id"],
                "title": off["title"],
                "promulgated": o_prom,
                "effective": o_eff,
                "history_count": int(off.get("history_count") or 0),
                "history_dates": o_hist_dates,
                "detail_url": off["detail_url"],
            }

            if mirror_marked_repealed:
                status = "undetermined"
                reason = "repeal_conflict_with_official"
                errata.append({
                    "kind": "repeal_conflict_with_official",
                    "path": path,
                    "title": title,
                    "mirror_effective": m_eff,
                    "official_effective": o_eff,
                    "official_law_id": off["law_id"],
                    "official_url": off["detail_url"],
                    "detail": (
                        f"镜像标示已废止（mirror_state={mirror_state}, Status={item['latest_mirror_status']!r}），"
                        f"但国家行政法规库仍列为现行有效（LawID={off['law_id']}，施行 {o_eff or '未载'}）。"
                    ),
                })
            elif o_eff and m_eff:
                if o_eff > as_of:
                    # Official latest edition is promulgated but NOT yet effective on as_of.
                    if m_eff <= as_of and len(o_hist_dates) >= 2 and m_prom and o_hist_dates[-2] == m_prom:
                        status = "in_force"
                        reason = "official_match_pre_effective_amendment"
                        pending_amendment = {
                            "promulgated": o_prom,
                            "effective": o_eff,
                            "official_law_id": off["law_id"],
                            "official_url": off["detail_url"],
                        }
                    elif m_eff == o_eff:
                        status = "undetermined"
                        reason = "mirror_edition_not_yet_effective"
                        errata.append({
                            "kind": "upstream_date_discrepancy",
                            "path": path,
                            "title": title,
                            "mirror_promulgated": m_prom,
                            "mirror_effective": m_eff,
                            "official_promulgated": o_prom,
                            "official_effective": o_eff,
                            "official_law_id": off["law_id"],
                            "official_url": off["detail_url"],
                            "detail": (
                                f"镜像收录版本施行日期（{m_eff}）晚于基准日（{as_of}），尚未生效。"
                            ),
                        })
                    else:
                        status = "undetermined"
                        reason = "pre_effective_amendment_unverified"
                        errata.append({
                            "kind": "upstream_date_discrepancy",
                            "path": path,
                            "title": title,
                            "mirror_promulgated": m_prom,
                            "mirror_effective": m_eff,
                            "official_promulgated": o_prom,
                            "official_effective": o_eff,
                            "official_law_id": off["law_id"],
                            "official_url": off["detail_url"],
                            "detail": (
                                f"国家行政法规库最新版将于 {o_eff} 施行（晚于基准日 {as_of}），"
                                f"但镜像版本（公布 {m_prom or '未载'} / 施行 {m_eff}）未能与官方前一版本历史日期核对一致。"
                            ),
                        })
                elif m_eff == o_eff:
                    status = "in_force"
                    reason = "official_match_exact_effective"
                elif m_eff > o_eff:
                    status = "undetermined"
                    reason = "date_discrepancy_mirror_newer"
                    errata.append({
                        "kind": "upstream_date_discrepancy",
                        "path": path,
                        "title": title,
                        "mirror_promulgated": m_prom,
                        "mirror_effective": m_eff,
                        "official_promulgated": o_prom,
                        "official_effective": o_eff,
                        "official_law_id": off["law_id"],
                        "official_url": off["detail_url"],
                        "detail": (
                            f"镜像施行日期（{m_eff}）晚于国家行政法规库记录（{o_eff}），"
                            f"需核对文本版本与公布日期（镜像公布 {m_prom or '未载'} vs 官方公布 {o_prom or '未载'}）。"
                        ),
                    })
                else:  # m_eff < o_eff and o_eff <= as_of
                    o_hist = int(off.get("history_count") or 0)
                    if m_prom and o_prom and m_prom == o_prom:
                        status = "undetermined"
                        reason = "date_discrepancy_same_edition"
                        errata.append({
                            "kind": "upstream_date_discrepancy",
                            "path": path,
                            "title": title,
                            "mirror_promulgated": m_prom,
                            "mirror_effective": m_eff,
                            "official_promulgated": o_prom,
                            "official_effective": o_eff,
                            "official_law_id": off["law_id"],
                            "official_url": off["detail_url"],
                            "detail": (
                                f"公布日期一致（{m_prom}），但镜像施行日期（{m_eff}）与国家行政法规库（{o_eff}）不一致。"
                            ),
                        })
                    elif o_hist == 1:
                        status = "undetermined"
                        reason = "date_discrepancy_single_edition"
                        errata.append({
                            "kind": "upstream_date_discrepancy",
                            "path": path,
                            "title": title,
                            "mirror_promulgated": m_prom,
                            "mirror_effective": m_eff,
                            "official_promulgated": o_prom,
                            "official_effective": o_eff,
                            "official_law_id": off["law_id"],
                            "official_url": off["detail_url"],
                            "detail": (
                                f"国家行政法规库仅载 1 个历史版本（无后续修订），但镜像日期（公布 {m_prom or '未载'} / 施行 {m_eff}）"
                                f"与官方记录（公布 {o_prom or '未载'} / 施行 {o_eff}）存在口径差异，按 Fail-Closed 标为待核。"
                            ),
                        })
                    else:
                        status = "amended"
                        reason = "mirror_superseded_by_official"
                        errata.append({
                            "kind": "stale_version_in_mirror",
                            "path": path,
                            "title": title,
                            "mirror_promulgated": m_prom,
                            "mirror_effective": m_eff,
                            "official_promulgated": o_prom,
                            "official_effective": o_eff,
                            "official_law_id": off["law_id"],
                            "official_url": off["detail_url"],
                            "detail": (
                                f"国家行政法规库已收录更新修订版（公布 {o_prom or '未载'} / 施行 {o_eff}），"
                                f"镜像仍停留在 {m_eff} 版。"
                            ),
                        })
            elif (not o_eff) and o_prom and (
                (m_prom and m_prom == o_prom) or ((not m_prom) and m_eff == o_prom)
            ):
                if o_prom > as_of or (m_eff and m_eff > as_of):
                    status = "undetermined"
                    reason = "mirror_edition_not_yet_effective"
                    errata.append({
                        "kind": "upstream_date_discrepancy",
                        "path": path,
                        "title": title,
                        "mirror_promulgated": m_prom,
                        "mirror_effective": m_eff,
                        "official_promulgated": o_prom,
                        "official_effective": o_eff,
                        "official_law_id": off["law_id"],
                        "official_url": off["detail_url"],
                        "detail": (
                            f"官方未载施行日且公布日一致（{o_prom}），但公布日或镜像施行日（{m_eff or '空'}）晚于基准日（{as_of}），"
                            f"按 Fail-Closed 标为待核。"
                        ),
                    })
                else:
                    status = "in_force"
                    reason = "official_match_promulgated_date"
            else:
                status = "undetermined"
                reason = "missing_comparable_date"
                errata.append({
                    "kind": "upstream_date_discrepancy",
                    "path": path,
                    "title": title,
                    "mirror_promulgated": m_prom,
                    "mirror_effective": m_eff,
                    "official_promulgated": o_prom,
                    "official_effective": o_eff,
                    "official_law_id": off["law_id"],
                    "official_url": off["detail_url"],
                    "detail": (
                        f"缺少可比对的有效日期（镜像公布/施行：{m_prom or '空'}/{m_eff or '空'}；"
                        f"官方公布/施行：{o_prom or '空'}/{o_eff or '空'}）。"
                    ),
                })
        else:
            # Not matched to any official in-force MOJ entry
            if mirror_marked_repealed:
                status = "repealed"
                reason = "mirror_repeal_confirmed"
            elif path in repeal_map:
                rep_info = repeal_map[path]
                status = "repealed"
                reason = "official_repeal_missing_in_mirror"
                if not repealed_on:
                    repealed_on = rep_info["repealed_on"]
                if not repealed_by:
                    repealed_by = rep_info["repealed_by"]
                errata.append({
                    "kind": "missing_repeal_marker_in_mirror",
                    "path": path,
                    "title": title,
                    "repealed_on": repealed_on,
                    "repealed_by": repealed_by,
                    "source": rep_info["source"],
                    "detail": (
                        f"已于 {repealed_on} 由{repealed_by}废止，但固定镜像未标注已废止（Verified-against={item['verified_against'] or '空'}）。"
                    ),
                })
            else:
                status = "undetermined"
                reason = "absent_from_official_no_repeal_marker"

        # Assign per-version status chronologically
        versions_final: list[dict[str, Any]] = []
        n_vers = len(item["versions"])
        for idx, v in enumerate(item["versions"]):
            v_status = _version_status(v["kind"], is_last=idx + 1 == n_vers, status=status)
            versions_final.append({
                **v,
                "version_status": v_status,
            })

        instruments_out.append({
            "path": path,
            "title": title,
            "short_title": item["short_title"],
            "status": status,
            "reconciliation_reason": reason,
            "mirror_state": mirror_state,
            "has_readme": item["has_readme"],
            "has_toc": item["has_toc"],
            "has_preface": item["has_preface"],
            "has_full_text": item["has_full_text"],
            "article_count": item["article_count"],
            "body_files_count": item["body_files_count"],
            "attachments": item["attachments"],
            "body_sha256": item["body_sha256"],
            "tree_sha256": item["tree_sha256"],
            "issuer": item["issuer"],
            "doc_no": item["doc_no"],
            "promulgated": m_prom,
            "effective": m_eff,
            "last_amended": item["last_amended"],
            "repealed_on": repealed_on,
            "repealed_by": repealed_by,
            "repealed_by_path": repealed_by_path,
            "date_source": item["date_source"],
            "verified_against": item["verified_against"],
            "version_count": len(versions_final),
            "statutory_basis": item["statutory_basis"],
            "official_match": official_match,
            "pending_amendment": pending_amendment,
            "versions": versions_final,
        })

    # Official MOJ entries absent from the pinned mirror
    official_only: list[dict[str, Any]] = []
    for row in sorted(official_rows, key=lambda r: int(r["serial"])):
        if row["law_id"] in matched_law_ids:
            continue
        prom = row.get("promulgated", "")
        eff = row.get("effective", "")
        effective_as_of = _is_effective_as_of(row, as_of)
        if eff and eff > as_of:
            gap_kind = "official_only_not_yet_effective"
            timing_note = (
                f"公布于镜像冻结日（{MIRROR_CUTOFF_DATE}）之后"
                if (prom and prom > MIRROR_CUTOFF_DATE)
                else f"公布于镜像冻结日（{MIRROR_CUTOFF_DATE}）前"
            )
            detail_msg = (
                f"将于 {eff} 起施行（晚于基准日 {as_of}，尚未生效；{timing_note}，公布 {prom or '未载'}）。"
            )
        elif prom and prom > MIRROR_CUTOFF_DATE:
            gap_kind = "official_only_post_pause"
            detail_msg = f"公布于镜像冻结日（{MIRROR_CUTOFF_DATE}）之后，固定镜像尚未收录。"
        else:
            gap_kind = "official_only_pre_pause"
            detail_msg = (
                f"国家行政法规库列为现行有效（公布 {prom or '未载'} / 施行 {eff or '未载'}），"
                "但固定镜像 `行政法规/` 下未检出同名目录。"
            )
        entry = {
            "serial": int(row["serial"]),
            "law_id": row["law_id"],
            "title": row["title"],
            "promulgated": prom,
            "effective": eff,
            "effective_as_of": effective_as_of,
            "history_count": int(row.get("history_count") or 0),
            "detail_url": row["detail_url"],
            "gap_kind": gap_kind,
        }
        official_only.append(entry)
        errata.append({
            "kind": gap_kind,
            "path": "",
            "title": row["title"],
            "official_law_id": row["law_id"],
            "official_promulgated": prom,
            "official_effective": eff,
            "official_url": row["detail_url"],
            "detail": detail_msg,
        })

    errata.sort(key=lambda e: (e["kind"], e.get("path", ""), e.get("title", "")))

    counts = _compute_counts(instruments_out, official_rows, official_only, errata, as_of=as_of)

    if official_catalog_meta is None:
        official_catalog_meta = {
            "name": "国家行政法规库",
            "source_url": CATALOG_URL,
            "portal_url": PORTAL_URL,
            "snapshot_date": as_of,
            "file": "corpus/catalog/moj_xzfg_20261212.csv",
            "sha256": "",
            "total": len(official_rows),
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "as_of": as_of,
        "mirror": {
            "repo": MIRROR_REPO,
            "commit": mirror_commit,
            "scope": SCOPE,
            "cutoff_date": MIRROR_CUTOFF_DATE,
        },
        "official_catalog": official_catalog_meta,
        "aliases": {k: alias_map[k] for k in sorted(alias_map)},
        "counts": counts,
        "instruments": instruments_out,
        "official_only": official_only,
        "errata": errata,
    }


def _compute_counts(
    instruments: list[dict[str, Any]],
    official_rows: list[dict[str, str]],
    official_only: list[dict[str, Any]],
    errata: list[dict[str, Any]],
    *,
    as_of: str = AS_OF,
) -> dict[str, Any]:
    by_status = {s: 0 for s in VALID_STATUSES}
    by_mirror_state = {s: 0 for s in VALID_MIRROR_STATES}
    by_reason: dict[str, int] = collections.Counter()
    errata_by_kind: dict[str, int] = collections.Counter()
    versions_by_kind: dict[str, int] = collections.Counter()

    with_readme = 0
    without_readme_single_version = 0
    without_readme_multi_version = 0
    with_full_text = 0
    with_preface = 0
    with_statutory_basis = 0
    pending_verification = 0
    pending_amendments = 0
    archived_versions_total = 0
    archived_text_versions = 0
    archived_repeal_events = 0

    for inst in instruments:
        by_status[inst["status"]] += 1
        by_mirror_state[inst["mirror_state"]] += 1
        by_reason[inst["reconciliation_reason"]] += 1
        if inst["has_readme"]:
            with_readme += 1
        elif inst["version_count"] <= 1:
            without_readme_single_version += 1
        else:
            without_readme_multi_version += 1
        if inst["has_full_text"]:
            with_full_text += 1
        if inst["has_preface"]:
            with_preface += 1
        if inst["statutory_basis"]:
            with_statutory_basis += 1
        if inst["verified_against"].startswith("pending"):
            pending_verification += 1
        if inst.get("pending_amendment") is not None:
            pending_amendments += 1
        archived_versions_total += inst["version_count"]
        for v in inst["versions"]:
            v_kind = v.get("kind") or "unknown"
            versions_by_kind[v_kind] += 1
            if v_kind == "repeal":
                archived_repeal_events += 1
            else:
                archived_text_versions += 1

    for e in errata:
        errata_by_kind[e["kind"]] += 1

    official_effective_as_of = sum(1 for row in official_rows if _is_effective_as_of(row, as_of))

    return {
        "mirror_directories": len(instruments),
        "archived_versions_total": archived_versions_total,
        "archived_text_versions": archived_text_versions,
        "archived_repeal_events": archived_repeal_events,
        "archived_versions_by_kind": dict(sorted(versions_by_kind.items())),
        "with_readme": with_readme,
        "without_readme": len(instruments) - with_readme,
        "without_readme_single_version": without_readme_single_version,
        "without_readme_multi_version": without_readme_multi_version,
        "with_full_text": with_full_text,
        "with_preface": with_preface,
        "with_statutory_basis": with_statutory_basis,
        "pending_verification": pending_verification,
        "pending_amendments": pending_amendments,
        "by_status": by_status,
        "by_mirror_state": by_mirror_state,
        "by_reconciliation_reason": dict(sorted(by_reason.items())),
        "official_total": len(official_rows),
        "official_effective_as_of": official_effective_as_of,
        "official_not_yet_effective_as_of": len(official_rows) - official_effective_as_of,
        "official_matched": len(official_rows) - len(official_only),
        "official_only": len(official_only),
        "errata_by_kind": dict(sorted(errata_by_kind.items())),
    }


def build_lockfile_from_mirror(
    mirror: Path,
    moj_csv: Path = MOJ_CATALOG_PATH,
    *,
    commit: str = PINNED_COMMIT,
) -> dict[str, Any]:
    """Verify the pinned mirror checkout, scan all `行政法规/` directories, and reconcile."""
    verify_pinned_mirror(mirror, scopes=(SCOPE,), commit=commit)
    official_rows = load_moj_catalog(moj_csv)
    moj_sha256 = sha256(moj_csv.read_bytes()).hexdigest()

    xzfg_root = mirror / SCOPE
    if not xzfg_root.is_dir():
        raise ValueError(f"Missing {SCOPE}/ directory in mirror checkout: {mirror}")

    history_by_dir = batch_git_directory_history(mirror, scope=SCOPE, commit=commit)
    directories = sorted((p for p in xzfg_root.iterdir() if p.is_dir()), key=lambda p: p.name)
    mirror_items = [
        _build_mirror_instrument(mirror, d, history_by_dir.get(f"{SCOPE}/{d.name}", []))
        for d in directories
    ]

    try:
        rel_moj = moj_csv.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        rel_moj = moj_csv.as_posix()

    official_meta = {
        "name": "国家行政法规库",
        "source_url": CATALOG_URL,
        "portal_url": PORTAL_URL,
        "snapshot_date": AS_OF,
        "file": rel_moj,
        "sha256": moj_sha256,
        "total": len(official_rows),
    }
    return reconcile_instruments(
        official_rows,
        mirror_items,
        official_catalog_meta=official_meta,
        mirror_commit=commit,
    )


def render_errata_report(lock: dict[str, Any]) -> str:
    """Deterministically render `reports/admin_regs_upstream_errata.md` from lockfile data."""
    c = lock["counts"]
    mirror = lock["mirror"]
    off = lock["official_catalog"]
    by_status = c["by_status"]
    by_reason = c["by_reconciliation_reason"]
    errata = lock["errata"]
    instruments = lock["instruments"]

    by_kind: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for e in errata:
        by_kind[e["kind"]].append(e)

    pending_undetermined = [
        inst for inst in instruments
        if inst["reconciliation_reason"] == "absent_from_official_no_repeal_marker"
    ]
    pending_amendment_insts = [
        inst for inst in instruments
        if inst.get("pending_amendment") is not None
    ]
    v_kinds = c.get("archived_versions_by_kind", {})
    n_exact = by_reason.get("official_match_exact_effective", 0)
    n_prom = by_reason.get("official_match_promulgated_date", 0)
    n_pre_eff = by_reason.get("official_match_pre_effective_amendment", 0)

    lines: list[str] = [
        "# 国务院行政法规全量对账与上游镜像勘误清单（阶段一）",
        "",
        "> 本文件由 `scripts/admin_reg_catalog.py` 根据锁定的官方目录与镜像对账锁文件自动生成，严禁手改。",
        "> 复核命令：`python scripts/admin_reg_catalog.py --check`（离线）或 `python scripts/admin_reg_catalog.py --mirror <CHECKOUT> --check`（含镜像重算）。",
        "",
        "## 一、权威基线与全量对账概览",
        "",
        "| 指标项 | 数值 / 来源 |",
        "| --- | --- |",
        f"| 对账基准日（`as_of`） | `{lock['as_of']}` |",
        (
            f"| 官方目录基线 | [{off['name']}]({off['source_url']})（快照 `{off['file']}`，"
            f"官网共收录 **{off['total']}** 部；截至 `{lock['as_of']}` 已施行 **{c['official_effective_as_of']}** 部，"
            f"已公布待施行 **{c['official_not_yet_effective_as_of']}** 部） |"
        ),
        f"| 官方目录快照 SHA-256 | `{off['sha256']}` |",
        f"| 固定文本镜像基线 | [`lexifina/china-law@{mirror['commit'][:12]}`]({mirror['repo']}/tree/{mirror['commit']}/%E8%A1%8C%E6%94%BF%E6%B3%95%E8%A7%84)（冻结参考日 `{mirror['cutoff_date']}`） |",
        f"| 镜像 `行政法规/` 目录总数 | **{c['mirror_directories']}** 部 |",
        (
            f"| 镜像可回溯实质版本事件 | **{c['archived_versions_total']}** 个（文本版本 **{c['archived_text_versions']}** 个 + "
            f"废止事件 **{c['archived_repeal_events']}** 个；不含纯元信息 `correction` 提交） |"
        ),
        f"| 含 `README.md` / 缺 `README.md` 目录数 | **{c['with_readme']}** / **{c['without_readme']}**（单版本 {c['without_readme_single_version']} 部、多版本 {c['without_readme_multi_version']} 部，已通过 Git commit trailer 补全元数据） |",
        f"| 全文单文件（`全文.md`）/ 含序言（`序言.md`） | **{c['with_full_text']}** / **{c['with_preface']}** |",
        f"| 已提取显式制定依据（`statutory_basis`） | **{c['with_statutory_basis']}** / {c['mirror_directories']} 部 |",
        f"| 上游标记 `Verified-against: pending` 目录数 | **{c['pending_verification']}** 部 |",
        "",
        "> **版本统计口径对照（`1,318` vs 上游 `858` / `1,190`）**：",
        (
            f"> - 本锁文件 **`{c['archived_versions_total']}`** 统计 `行政法规/` 目录下全部非 `correction` 的 Git 历史版本事件"
            f"（`enactment` {v_kinds.get('enactment', 0)} + `amendment` {v_kinds.get('amendment', 0)} + "
            f"`revision` {v_kinds.get('revision', 0)} + `administrative regulation` {v_kinds.get('administrative regulation', 0)} + "
            f"`repeal` {v_kinds.get('repeal', 0)}；其中正文版本 **{c['archived_text_versions']}** 个）。"
        ),
        "> - 上游 [`COVERAGE.md`](https://github.com/lexifina/china-law/blob/8cfb75cfc5f3fb8a27e225d57c8d5203f5c9c90f/COVERAGE.md) 所列 **`858 / 862`**（99.5%）仅统计国家法律法规数据库（`flk.npc.gov.cn` 2026-11-19 清单，另注 5 条尚未生效计在总量外）；同页另注国家行政法规库（`xzfg.moj.gov.cn`）现行目录历史版本基数为 **`1,190`**（对应 604 部现行收录）。固定镜像同时汇集了上述历史修订、已废止文本与第三方补录，因此版本事件总数高于单一数据库基数。",
        "",
        "### 四态效力量化统计（Fail-Closed，按 `as_of` 判定）",
        "",
        "| 规范状态（`status`） | 目录数 | 说明 |",
        "| --- | ---: | --- |",
        (
            f"| `in_force` | {by_status['in_force']} | 唯一匹配官方目录且在基准日 `{lock['as_of']}` 现行有效："
            f"施行日精确一致 {n_exact} 部、官方未载施行日按公布日一致 {n_prom} 部、"
            f"官方已公布待施行新版而旧版在基准日仍有效 {n_pre_eff} 部 |"
        ),
        f"| `amended` | {by_status['amended']} | 匹配官方目录且官方已施行更新修订版（镜像滞后） |",
        f"| `repealed` | {by_status['repealed']} | 镜像已明确标废，或有权威废止文号确认（缺镜像废止标记项见下表） |",
        f"| `undetermined` | {by_status['undetermined']} | Fail-Closed 兜底：无官方现行匹配且无镜像废止标记、或存在日期/废止状态冲突 |",
        "",
        "### 对账原因细分（`reconciliation_reason`）",
        "",
        "| 对账原因 | 目录数 |",
        "| --- | ---: |",
    ]
    for reason, cnt in sorted(by_reason.items()):
        lines.append(f"| `{reason}` | {cnt} |")

    def _section_errata(title: str, kind: str, intro: str) -> None:
        items = by_kind.get(kind, [])
        lines.extend(["", f"## {title}（{len(items)} 项）", "", intro, ""])
        if not items:
            lines.append("（无检出项）")
            return
        lines.extend([
            "| 法规名称 | 镜像路径 / 官方 LawID | 详情说明 |",
            "| --- | --- | --- |",
        ])
        for it in items:
            ref = f"`{it['path']}`" if it.get("path") else f"LawID `{it.get('official_law_id', '')}`"
            if it.get("path") and it.get("official_law_id"):
                ref = f"`{it['path']}` / LawID `{it['official_law_id']}`"
            detail = it["detail"].replace("|", "\\|")
            lines.append(f"| {it['title']} | {ref} | {detail} |")

    _section_errata(
        "二、镜像缺废止标记（`missing_repeal_marker_in_mirror`）",
        "missing_repeal_marker_in_mirror",
        "以下行政法规已由国务院令或全国人大法律明文废止，但固定镜像未标注废止（可向上游 `lexifina/china-law` 提勘误）：",
    )
    _section_errata(
        "三、镜像版本滞后于官方修订（`stale_version_in_mirror`）",
        "stale_version_in_mirror",
        "以下行政法规在国家行政法规库中已有更新修订版本，镜像仍停留于旧版（`status = amended`）：",
    )
    _section_errata(
        "四、日期口径差异（`upstream_date_discrepancy`）",
        "upstream_date_discrepancy",
        "以下行政法规在固定镜像与国家行政法规库之间存在施行日期或公布日期口径差异（按 Fail-Closed 记为 `undetermined` 待人工复核）：",
    )
    _section_errata(
        "五、镜像标废与官方现行冲突（`repeal_conflict_with_official`）",
        "repeal_conflict_with_official",
        "以下行政法规在固定镜像中标示已废止，但国家行政法规库仍列为现行有效（按 Fail-Closed 记为 `undetermined`）：",
    )
    _section_errata(
        "六、官方已施行但镜像未收录——冻结日前缺口（`official_only_pre_pause`）",
        "official_only_pre_pause",
        f"以下行政法规公布日期不晚于镜像冻结参考日（`{mirror['cutoff_date']}`）且截至 `{lock['as_of']}` 已施行，但镜像 `行政法规/` 下未检出：",
    )
    _section_errata(
        "七、官方已施行但镜像未收录——冻结日后新规（`official_only_post_pause`）",
        "official_only_post_pause",
        f"以下行政法规公布日期晚于镜像冻结参考日（`{mirror['cutoff_date']}`）且截至 `{lock['as_of']}` 已施行，属于正常的时间窗差异：",
    )
    _section_errata(
        "八、官方已公布但截至基准日尚未施行的新规（`official_only_not_yet_effective`）",
        "official_only_not_yet_effective",
        f"以下行政法规虽已被国家行政法规库收录，但施行日期晚于基准日 `{lock['as_of']}`（尚未生效，不纳入阶段二现行法规静态体检）：",
    )

    lines.extend([
        "",
        f"## 九、已公布待施行新版（基准日旧版仍现行有效）（{len(pending_amendment_insts)} 项）",
        "",
        f"以下行政法规的官方最新修订版施行日期晚于基准日 `{lock['as_of']}`，镜像所存前版在 `{lock['as_of']}` 仍为现行有效文本（`status = in_force`，`reconciliation_reason = official_match_pre_effective_amendment`），阶段二应按现行法规纳入体检并提示即将生效的修订：",
        "",
    ])
    if pending_amendment_insts:
        lines.extend([
            "| 镜像路径 | 法规名称 | 镜像现行版（公布 / 施行） | 官方待施行新版（公布 / 施行） |",
            "| --- | --- | --- | --- |",
        ])
        for inst in pending_amendment_insts:
            pa = inst["pending_amendment"]
            lines.append(
                f"| `{inst['path']}` | {inst['title']} | `{inst['promulgated'] or '空'}` / `{inst['effective'] or '空'}` | "
                f"`{pa['promulgated'] or '空'}` / `{pa['effective']}` (LawID `{pa['official_law_id']}`) |"
            )
    else:
        lines.append("（无检出项）")

    lines.extend([
        "",
        f"## 十、镜像未在现行库且无废止标记的待核项（{len(pending_undetermined)} 项）",
        "",
        "以下目录不在国家行政法规库现行 603 部清单中，且镜像自身未标注 `已废止` / `Kind: repeal`；按 Fail-Closed 原则统一标为 `undetermined`（不臆测其现行或废止状态）：",
        "",
    ])
    if pending_undetermined:
        lines.extend([
            "| 镜像路径 | 法规名称 | 镜像施行日 | `Verified-against` |",
            "| --- | --- | --- | --- |",
        ])
        for inst in pending_undetermined:
            lines.append(
                f"| `{inst['path']}` | {inst['title']} | `{inst['effective'] or '空'}` | `{inst['verified_against'] or '—'}` |"
            )
    else:
        lines.append("（无检出项）")

    lines.extend([
        "",
        "## 十一、向上游 `lexifina/china-law` 反馈建议摘要",
        "",
        f"1. **批量补齐缺 `README.md` 目录元数据**：共 {c['without_readme']} 部目录无 `README.md`（其中单版本 {c['without_readme_single_version']} 部、多版本 {c['without_readme_multi_version']} 部）；当前阶段一已通过解析 Git commit trailers（`Promulgated`/`In-force`/`Issuer`/`Doc-No`/`Status`/`Verified-against`）实现无损对账。",
        f"2. **核销 `verify-queue.csv` 待核项**：共 {c['pending_verification']} 部来自第三方镜像的目录仍标示 `Verified-against: pending (verify-queue.csv)`，其中已确认废止项（见第二节）与未在现行库项（见第十节）建议优先向上游核验并补充废止提交。",
        f"3. **同步官方修订与日期口径**：对第三节（{len(by_kind.get('stale_version_in_mirror', []))} 项滞后版本）、第四节（{len(by_kind.get('upstream_date_discrepancy', []))} 项日期差异）及第六节（{len(by_kind.get('official_only_pre_pause', []))} 项冻结日前缺口），待对照国家行政法规库逐一核实后向上游回馈。",
        "",
    ])
    return "\n".join(lines)


def _verify_catalog_links(lock: dict[str, Any], official_rows: list[dict[str, str]]) -> None:
    """Replay the CSV join from the mirror metadata recorded in the lockfile.

    This does not authenticate mirror titles, versions or bodies. That requires
    the pinned checkout and --mirror ... --check.
    """
    if lock.get("aliases") != ALIASES:
        raise ValueError("Lockfile aliases differ from the registered aliases")
    for key in ("instruments", "official_only", "as_of"):
        if key not in lock:
            raise ValueError(f"Missing lockfile field: {key}")
    items = []
    for inst in lock["instruments"]:
        # The directory name is implicit in the path. Raw trailer fields are on
        # each version, independently of its derived version_status.
        latest = inst["versions"][-1] if inst["versions"] else {}
        status = latest.get("mirror_status", "")
        items.append({
            **inst,
            "dir_name": Path(inst["path"]).name,
            "latest_mirror_status": status,
            "mirror_marked_repealed": _marked_repealed(inst["mirror_state"], latest.get("kind", ""), status),
        })

    try:
        replay = reconcile_instruments(official_rows, items, as_of=lock["as_of"])
    except KeyError as exc:
        raise ValueError(f"Missing field for catalog reconciliation: {exc}") from exc

    def check_row(field: str, location: str, actual: Any, expected: Any) -> None:
        # JSON numbers and booleans are distinct even though Python equates 1 and True.
        if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
            raise ValueError(f"Lockfile {field} does not match MOJ catalog at {location}")

    # Both lists have the same length and are sorted by mirror path.
    for inst, expected in zip(lock["instruments"], replay["instruments"], strict=True):
        for field in ("official_match", "pending_amendment"):
            if field not in inst:
                raise ValueError(f"Missing {field} for {inst['path']}")
            check_row(field, inst["path"], inst[field], expected[field])
    expected_only = replay["official_only"]
    if len(lock["official_only"]) != len(expected_only):
        raise ValueError("Lockfile official_only count does not match MOJ catalog")
    for actual, expected in zip(lock["official_only"], expected_only, strict=True):
        check_row("official_only", f"serial {expected['serial']}", actual, expected)


@lru_cache(maxsize=2)
def _canonical_lock_bytes(raw: bytes) -> bytes:
    """Reuse only the canonical encoding of identical bytes, never a mutable lock."""
    return encode_json_bytes(json.loads(raw.decode("utf-8")))


def verify_committed_artifacts(
    *,
    moj_csv: Path = MOJ_CATALOG_PATH,
    lock_path: Path = LOCK_PATH,
    errata_path: Path = ERRATA_REPORT_PATH,
) -> dict[str, Any]:
    """Offline Fail-Closed verification of committed MOJ CSV, lockfile JSON, and errata report."""
    official_rows = load_moj_catalog(moj_csv)
    moj_sha256 = sha256(moj_csv.read_bytes()).hexdigest()

    raw_lock_bytes = lock_path.read_bytes()
    if b"\r\n" in raw_lock_bytes:
        raise ValueError(f"CRLF line endings found in {lock_path.as_posix()}")
    lock = json.loads(raw_lock_bytes.decode("utf-8"))

    if lock.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"Unexpected schema_version: {lock.get('schema_version')!r}")
    if lock.get("mirror", {}).get("commit") != PINNED_COMMIT:
        raise ValueError(f"Unexpected mirror commit: {lock.get('mirror', {}).get('commit')!r}")
    off_meta = lock.get("official_catalog", {})
    if off_meta.get("sha256") != moj_sha256:
        raise ValueError(
            f"MOJ catalog SHA-256 mismatch: lockfile={off_meta.get('sha256')} disk={moj_sha256}"
        )
    if off_meta.get("total") != len(official_rows):
        raise ValueError(f"MOJ catalog total mismatch: lockfile={off_meta.get('total')} disk={len(official_rows)}")

    instruments = lock.get("instruments", [])
    official_only = lock.get("official_only", [])
    errata = lock.get("errata", [])

    # Verify deterministic sorting
    inst_paths = [i["path"] for i in instruments]
    if inst_paths != sorted(inst_paths):
        raise ValueError("Lockfile instruments are not sorted by path")
    if len(inst_paths) != len(set(inst_paths)):
        raise ValueError("Duplicate mirror path in lockfile instruments")
    off_only_serials = [o["serial"] for o in official_only]
    if off_only_serials != sorted(off_only_serials):
        raise ValueError("Lockfile official_only is not sorted by serial")
    errata_keys = [(e["kind"], e.get("path", ""), e.get("title", "")) for e in errata]
    if errata_keys != sorted(errata_keys):
        raise ValueError("Lockfile errata are not sorted deterministically")

    # Verify fail-closed status & version invariants
    for inst in instruments:
        st = inst["status"]
        reason = inst["reconciliation_reason"]
        _verify_version_history(inst)
        if _SUBJECT_DATE_PREFIX_RE.match(inst["title"]):
            raise ValueError(f"Unstripped commit date prefix in title for {inst['path']}: {inst['title']!r}")
        if st not in VALID_STATUSES:
            raise ValueError(f"Invalid status {st!r} for {inst['path']}")
        if inst["mirror_state"] not in VALID_MIRROR_STATES:
            raise ValueError(f"Invalid mirror_state {inst['mirror_state']!r} for {inst['path']}")
        if inst["mirror_state"] == "no_text" and st != "undetermined":
            raise ValueError(f"Fail-closed violation: no_text must be undetermined ({inst['path']})")
        if reason in {
            "repeal_conflict_with_official",
            "date_discrepancy_mirror_newer",
            "date_discrepancy_same_edition",
            "date_discrepancy_single_edition",
            "mirror_edition_not_yet_effective",
            "pre_effective_amendment_unverified",
            "missing_comparable_date",
            "ambiguous_official_match",
            "absent_from_official_no_repeal_marker",
        } and st != "undetermined":
            raise ValueError(f"Fail-closed violation: {reason} must be undetermined ({inst['path']})")
        if reason == "official_match_pre_effective_amendment" and (
            st != "in_force" or inst.get("pending_amendment") is None
        ):
            raise ValueError(f"Invalid pre-effective amendment record for {inst['path']}")
        for v in inst["versions"]:
            if v["version_status"] not in VALID_STATUSES:
                raise ValueError(f"Invalid version_status {v['version_status']!r} in {inst['path']}")

    _verify_catalog_links(lock, official_rows)

    # Verify recomputed counts match committed counts exactly
    expected_counts = _compute_counts(
        instruments,
        official_rows,
        official_only,
        errata,
        as_of=lock.get("as_of", AS_OF),
    )
    if lock.get("counts") != expected_counts:
        raise ValueError(f"Lockfile counts out of sync: expected {expected_counts}, got {lock.get('counts')}")

    # Verify canonical byte-for-byte JSON formatting
    if _canonical_lock_bytes(raw_lock_bytes) != raw_lock_bytes:
        raise ValueError(f"Lockfile formatting differs from canonical encoder: {lock_path.as_posix()}")

    # Verify errata report matches lockfile byte-for-byte
    expected_report = render_errata_report(lock).encode("utf-8")
    actual_report = errata_path.read_bytes()
    if b"\r\n" in actual_report:
        raise ValueError(f"CRLF line endings found in {errata_path.as_posix()}")
    if actual_report != expected_report:
        raise ValueError(f"Out-of-date errata report: {errata_path.as_posix()}")

    return lock


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mirror", type=Path, help="Path to pinned read-only lexifina/china-law checkout")
    parser.add_argument("--moj-csv", type=Path, default=MOJ_CATALOG_PATH, help="Official MOJ catalog CSV path")
    parser.add_argument("--lock-output", type=Path, default=LOCK_PATH, help="Lockfile JSON output path")
    parser.add_argument("--report-output", type=Path, default=ERRATA_REPORT_PATH, help="Errata report Markdown output path")
    parser.add_argument("--write", action="store_true", help="Write lockfile and errata report")
    parser.add_argument("--check", action="store_true", help="Verify committed lockfile and errata report")
    args = parser.parse_args()

    if args.write and args.check:
        raise ValueError("Cannot combine --write and --check")

    if args.mirror:
        lock = build_lockfile_from_mirror(args.mirror, args.moj_csv)
        lock_bytes = encode_json_bytes(lock)
        report_bytes = render_errata_report(lock).encode("utf-8")
        if args.write:
            args.lock_output.parent.mkdir(parents=True, exist_ok=True)
            args.report_output.parent.mkdir(parents=True, exist_ok=True)
            args.lock_output.write_bytes(lock_bytes)
            args.report_output.write_bytes(report_bytes)
            c = lock["counts"]
            print(
                f"Wrote {args.lock_output.as_posix()} and {args.report_output.as_posix()} "
                f"({c['mirror_directories']} mirror dirs, {c['archived_versions_total']} versions, "
                f"official={c['official_total']}, status={c['by_status']})."
            )
            return 0
        if args.check:
            if args.lock_output.read_bytes() != lock_bytes:
                raise ValueError(f"Out-of-date lockfile vs mirror: {args.lock_output.as_posix()}")
            if args.report_output.read_bytes() != report_bytes:
                raise ValueError(f"Out-of-date errata report vs mirror: {args.report_output.as_posix()}")
            verify_committed_artifacts(
                moj_csv=args.moj_csv,
                lock_path=args.lock_output,
                errata_path=args.report_output,
            )
            c = lock["counts"]
            print(
                f"Mirror + offline check passed ({c['mirror_directories']} mirror dirs, "
                f"{c['archived_versions_total']} versions, {c['official_total']} official entries)."
            )
            return 0
        sys.stdout.buffer.write(lock_bytes)
        return 0

    if args.check:
        lock = verify_committed_artifacts(
            moj_csv=args.moj_csv,
            lock_path=args.lock_output,
            errata_path=args.report_output,
        )
        c = lock["counts"]
        print(
            f"Admin regulations lockfile offline check passed "
            f"({c['mirror_directories']} mirror dirs, {c['archived_versions_total']} versions, "
            f"{c['official_total']} official entries, status={c['by_status']})."
        )
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
