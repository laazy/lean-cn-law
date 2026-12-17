#!/usr/bin/env python3
"""Deterministic Z3 Numeric, Penalty, Ratio, Boundary & Period Sweep for ALL 584 Active
State Council Administrative Regulations (M3.4 Expansion).

Reuses the hardened numeric parser (`scripts/legal_numeric_parse.py`), Z3 solver core
(`scripts/national_z3_sweep.py`), and MOJ-reconciled lockfile loader
(`scripts/admin_reg_catalog.py` + `scripts/admin_reg_batch_audit.py`) across all 584
`status == "in_force"` State Council administrative regulations (22,155 numbered articles,
33,156 numbered paragraphs, plus 22 unnumbered regulations with 2,379 text lines) in the
pinned verbatim mirror `lexifina/china-law@8cfb75cfc5f3fb8a27e225d57c8d5203f5c9c90f`.

Sweeps all four statutory defect classes via exact integer/rational Z3 arithmetic:
  - Class A (`class_a_penalty_inversion`): threshold ceiling/floor inversions, severity-tier
    inversions, and missing small-base zero-fallback inversions;
  - Class B (`class_b_integer_ratio_unsat`): discrete integer seat/member/quorum ratio
    unsatisfiability (and constructive satisfiability checks for odd-count/ratio panels);
  - Class C (`class_c_boundary_gap_overlap`): strict-inequality boundary gaps and substantive
    inclusive boundary overlaps (auto-filtering explicit `X和不满X` and `以下不包括本数` guards);
  - Class D (`class_d_age_period_limitation`): age overlaps, duration/lead-time unsats,
    legacy 15-day administrative reconsideration clashes vs. Administrative Reconsideration Law
    (2023) Art. 20 (60-day floor; `法律` only), and legacy 15-day direct administrative litigation
    clashes vs. Administrative Litigation Law (2017) Art. 46 (6-month floor; `法律` only).

Usage:
  python3 scripts/admin_regs_z3_sweep.py --mirror <path-to-china-law> --write
  python3 scripts/admin_regs_z3_sweep.py --mirror <path-to-china-law> --check
  python3 scripts/admin_regs_z3_sweep.py --check
  python3 scripts/admin_regs_z3_sweep.py --check-committed
"""

from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from fractions import Fraction
import io
import json
from math import ceil, floor
import pathlib
import re
import subprocess
import sys
from typing import Any

try:
    import z3  # type: ignore[import-untyped]
except ImportError:  # pragma: no cover - guarded for environments without z3
    z3 = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import admin_reg_batch_audit as arba  # noqa: E402
import admin_reg_catalog as arc  # noqa: E402
from legal_numeric_parse import (  # noqa: E402
    CN_INT_N,
    CN_N,
    comparison_patterns,
    comparison_value_pattern,
    parse_cn_number,
    parse_comparison_number,
)
import national_z3_sweep as z3s  # noqa: E402
from parsers import ARTICLE_LABEL, article_label, article_parts, parse_article_label  # noqa: E402


PINNED_COMMIT = z3s.PINNED_COMMIT
AS_OF_DATE = arc.AS_OF  # "2026-12-12"
SCHEMA_VERSION = "cnlaw.admin_regs_z3_sweep.v1"
GITHUB_MIRROR_BLOB_BASE = z3s.GITHUB_MIRROR_BLOB_BASE
LEAN_MODULE = "CnLaw.Findings.AdminRegsZ3Discoveries"
LEAN_FILE = "CnLaw/Findings/AdminRegsZ3Discoveries.lean"

OUT_DIR = ROOT / "results" / "admin_regs_z3"
OUT_JSON = OUT_DIR / "z3_findings.json"
OUT_CSV = OUT_DIR / "z3_findings.csv"
OUT_REPORT = ROOT / "reports" / "admin_regs_z3_audit.md"
BATCH_SUMMARY_PATH = ROOT / "results" / "admin_regs" / "summary.json"

EXPECTED_LIVE_ADMIN_REGS = 584
DIRECT_LITIGATION_FLOOR_DAYS = 180  # Conservative lower bound for statutory 6 months

FINDING_DISTRIBUTIONS = {
    "by_defect_class": "defect_class",
    "by_kind": "kind",
    "by_taxonomy": "taxonomy",
    "by_domain": "domain",
    "by_basis": "basis",
}

CSV_COLUMNS = [
    "id",
    "family",
    "kind",
    "basis",
    "taxonomy",
    "reviewStatus",
    "defect_class",
    "domain",
    "reg_short_title",
    "effective_date",
    "citation_zh",
    "provision_id",
    "official_url",
    "words",
    "target_citation",
    "z3_status",
    "z3_witness",
    "inversion_or_conflict_band",
    "explanation_zh",
    "explanation_en",
    "amendment_hint_zh",
    "lean_decl",
    "lean_file",
    "as_of",
]

# Domain grouping for clear human reporting across all 584 State Council regulations
REG_DOMAIN_OVERRIDES: dict[str, str] = {
    "互联网信息服务管理办法": "数字与电信监管",
    "电信条例": "数字与电信监管",
    "卫星地面接收设施接收外国卫星传送电视节目管理办法": "数字与电信监管",
    "有线电视管理暂行办法": "数字与电信监管",
    "两用物项出口管制条例": "出口管制与宏观经济",
    "统计法实施条例": "出口管制与宏观经济",
    "国有资产评估管理办法": "出口管制与宏观经济",
    "证券公司监督管理条例": "金融与货币监管",
    "人民币管理条例": "金融与货币监管",
    "金融违法行为处罚办法": "金融与货币监管",
    "消费者权益保护法实施条例": "市场秩序与价格监管",
    "价格违法行为行政处罚规定": "市场秩序与价格监管",
    "价格管理条例": "市场秩序与价格监管",
    "广告管理条例": "市场秩序与价格监管",
    "世界博览会标志保护条例": "知识产权与文体广电",
    "特殊标志管理条例": "知识产权与文体广电",
    "著作权法实施条例": "知识产权与文体广电",
    "信息网络传播权保护条例": "知识产权与文体广电",
    "公共文化体育设施条例": "知识产权与文体广电",
    "博物馆条例": "知识产权与文体广电",
    "法规汇编编辑出版管理规定": "知识产权与文体广电",
    "道路运输条例": "交通与航空安全",
    "飞行基本规则": "交通与航空安全",
    "民用航空器适航管理条例": "交通与航空安全",
    "海上航行警告和航行通告管理规定": "交通与航空安全",
    "渔港水域交通安全管理条例": "交通与航空安全",
    "地质灾害防治条例": "应急与生态环境",
    "危险废物经营许可证管理办法": "应急与生态环境",
    "防汛条例": "应急与生态环境",
    "水生野生动物保护实施条例": "应急与生态环境",
    "陆生野生动物保护实施条例": "应急与生态环境",
    "野生药材资源保护管理条例": "应急与生态环境",
    "海洋倾废管理条例": "应急与生态环境",
    "防止拆船污染环境管理条例": "应急与生态环境",
    "风景名胜区条例": "应急与生态环境",
    "核材料管制条例": "应急与生态环境",
    "民用核设施安全监督管理条例": "应急与生态环境",
    "麻醉药品和精神药品管理条例": "卫生健康与民生保障",
    "血液制品管理条例": "卫生健康与民生保障",
    "医疗用毒性药品管理办法": "卫生健康与民生保障",
    "尘肺病防治条例": "卫生健康与民生保障",
    "殡葬管理条例": "卫生健康与民生保障",
    "学校卫生工作条例": "卫生健康与民生保障",
    "幼儿园管理条例": "卫生健康与民生保障",
    "城市市容和环境卫生管理条例": "城乡建设与社会治安",
    "城市节约用水管理规定": "城乡建设与社会治安",
    "村庄和集镇规划建设管理条例": "城乡建设与社会治安",
    "废旧金属收购业治安管理办法": "城乡建设与社会治安",
    "中国公民往来台湾地区管理办法": "城乡建设与社会治安",
    "出境入境边防检查条例": "城乡建设与社会治安",
}

# Verified pure Lean 4.36.0 proofs in CnLaw/Findings/AdminRegsZ3Discoveries.lean
LEAN_PROVED_MAP: dict[tuple[str, str, str], str] = {
    # Class A: Threshold ceiling & floor inversions
    ("互联网信息服务管理办法", "19", "penalty-inversion"): f"{LEAN_MODULE}.internetInfo_art19_telecom_art69_ceiling_inversion",
    ("电信条例", "69", "penalty-inversion"): f"{LEAN_MODULE}.internetInfo_art19_telecom_art69_ceiling_inversion",
    ("电信条例", "67", "penalty-inversion"): f"{LEAN_MODULE}.telecom_art67_art68_ceiling_inversion",
    ("电信条例", "68", "penalty-inversion"): f"{LEAN_MODULE}.telecom_art67_art68_ceiling_inversion",
    ("电信条例", "70", "penalty-inversion"): f"{LEAN_MODULE}.telecom_art70_ceiling_inversion",
    ("两用物项出口管制条例", "42", "penalty-inversion"): f"{LEAN_MODULE}.dualUseExport_art42_ceiling_inversion",
    ("统计法实施条例", "54", "penalty-inversion"): f"{LEAN_MODULE}.statisticsReg_art54_ceiling_inversion",
    ("证券公司监督管理条例", "84", "penalty-inversion"): f"{LEAN_MODULE}.securitiesFirm_art84_ceiling_inversion",
    ("证券公司监督管理条例", "86", "penalty-inversion"): f"{LEAN_MODULE}.securitiesFirm_art86_art87_ceiling_inversion",
    ("证券公司监督管理条例", "87", "penalty-inversion"): f"{LEAN_MODULE}.securitiesFirm_art86_art87_ceiling_inversion",
    ("道路运输条例", "74", "penalty-inversion"): f"{LEAN_MODULE}.roadTransport_art74_floor_inversion",
    # Class A: Severity-tier & zero-fallback inversions
    ("麻醉药品和精神药品管理条例", "82", "penalty-inversion"): f"{LEAN_MODULE}.narcotics_art82_severity_complete_inversion",
    ("麻醉药品和精神药品管理条例", "81", "penalty-inversion"): f"{LEAN_MODULE}.narcotics_art81_zero_fallback_complete_inversion",
    ("消费者权益保护法实施条例", "50", "penalty-inversion"): f"{LEAN_MODULE}.consumerReg_art50_zero_fallback_inversion",
    ("殡葬管理条例", "68", "penalty-inversion"): f"{LEAN_MODULE}.funeralReg_art68_zero_fallback_complete_inversion",
    ("价格违法行为行政处罚规定", "4", "penalty-inversion"): f"{LEAN_MODULE}.pricePenalty_arts4_to_10_complete_inversion",
    ("价格违法行为行政处罚规定", "5", "penalty-inversion"): f"{LEAN_MODULE}.pricePenalty_arts4_to_10_complete_inversion",
    ("价格违法行为行政处罚规定", "6", "penalty-inversion"): f"{LEAN_MODULE}.pricePenalty_arts4_to_10_complete_inversion",
    ("价格违法行为行政处罚规定", "7", "penalty-inversion"): f"{LEAN_MODULE}.pricePenalty_arts4_to_10_complete_inversion",
    ("价格违法行为行政处罚规定", "8", "penalty-inversion"): f"{LEAN_MODULE}.pricePenalty_arts4_to_10_complete_inversion",
    ("价格违法行为行政处罚规定", "9", "penalty-inversion"): f"{LEAN_MODULE}.pricePenalty_arts4_to_10_complete_inversion",
    ("价格违法行为行政处罚规定", "10", "penalty-inversion"): f"{LEAN_MODULE}.pricePenalty_arts4_to_10_complete_inversion",
    ("血液制品管理条例", "34", "penalty-inversion"): f"{LEAN_MODULE}.bloodProducts_art34_art39_complete_inversion",
    ("血液制品管理条例", "39", "penalty-inversion"): f"{LEAN_MODULE}.bloodProducts_art34_art39_complete_inversion",
    ("血液制品管理条例", "37", "penalty-inversion"): f"{LEAN_MODULE}.bloodProducts_art37_zero_fallback_inversion",
    ("人民币管理条例", "39", "penalty-inversion"): f"{LEAN_MODULE}.rmbReg_arts39_40_43_complete_inversion",
    ("人民币管理条例", "40", "penalty-inversion"): f"{LEAN_MODULE}.rmbReg_arts39_40_43_complete_inversion",
    ("人民币管理条例", "43", "penalty-inversion"): f"{LEAN_MODULE}.rmbReg_arts39_40_43_complete_inversion",
    ("博物馆条例", "39", "penalty-inversion"): f"{LEAN_MODULE}.museumReg_art39_art40_complete_inversion",
    ("博物馆条例", "40", "penalty-inversion"): f"{LEAN_MODULE}.museumReg_art39_art40_complete_inversion",
    ("水生野生动物保护实施条例", "26", "penalty-inversion"): f"{LEAN_MODULE}.wildlifeReg_zero_catch_inversion",
    ("陆生野生动物保护实施条例", "32", "penalty-inversion"): f"{LEAN_MODULE}.wildlifeReg_zero_catch_inversion",
    ("世界博览会标志保护条例", "11", "penalty-inversion"): f"{LEAN_MODULE}.specialMarks_zero_fallback_inversion",
    ("特殊标志管理条例", "16", "penalty-inversion"): f"{LEAN_MODULE}.specialMarks_zero_fallback_inversion",
    # Financial Penalty Measures (1999) Arts. 7-28 complete-interval inversion family
    **{
        ("金融违法行为处罚办法", str(a), "penalty-inversion"): f"{LEAN_MODULE}.financialPenalty_zero_fallback_complete_inversion"
        for a in (7, 9, 10, 11, 13, 14, 15, 16, 17, 18, 21, 22, 26, 27, 28)
    },
    # Class C: Boundary gaps & inclusive overlaps
    ("危险废物经营许可证管理办法", "23", "boundary-gap"): f"{LEAN_MODULE}.hazWaste_art23_exact_100k_gap",
    ("道路运输条例", "63", "boundary-gap"): f"{LEAN_MODULE}.roadTransport_art63_exact_threshold_gaps",
    ("飞行基本规则", "72", "boundary-gap"): f"{LEAN_MODULE}.flightRules_art72_exact_8km_visibility_gap",
    ("地质灾害防治条例", "4", "boundary-overlap"): f"{LEAN_MODULE}.geologicalDisaster_art4_all_six_boundaries_overlap",
    ("公共文化体育设施条例", "31", "boundary-overlap"): f"{LEAN_MODULE}.publicCultureSports_art31_overlap_at_5000",
    ("著作权法实施条例", "36", "boundary-overlap"): f"{LEAN_MODULE}.copyrightReg_art36_networkReg_art18_art19_floor_overlap_at_50k",
    ("信息网络传播权保护条例", "18", "boundary-overlap"): f"{LEAN_MODULE}.copyrightReg_art36_networkReg_art18_art19_floor_overlap_at_50k",
    ("信息网络传播权保护条例", "19", "boundary-overlap"): f"{LEAN_MODULE}.copyrightReg_art36_networkReg_art18_art19_floor_overlap_at_50k",
}

RECONSIDERATION_LEAN_DECL = f"{LEAN_MODULE}.adminReg_reconsideration_15day_clashes_with_art20"
DIRECT_LITIGATION_LEAN_DECL = f"{LEAN_MODULE}.adminReg_direct_litigation_15day_clashes_with_art46"

# Flagship findings showcased in full detail in Section 3 of reports/admin_regs_z3_audit.md
FLAGSHIP_SPOTLIGHT_KEYS: tuple[tuple[str, str, str], ...] = (
    ("互联网信息服务管理办法", "19", "penalty-inversion"),
    ("两用物项出口管制条例", "42", "penalty-inversion"),
    ("道路运输条例", "74", "penalty-inversion"),
    ("统计法实施条例", "54", "penalty-inversion"),
    ("证券公司监督管理条例", "84", "penalty-inversion"),
    ("麻醉药品和精神药品管理条例", "82", "penalty-inversion"),
    ("麻醉药品和精神药品管理条例", "81", "penalty-inversion"),
    ("消费者权益保护法实施条例", "50", "penalty-inversion"),
    ("殡葬管理条例", "68", "penalty-inversion"),
    ("价格违法行为行政处罚规定", "5", "penalty-inversion"),
    ("血液制品管理条例", "34", "penalty-inversion"),
    ("人民币管理条例", "40", "penalty-inversion"),
    ("博物馆条例", "39", "penalty-inversion"),
    ("陆生野生动物保护实施条例", "32", "penalty-inversion"),
    ("地质灾害防治条例", "4", "boundary-overlap"),
    ("飞行基本规则", "72", "boundary-gap"),
    ("危险废物经营许可证管理办法", "23", "boundary-gap"),
    ("道路运输条例", "63", "boundary-gap"),
    ("公共文化体育设施条例", "31", "boundary-overlap"),
    ("著作权法实施条例", "36", "boundary-overlap"),
    ("废旧金属收购业治安管理办法", "12", "period-limitation-clash"),
    ("国有资产评估管理办法", "33", "period-limitation-clash"),
    ("城市市容和环境卫生管理条例", "40", "litigation-limitation-clash"),
    ("防汛条例", "46", "litigation-limitation-clash"),
)


def _domain_for(short_title: str) -> str:
    return REG_DOMAIN_OVERRIDES.get(short_title, "综合行政管理")


def _reg_slug(path: str) -> str:
    """Stable deterministic ASCII slug for administrative regulation provision IDs."""
    return z3s.canonical_finding_id(f"admin_reg_path|{path}")


def _provision_url(art: Any, para: Any | None = None) -> str:
    url = z3s.loaded_article_url(art)
    if getattr(art, "article_no", None) == 0 and para is not None and getattr(para, "line_no", 0):
        return f"{url}#L{para.line_no}"
    return url


def _format_reg_citation(short_title: str, eff: str, art_no: Any, para: Any | None = None, item_no: int | None = None) -> str:
    eff_tag = f"（{eff}）" if eff else ""
    if art_no == 0:
        if para is not None and getattr(para, "line_no", 0):
            return f"《{short_title}》{eff_tag}全文（第{para.line_no}行）"
        return f"《{short_title}》{eff_tag}全文"
    art_lbl = article_label(art_no)
    if para is None:
        return f"《{short_title}》{eff_tag}{art_lbl}"
    suffix = f"第（{item_no}）项" if item_no is not None else ""
    return f"《{short_title}》{eff_tag}{art_lbl}第{para.para_no}款{suffix}"


def _format_provision_id(reg_path: str, art_no: Any, para: Any | None = None, item_no: int | None = None) -> str:
    slug = _reg_slug(reg_path)
    if art_no == 0:
        if para is not None and getattr(para, "line_no", 0):
            return f"/cn/admin_reg/{slug}/full/line{para.line_no}"
        return f"/cn/admin_reg/{slug}/full"
    base = f"/cn/admin_reg/{slug}/art{art_no}"
    if para is None:
        return base
    if item_no is not None:
        return f"{base}/p{para.para_no}/i{item_no}"
    return f"{base}/p{para.para_no}"


# ---------------------------------------------------------------------------
# Pinned Mirror Loader (584 Active State Council Administrative Regulations)
# ---------------------------------------------------------------------------


def verify_mirror_head(mirror: pathlib.Path, *, commit: str = PINNED_COMMIT) -> None:
    """Verify pinned mirror HEAD matches the exact audited commit."""
    head = subprocess.check_output(
        ["git", "-C", str(mirror), "rev-parse", "HEAD"],
        text=True,
        encoding="utf-8",
    ).strip()
    if head != commit:
        raise ValueError(f"Expected china-law commit {commit}, got {head}")


def load_active_admin_regs(
    mirror: pathlib.Path,
    *,
    lock_path: pathlib.Path = arc.LOCK_PATH,
    max_workers: int = 16,
) -> tuple[list[arba.AdminRegRecord], dict[str, Any], str, str]:
    """Load all 584 in_force State Council regulations + verbatim upper-law deadline anchors."""
    verify_mirror_head(mirror, commit=PINNED_COMMIT)
    lock = arc.verify_committed_artifacts(lock_path=lock_path)

    xzfy_path = mirror / "法律" / "行政复议法" / "第020条.md"
    xzss_path = mirror / "法律" / "行政诉讼法" / "第046条.md"
    if not xzfy_path.is_file():
        raise ValueError(f"Missing upper-law anchor: {xzfy_path}")
    if not xzss_path.is_file():
        raise ValueError(f"Missing upper-law anchor: {xzss_path}")
    xzfy_art20 = xzfy_path.read_text(encoding="utf-8")
    xzss_art46 = xzss_path.read_text(encoding="utf-8")

    in_force_items = [inst for inst in lock["instruments"] if inst["status"] == "in_force"]

    def _load_one(inst: dict[str, Any]) -> arba.AdminRegRecord:
        reg_dir = mirror / inst["path"]
        if not reg_dir.is_dir():
            raise ValueError(f"Missing mirror directory for in_force regulation: {inst['path']}")
        art_map, dups, is_unnum, raw_full = arba._parse_admin_reg_articles(
            mirror, reg_dir, inst["short_title"]
        )
        return arba.AdminRegRecord(
            path=inst["path"],
            title=inst["title"],
            short_title=inst["short_title"],
            status=inst["status"],
            reconciliation_reason=inst["reconciliation_reason"],
            effective=inst["effective"],
            promulgated=inst["promulgated"],
            issuer=inst["issuer"],
            doc_no=inst["doc_no"],
            has_full_text=inst["has_full_text"],
            has_pending_amendment=inst.get("pending_amendment") is not None,
            body_sha256=inst["body_sha256"],
            statutory_basis=inst.get("statutory_basis", []),
            articles=art_map,
            duplicate_articles=dups,
            is_unnumbered=is_unnum,
            raw_text_full=raw_full,
        )

    if max_workers > 1:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            admin_regs = list(pool.map(_load_one, in_force_items))
    else:
        admin_regs = [_load_one(inst) for inst in in_force_items]

    return admin_regs, lock, xzfy_art20, xzss_art46


# ---------------------------------------------------------------------------
# Z3 Solver Extensions (Reusing national_z3_sweep Core Solvers)
# ---------------------------------------------------------------------------


def z3_solve_direct_litigation_clash(
    special_days: int,
    general_floor_days: int = DIRECT_LITIGATION_FLOOR_DAYS,
) -> dict[str, Any]:
    """Use Z3 Optimize to check direct administrative litigation deadline clash vs.
    Administrative Litigation Law (2017) Art. 46 (6-month floor; `法律另有规定的除外`)."""
    z = z3s.require_z3()
    day = z.Int("litigation_day")
    opt_min = z.Optimize()
    opt_min.add(special_days < general_floor_days, day > special_days, day <= general_floor_days)
    opt_min.minimize(day)
    if z3s._checked_status(opt_min, f"direct litigation min ({special_days}, {general_floor_days})") != z.sat:
        return {"clash_sat": False}
    min_day = int(opt_min.model()[day].as_long())

    opt_max = z.Optimize()
    opt_max.add(special_days < general_floor_days, day > special_days, day <= general_floor_days)
    opt_max.maximize(day)
    ctx = f"direct litigation max ({special_days}, {general_floor_days})"
    if z3s._checked_status(opt_max, ctx) != z.sat:
        raise RuntimeError(f"Z3 unexpected unsat for {ctx}")
    max_day = int(opt_max.model()[day].as_long())
    return {
        "clash_sat": True,
        "min_conflict_day": min_day,
        "max_conflict_day": max_day,
        "conflict_window_days": max_day - min_day + 1,
    }


def z3_verify_discrete_panel_sat(
    *,
    label: str,
    rule_kind: str,
) -> dict[str, Any]:
    """Constructively verify via Z3 Int that discrete committee/quorum rules in admin regs are SAT."""
    z = z3s.require_z3()
    sol = z.Solver()
    if rule_kind == "shanghai_shipping_council":
        vp, d = z.Ints("vice_presidents directors")
        total = 1 + vp + d
        sol.add(vp >= 1, vp <= 2, d >= 5, d <= 7, total % 2 == 1)
        st = z3s._checked_status(sol, f"class_b sat {label}")
        if st != z.sat:
            return {"sat": False}
        m = sol.model()
        vp_v, d_v = int(m[vp].as_long()), int(m[d].as_long())
        return {"sat": True, "witness": {"chair": 1, "vice_chairs": vp_v, "directors": d_v, "total": 1 + vp_v + d_v}}
    if rule_kind == "medical_accident_panel":
        n, k = z.Ints("panel_size core_experts")
        sol.add(n >= 1, n % 2 == 1, k >= 0, k <= n, 2 * k >= n)
        st = z3s._checked_status(sol, f"class_b sat {label}")
        if st != z.sat:
            return {"sat": False}
        m = sol.model()
        return {"sat": True, "witness": {"panel_size": int(m[n].as_long()), "core_experts": int(m[k].as_long())}}
    if rule_kind == "organ_transplant_ethics":
        n, spec, yes = z.Ints("members transplant_specialists approvals")
        sol.add(n >= 4, spec >= 1, 4 * spec <= n, yes >= 0, yes <= n, 3 * yes >= 2 * n)
        st = z3s._checked_status(sol, f"class_b sat {label}")
        if st != z.sat:
            return {"sat": False}
        m = sol.model()
        return {
            "sat": True,
            "witness": {
                "members": int(m[n].as_long()),
                "transplant_specialists": int(m[spec].as_long()),
                "approvals": int(m[yes].as_long()),
            },
        }
    if rule_kind == "plan_eia_review_group":
        n, exp = z.Ints("group_size experts")
        sol.add(n >= 2, exp >= 1, exp <= n, 2 * exp >= n)
        st = z3s._checked_status(sol, f"class_b sat {label}")
        if st != z.sat:
            return {"sat": False}
        m = sol.model()
        return {"sat": True, "witness": {"group_size": int(m[n].as_long()), "experts": int(m[exp].as_long())}}
    raise ValueError(f"Unknown panel rule_kind: {rule_kind}")


def z3_solve_geological_tier_overlaps() -> dict[str, Any]:
    """Use Z3 Int to verify all 6 boundary overlaps in Geological Disaster Prevention Reg Art. 4."""
    z = z3s.require_z3()
    death_boundaries = [3, 10, 30]
    loss_boundaries_wan = [100, 500, 1000]
    overlaps: list[dict[str, Any]] = []

    death_tiers = [
        ("小型", lambda d: d <= 3),
        ("中型", lambda d: z.And(d >= 3, d <= 10)),
        ("大型", lambda d: z.And(d >= 10, d <= 30)),
        ("特大型", lambda d: d >= 30),
    ]
    for (t1, p1), (t2, p2), bval in zip(death_tiers, death_tiers[1:], death_boundaries):
        d = z.Int("deaths")
        sol = z.Solver()
        sol.add(d >= 0, p1(d), p2(d))
        if z3s._checked_status(sol, f"geological death overlap {bval}") == z.sat:
            overlaps.append({"metric": "deaths", "value": int(sol.model()[d].as_long()), "tiers": [t1, t2]})

    loss_tiers = [
        ("小型", lambda l: l <= 100),
        ("中型", lambda l: z.And(l >= 100, l <= 500)),
        ("大型", lambda l: z.And(l >= 500, l <= 1000)),
        ("特大型", lambda l: l >= 1000),
    ]
    for (t1, p1), (t2, p2), bval in zip(loss_tiers, loss_tiers[1:], loss_boundaries_wan):
        l = z.Int("loss_wan")
        sol = z.Solver()
        sol.add(l >= 0, p1(l), p2(l))
        if z3s._checked_status(sol, f"geological loss overlap {bval}") == z.sat:
            overlaps.append({"metric": "direct_loss_wan", "value": int(sol.model()[l].as_long()), "tiers": [t1, t2]})

    # Verify patched half-open partition [0,3), [3,10), [10,30), [30,∞) has zero pairwise overlap (UNSAT)
    d = z.Int("d_patch")
    patched_death = [d < 3, z.And(d >= 3, d < 10), z.And(d >= 10, d < 30), d >= 30]
    patch_disjoint = True
    for i in range(len(patched_death)):
        for j in range(i + 1, len(patched_death)):
            s = z.Solver()
            s.add(d >= 0, patched_death[i], patched_death[j])
            if z3s._checked_status(s, f"geological patch disjoint {i}-{j}") != z.unsat:
                patch_disjoint = False

    return {
        "overlap_count": len(overlaps),
        "overlaps": overlaps,
        "patch_disjoint_verified": patch_disjoint,
    }


# ---------------------------------------------------------------------------
# Class A Extension Helpers (Zero-Catch Wildlife + Monotone Threshold Check)
# ---------------------------------------------------------------------------


_WILDLIFE_ZERO_RE = re.compile(r"(?:没有|无)(?:捕获物|猎获物)")
_UPPER_THRESHOLD_PROP_RE = re.compile(rf"(?:违法所得|违法经营额|货值金额)在?{z3s.AMT_RE}以上")


def scan_admin_class_a_sentence(sent: str) -> tuple[list[dict[str, Any]], int, int]:
    """Run hardened `national_z3_sweep.scan_class_a_sentence`, plus:
    1) Wildlife zero-catch fallback (`没有捕获物`/`没有猎获物`);
    2) Monotone verification of `处固定罚款，违法所得在X以上的，处N倍罚款` clauses
       (e.g. Human Genetic Resources Reg Arts. 36/39/41/42);
    3) Consolidation of multiple fixed sub-tiers inside the same `没有违法所得` clause
       so one article paragraph is never double-counted."""
    invs, mono_cnt, clamped_cnt = z3s.scan_class_a_sentence(sent)

    # Check wildlife zero-catch zero-fallback (`没有捕获物` / `没有猎获物`)
    if not invs and clamped_cnt == 0 and _WILDLIFE_ZERO_RE.search(sent):
        props = z3s.extract_prop_fines(sent)
        fixes = z3s.extract_fixed_fines(sent)
        if props and fixes:
            for f_lo, f_hi, fs, fe, f_raw in fixes:
                fc = z3s._clause_context(sent, fs, f_raw)
                if z3s.PERSONAL_ACTOR_RE.search(fc) or not _WILDLIFE_ZERO_RE.search(fc):
                    continue
                unit_props = [
                    pr for pr in props
                    if not z3s.PERSONAL_ACTOR_RE.search(z3s._clause_context(sent, pr[2], pr[4]))
                ]
                if not unit_props:
                    continue
                p_lo, p_hi, ps, pe, p_raw = min(unit_props, key=lambda pr: abs(pr[2] - fs))
                res = z3s.z3_solve_penalty_inversion(
                    mode="zero_fallback",
                    threshold_fen=0,
                    fix_lo_fen=f_lo,
                    fix_hi_fen=f_hi,
                    prop_lo=p_lo,
                    prop_hi=p_hi,
                )
                if res["has_inversion"]:
                    invs.append(
                        {
                            "subkind": "zero_fallback_inversion",
                            "mode": "zero_fallback",
                            "threshold_fen": 0,
                            "fix_lo_fen": f_lo,
                            "fix_hi_fen": f_hi,
                            "prop_lo": p_lo,
                            "prop_hi": p_hi,
                            "fix_raw": f_raw,
                            "prop_raw": p_raw,
                            "fix_clause": fc.strip(),
                            "prop_clause": z3s._clause_context(sent, ps, p_raw).strip(),
                            "sentence": sent.strip(),
                            "z3": res,
                        }
                    )
                else:
                    mono_cnt += 1

    # Verify monotone clauses where the threshold sits on the proportional clause (`违法所得在100万元以上的`)
    if not invs and mono_cnt == 0 and clamped_cnt == 0:
        props = z3s.extract_prop_fines(sent)
        fixes = z3s.extract_fixed_fines(sent)
        if props and fixes:
            for p_lo, p_hi, ps, pe, p_raw in props:
                pc = z3s._clause_context(sent, ps, p_raw)
                if z3s.PERSONAL_ACTOR_RE.search(pc):
                    continue
                m_thr = _UPPER_THRESHOLD_PROP_RE.search(pc)
                if not m_thr:
                    continue
                thr_fen = z3s.parse_yuan_fen(m_thr.group(1), m_thr.group(2))
                if thr_fen is None:
                    continue
                unit_fixes = [
                    fx for fx in fixes
                    if not z3s.PERSONAL_ACTOR_RE.search(z3s._clause_context(sent, fx[2], fx[4]))
                ]
                if not unit_fixes:
                    continue
                f_lo, f_hi, fs, fe, f_raw = min(unit_fixes, key=lambda fx: abs(fx[2] - ps))
                res = z3s.z3_solve_penalty_inversion(
                    mode="threshold_lt",
                    threshold_fen=thr_fen,
                    fix_lo_fen=f_lo,
                    fix_hi_fen=f_hi,
                    prop_lo=p_lo,
                    prop_hi=p_hi,
                )
                if not res["has_inversion"]:
                    mono_cnt += 1

    # Consolidate aggravated sub-clauses inside the same zero-fallback sentence
    # (e.g., `没有违法所得的，处10万元以上100万元以下，情节较重的处100万元以上500万元以下`)
    if len(invs) > 1:
        consolidated: list[dict[str, Any]] = []
        by_subkind: dict[str, dict[str, Any]] = {}
        for inv in invs:
            sk = inv["subkind"]
            if sk == "zero_fallback_inversion" and sk in by_subkind:
                prev = by_subkind[sk]
                prev.setdefault("aggravated_zero_fallback", []).append(
                    {"fix_lo_fen": inv["fix_lo_fen"], "fix_hi_fen": inv["fix_hi_fen"], "fix_raw": inv["fix_raw"]}
                )
            else:
                by_subkind[sk] = inv
                consolidated.append(inv)
        invs = consolidated

    return invs, mono_cnt, clamped_cnt


# ---------------------------------------------------------------------------
# Class C Local Evidence Matcher (Source-Anchored, Zero Unproved Overlaps)
# ---------------------------------------------------------------------------


def _admin_inclusive_overlap_evidence(
    short_title: str,
    art_str: str,
    unit: str,
    val: Fraction,
    full: str,
    lst: list[tuple[str, str, Fraction, int, int, str]],
) -> tuple[list[tuple[str, str, Fraction, int, int, str]], dict[str, Any]] | None:
    """Source-anchored local branch models for inclusive fine overlaps in admin regulations."""
    key = (short_title, art_str, unit, val)
    if key == ("公共文化体育设施条例", "31", "yuan", Fraction(5000)):
        pattern = (
            r"违法所得(?P<hi>5000元以上)的，并处违法所得2倍以上5倍以下的罚款；"
            r"没有违法所得或者违法所得(?P<lo>5000元以下)的，可以处1万元以下的罚款"
        )
        model = {
            "lo_val": Fraction(10000),
            "hi_val": Fraction(25000),
            "lo_floor": Fraction(0),
            "hi_floor": Fraction(10000),
            "lo_modality": "discretionary",
            "hi_modality": "mandatory",
            "conflict_type": "modality_and_ceiling_conflict",
            "exp_zh": (
                "按中国立法技术规范，“以上”“以下”均包含本数。条文对违法所得恰好 5,000 元同时触发两个分支："
                "高档“5000元以上”为必处 2–5 倍罚款（1 万–2.5 万元），低档“5000元以下”为可以处 1 万元以下罚款，"
                "Z3 证成在 x = 5,000 元处处罚性质（必处 vs 可处）、下限（1 万元 vs 0 元）与上限（2.5 万元 vs 1 万元）三重冲突。"
            ),
            "exp_en": (
                "Inclusive boundary overlap at RMB 5,000: both '>= 5,000' (mandatory 2x-5x = RMB 10k-25k) "
                "and '<= 5,000' (discretionary <= RMB 10k) fire simultaneously with conflicting modality, floor, and ceiling."
            ),
            "amend_zh": "将低档“违法所得5000元以下的”修订为不含本数的“违法所得不足5000元的”，使两档严格互斥且上下限单调。",
        }
    elif key in {
        ("著作权法实施条例", "36", "yuan", Fraction(50000)),
        ("信息网络传播权保护条例", "18", "yuan", Fraction(50000)),
        ("信息网络传播权保护条例", "19", "yuan", Fraction(50000)),
    }:
        pattern = (
            r"非法经营额(?P<hi>5万元以上)的，(?:著作权行政管理部门)?可处非法经营额1倍以上5倍以下的罚款；"
            r"没有非法经营额或者非法经营额(?P<lo>5万元以下)的，(?:著作权行政管理部门)?根据情节轻重，可处25万元以下的罚款"
        )
        model = {
            "lo_val": Fraction(0),  # floor at 50k under lower branch (0..250k)
            "hi_val": Fraction(50000),  # floor at 50k under upper branch (50k..250k)
            "lo_floor": Fraction(0),
            "hi_floor": Fraction(50000),
            "lo_ceil": Fraction(250000),
            "hi_ceil": Fraction(250000),
            "lo_modality": "discretionary",
            "hi_modality": "discretionary",
            "conflict_type": "floor_divergence_with_continuous_ceiling",
            "exp_zh": (
                "按立法技术规范，“5万元以上”与“5万元以下”均包含本数 5 万元。虽然两档在 5 万元处的法定上限连续一致（均为 25 万元）且均为“可处”，"
                "但高档一旦决定罚款须适用 1 倍即 5 万元法定下限（[5 万元, 25 万元]），低档则无 5 万元下限（(0 元, 25 万元]），"
                "Z3 证成在非法经营额恰好 5 万元处存在下限口径冲突（5 万元 vs 0 元）。"
            ),
            "exp_en": (
                "Inclusive boundary overlap at RMB 50,000: ceilings agree at RMB 250,000 (both discretionary), "
                "but statutory fine floors diverge (RMB 50,000 under '>= 50k' 1x-5x vs. RMB 0 under '<= 50k' up to 250k)."
            ),
            "amend_zh": "将低档“非法经营额5万元以下的”修订为不含本数的“非法经营额不足5万元的”，消除 5 万元临界点双轨下限重叠。",
        }
    else:
        return None

    for m in re.finditer(pattern, full):
        paired = [
            c
            for c in lst
            if (c[0], c[3], c[4]) in {
                (">=", *m.span("hi")),
                ("<=", *m.span("lo")),
            }
        ]
        if {c[0] for c in paired} == {">=", "<="}:
            return paired, model
    return None


# ---------------------------------------------------------------------------
# Full 584-Regulation Deterministic Z3 Sweep Orchestrator
# ---------------------------------------------------------------------------


_TIER_RANGE_RE = re.compile(
    rf"({CN_N})(亿元|万元|千元|百元|十元|元|人|名|%|万千瓦|兆瓦|亩|公顷|平方米|吨|公里|千米|年|个月|日)以上"
    rf"({CN_N})(亿元|万元|千元|百元|十元|元|人|名|%|万千瓦|兆瓦|亩|公顷|平方米|吨|公里|千米|年|个月|日)以下"
)

_RECONSIDER_SENT_RE = re.compile(
    rf"({CN_INT_N})(?:个工作日|工作日|日|天)(?:内|以内)[，,]?[^。；\n]{{0,48}}?(?:申请|提请|请求|提出)(?:行政)?复议"
)

_DIRECT_LITIGATION_RE = re.compile(
    rf"(?:接到|收到|得知|知道)[^，。；\n]{{0,24}}?之日起({CN_INT_N})(日|天|个月)(?:内|以内)[，,]?"
    rf"[^。；\n]{{0,48}}?(?:直接)?向人民法院(?:起诉|提起(?:行政)?诉讼)"
)

_JOINT_RECON_AND_SUIT_RE = re.compile(
    rf"(?:接到|收到|得知|知道)[^，。；\n]{{0,24}}?之日起({CN_INT_N})(日|天)(?:内|以内)[，,]?"
    rf"[^。；\n]{{0,40}}?(?:申请|提请)(?:行政)?复议[，,]也可以直接向人民法院(?:起诉|提起(?:行政)?诉讼)"
)

_EXPLICIT_EXCL_NOTE_RE = re.compile(r"以下.?不(?:包括|含)本数|以上.?不(?:包括|含)本数")


def _finding_statistics(findings: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    return {
        name: dict(sorted(Counter(f[field] for f in findings).items()))
        for name, field in FINDING_DISTRIBUTIONS.items()
    }


def _lean_info(short_title: str, art_str: str, kind: str) -> tuple[str, str, str]:
    if kind == "period-limitation-clash":
        return ("proved", RECONSIDERATION_LEAN_DECL, LEAN_FILE)
    if kind == "litigation-limitation-clash":
        return ("proved", DIRECT_LITIGATION_LEAN_DECL, LEAN_FILE)
    decl = LEAN_PROVED_MAP.get((short_title, art_str, kind))
    if decl:
        return ("proved", decl, LEAN_FILE)
    return ("mechanical", "", "")


def _check_lean_registration(f: dict[str, Any], errors: list[str]) -> None:
    """Bind every row to the same evidence registry used by the sweep."""
    fid = f.get("id", "")
    title, kind, citation, pid = (
        f.get(key) for key in ("reg_short_title", "kind", "citation_zh", "provision_id")
    )
    if not all(isinstance(v, str) and v for v in (title, kind, citation, pid)):
        errors.append(f"Invalid Lean registration key for {fid}")
        return
    # The first citation is the source; a later cross-law citation is not the key.
    loc = re.match(
        rf"《{re.escape(title)}》(?:（[^）]*）)?({ARTICLE_LABEL}|全文)"
        r"(?=第[0-9]+款|（第[0-9]+行）| × |$)", citation,
    )
    try:
        if loc is None:
            raise ValueError("missing source article")
        art = "0" if loc[1] == "全文" else str(parse_article_label(loc[1]))
    except ValueError:
        errors.append(f"Invalid Lean registration source article for {fid}: {citation!r}")
        return
    # Keep inserted/dotted article identities intact; never match a numeric prefix.
    tail = r"full(?:/line[0-9]+)?" if art == "0" else rf"art{re.escape(art)}(?:/p[0-9]+(?:/i[0-9]+)?)?"
    if not re.fullmatch(r"/cn/admin_reg/[0-9a-f]{12}/" + tail, pid):
        errors.append(f"Lean registration article mismatch for {fid}: {pid!r} vs {art!r}")
        return
    for field, expected in zip(("basis", "lean_decl", "lean_file"), _lean_info(title, art, kind)):
        if f.get(field) != expected:
            errors.append(
                f"Lean registration mismatch for {fid}: {field} must equal {expected!r}, got {f.get(field)!r}"
            )


def run_admin_regs_z3_sweep(mirror: pathlib.Path) -> dict[str, Any]:
    """Execute the deterministic Z3 sweep across all 584 active State Council regulations."""
    z3s.require_z3()
    admin_regs, lock, xzfy_art20, xzss_art46 = load_active_admin_regs(mirror)
    return run_sweep_on_records(
        admin_regs,
        xzfy_art20=xzfy_art20,
        xzss_art46=xzss_art46,
        lock_counts=lock.get("counts", {}),
    )


def run_sweep_on_records(
    admin_regs: list[arba.AdminRegRecord],
    *,
    xzfy_art20: str,
    xzss_art46: str,
    lock_counts: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run all 4 Z3 solver classes on already-loaded AdminRegRecord objects (unit-testable)."""
    z3s.require_z3()

    findings: list[dict[str, Any]] = []
    monotone_rules_verified = 0
    clamped_rules_verified = 0
    explicit_equal_guards_filtered: list[dict[str, Any]] = []
    explicit_boundary_notes_filtered: list[dict[str, Any]] = []
    emergency_or_judicial_filtered: list[dict[str, Any]] = []
    post_reconsideration_suits_filtered: list[dict[str, Any]] = []
    discrete_quorum_verified_sat: list[dict[str, Any]] = []

    numbered_articles_total = 0
    numbered_paragraphs_total = 0
    unnumbered_regs_total = 0
    unnumbered_lines_total = 0

    for r in admin_regs:
        if r.is_unnumbered:
            unnumbered_regs_total += 1
        for ano, art in r.articles.items():
            if ano == 0:
                unnumbered_lines_total += len(art.paragraphs)
            else:
                numbered_articles_total += 1
                numbered_paragraphs_total += len(art.paragraphs)

    # ------------------------------------------------------------------
    # CLASS (a): Penalty inversions (threshold ceiling/floor, severity, zero-fallback)
    # ------------------------------------------------------------------
    for r in admin_regs:
        dom = _domain_for(r.short_title)
        for ano in sorted(r.articles, key=lambda x: article_parts(x) if x != 0 else (0, 0)):
            art = r.articles[ano]
            art_str = str(ano)
            seen_art_keys: set[tuple[Any, ...]] = set()
            for p in art.paragraphs:
                units: list[tuple[int | None, str]] = [(None, p.text)]
                for idx_i, it in enumerate(getattr(p, "items", []) or [], 1):
                    units.append((idx_i, z3s.item_text(it)))
                for item_no, text in units:
                    for sent in re.split(r"(?<=。)", text):
                        if not sent.strip():
                            continue
                        invs, mono_cnt, clamp_cnt = scan_admin_class_a_sentence(sent)
                        monotone_rules_verified += mono_cnt
                        clamped_rules_verified += clamp_cnt
                        for inv in invs:
                            dedup_k = (
                                inv["subkind"],
                                inv["threshold_fen"],
                                inv["fix_lo_fen"],
                                inv["fix_hi_fen"],
                                str(inv["prop_lo"]),
                                str(inv["prop_hi"]),
                            )
                            if dedup_k in seen_art_keys:
                                continue
                            seen_art_keys.add(dedup_k)

                            zr = inv["z3"]
                            wx = zr["witness_x_fen"]
                            assert wx is not None
                            p_lo: Fraction = inv["prop_lo"]
                            p_hi: Fraction = inv["prop_hi"]
                            f_lo: int = inv["fix_lo_fen"]
                            f_hi: int = inv["fix_hi_fen"]
                            thr: int = inv["threshold_fen"]
                            prop_ceil_at_w = p_hi * wx
                            prop_floor_at_w = p_lo * wx
                            agg_extra = inv.get("aggravated_zero_fallback") or []

                            if inv["subkind"] == "threshold_ceiling_inversion":
                                low_sample = thr - 100
                                if zr["ceiling_inversion"]:
                                    band = f"[{z3s.format_yuan_zh(thr)}, {z3s.format_frac_yuan_zh(zr['ceiling_band_upper_fen'])})"
                                    exp_zh = (
                                        f"条文以{z3s.format_yuan_zh(thr)}为定额与倍数罚则分界：基数为{z3s.format_yuan_zh(low_sample)}时适用定额档，"
                                        f"法定罚款上限为{z3s.format_yuan_zh(f_hi)}；基数增至{z3s.format_yuan_zh(wx)}时切换为{z3s.format_rate_zh(p_lo)}至{z3s.format_rate_zh(p_hi)}，"
                                        f"上限反骤降至{z3s.format_frac_yuan_zh(prop_ceil_at_w)}（倒挂{z3s.format_frac_yuan_zh(f_hi - prop_ceil_at_w)}），"
                                        f"整个{band}区间均严格低于低档上限。"
                                    )
                                    exp_en = (
                                        f"Threshold ceiling inversion at {z3s.format_yuan_zh(thr)}: below threshold the fixed cap is "
                                        f"{z3s.format_yuan_zh(f_hi)}, whereas at {z3s.format_yuan_zh(wx)} the {z3s.format_rate_zh(p_hi)} cap drops "
                                        f"to {z3s.format_frac_yuan_zh(prop_ceil_at_w)} across {band}."
                                    )
                                    amend_zh = (
                                        f"方案 A：将分界线由{z3s.format_yuan_zh(thr)}上调至{z3s.format_frac_yuan_zh(zr['ceiling_band_upper_fen'])}（定额上限÷上限倍数）；"
                                        f"方案 B：将定额档改为“不足{z3s.format_yuan_zh(thr)}的，按{z3s.format_yuan_zh(thr)}计算”或将低档上限对齐至{z3s.format_frac_yuan_zh(prop_ceil_at_w)}。"
                                    )
                                else:
                                    # Pure floor inversion (e.g. Road Transport Reg Art. 74)
                                    band = f"[{z3s.format_yuan_zh(thr)}, {z3s.format_frac_yuan_zh(zr['floor_band_upper_fen'])})"
                                    exp_zh = (
                                        f"条文以{z3s.format_yuan_zh(thr)}为定额与倍数罚则分界：基数为{z3s.format_yuan_zh(low_sample)}时适用定额档，"
                                        f"法定最低罚款为{z3s.format_yuan_zh(f_lo)}；基数增至{z3s.format_yuan_zh(wx)}时切换为{z3s.format_rate_zh(p_lo)}至{z3s.format_rate_zh(p_hi)}，"
                                        f"法定最低罚款反由{z3s.format_yuan_zh(f_lo)}降至{z3s.format_frac_yuan_zh(prop_floor_at_w)}（下限倒挂{z3s.format_frac_yuan_zh(f_lo - prop_floor_at_w)}），"
                                        f"整个{band}区间均出现最低罚款倒挂。"
                                    )
                                    exp_en = (
                                        f"Threshold floor inversion at {z3s.format_yuan_zh(thr)}: below threshold the fixed minimum fine is "
                                        f"{z3s.format_yuan_zh(f_lo)}, whereas at {z3s.format_yuan_zh(wx)} the {z3s.format_rate_zh(p_lo)} floor drops "
                                        f"to {z3s.format_frac_yuan_zh(prop_floor_at_w)} across {band}."
                                    )
                                    amend_zh = (
                                        f"将分界线上调至{z3s.format_frac_yuan_zh(zr['floor_band_upper_fen'])}（或将低档最低罚款对齐至{z3s.format_frac_yuan_zh(prop_floor_at_w)}），"
                                        f"使罚款下限与上限在全区间同步单调不降。"
                                    )
                            elif inv["subkind"] == "severity_tier_inversion":
                                upper_str = z3s.format_frac_yuan_zh(zr["ceiling_band_upper_fen"])
                                band = f"[0元, {upper_str})"
                                complete_note = ""
                                if zr["complete_interval_inversion"] and zr["complete_band_upper_fen"] is not None:
                                    complete_note = (
                                        f"；且当违法所得低于{z3s.format_frac_yuan_zh(zr['complete_band_upper_fen'])}时，"
                                        f"“情节严重”档法定最高罚款反严格低于一般档法定最低罚款{z3s.format_yuan_zh(f_lo)}（全区间倒挂）"
                                    )
                                exp_zh = (
                                    f"一般情形法定定额罚款为{z3s.format_yuan_zh(f_lo)}至{z3s.format_yuan_zh(f_hi)}，"
                                    f"而“情节严重”档按违法所得{z3s.format_rate_zh(p_lo)}至{z3s.format_rate_zh(p_hi)}计罚且未设保底兜底；"
                                    f"按字面替换档位理解，当违法所得为{z3s.format_yuan_zh(wx)}时加重档上限反降至{z3s.format_frac_yuan_zh(prop_ceil_at_w)}，"
                                    f"在{band}全区间出现轻重倒挂{complete_note}。"
                                )
                                exp_en = (
                                    f"Severity-tier inversion: general conduct carries fixed fine [{z3s.format_yuan_zh(f_lo)}, {z3s.format_yuan_zh(f_hi)}], "
                                    f"while aggravated conduct uses {z3s.format_rate_zh(p_lo)}-{z3s.format_rate_zh(p_hi)} without a floor; "
                                    f"at {z3s.format_yuan_zh(wx)} the aggravated cap drops to {z3s.format_frac_yuan_zh(prop_ceil_at_w)} across {band}."
                                )
                                amend_zh = (
                                    f"在“情节严重”按比例罚则中增补保底条款：按比例计算低于一般档下限/上限的，按不低于"
                                    f"{z3s.format_yuan_zh(f_lo)}至{z3s.format_yuan_zh(f_hi)}（或取较高者）处罚。"
                                )
                            else:
                                upper_str = z3s.format_frac_yuan_zh(zr["ceiling_band_upper_fen"])
                                band = f"(0元, {upper_str})"
                                base_noun = (
                                    "捕获物"
                                    if "捕获物" in inv["fix_clause"]
                                    else ("猎获物" if "猎获物" in inv["fix_clause"] else "违法所得")
                                )
                                extra_parts: list[str] = []
                                if zr["complete_interval_inversion"] and zr["complete_band_upper_fen"] is not None:
                                    extra_parts.append(
                                        f"且当基数低于{z3s.format_frac_yuan_zh(zr['complete_band_upper_fen'])}时，有基数最高罚反严格低于无基数最低罚{z3s.format_yuan_zh(f_lo)}（全区间倒挂）"
                                    )
                                if agg_extra:
                                    a0 = agg_extra[0]
                                    extra_parts.append(
                                        f"同句无基数“情节较重”档更升至{z3s.format_yuan_zh(a0['fix_lo_fen'])}至{z3s.format_yuan_zh(a0['fix_hi_fen'])}，加剧全区间倒挂"
                                    )
                                extra_zh = ("；" + "；".join(extra_parts)) if extra_parts else ""
                                exp_zh = (
                                    f"条文仅对“无{base_noun}”设定定额罚款"
                                    f"{(z3s.format_yuan_zh(f_lo) + '至') if f_lo > 0 else ''}{z3s.format_yuan_zh(f_hi)}，缺失小额兜底分界；"
                                    f"基数为0元时最高可罚{z3s.format_yuan_zh(f_hi)}，基数为{z3s.format_yuan_zh(wx)}时按{z3s.format_rate_zh(p_hi)}计罚，"
                                    f"法定最高罚款反骤降至{z3s.format_frac_yuan_zh(prop_ceil_at_w)}，{band}全区间严格倒挂{extra_zh}。"
                                )
                                exp_en = (
                                    f"Missing small-base fallback: zero base allows fixed fine up to {z3s.format_yuan_zh(f_hi)} "
                                    f"(floor {z3s.format_yuan_zh(f_lo)}), whereas a base of {z3s.format_yuan_zh(wx)} caps the fine at "
                                    f"{z3s.format_frac_yuan_zh(prop_ceil_at_w)} across {band}."
                                )
                                floor_patch_note = (
                                    f"，并在倍数档同步补充不低于{z3s.format_yuan_zh(f_lo)}的下限保底"
                                    if (f_lo > 0 and p_lo == 0)
                                    else ""
                                )
                                amend_zh = (
                                    f"将定额兜底条件扩充为“没有{base_noun}或者{base_noun}不足{upper_str}的，处"
                                    f"{(z3s.format_yuan_zh(f_lo) + '以上') if f_lo > 0 else ''}{z3s.format_yuan_zh(f_hi)}以下罚款”"
                                    f"{floor_patch_note}，Z3 与 Lean 均验证修补后全区间单调不降。"
                                )

                            basis, ldecl, lfile = _lean_info(r.short_title, art_str, "penalty-inversion")
                            pid = _format_provision_id(r.path, ano, p, item_no)
                            seed = f"admin_z3|class_a|{r.path}|art{art_str}|p{arba._para_id_token(ano, p)}|i{item_no or 0}|{inv['subkind']}|{thr}|{f_lo}|{f_hi}|{p_hi}"
                            witness_obj: dict[str, Any] = {
                                "subkind": inv["subkind"],
                                "base_x_fen": wx,
                                "threshold_fen": thr,
                                "lighter_or_low_floor_fen": f_lo,
                                "lighter_or_low_ceil_fen": f_hi,
                                "heavier_or_high_floor_fen": str(prop_floor_at_w),
                                "heavier_or_high_ceil_fen": str(prop_ceil_at_w),
                                "ceiling_inversion": zr["ceiling_inversion"],
                                "floor_inversion": zr["floor_inversion"],
                                "complete_interval_inversion": zr["complete_interval_inversion"],
                                "patch_monotone_verified": zr["patch_monotone_verified"],
                            }
                            if agg_extra:
                                witness_obj["aggravated_zero_fallback"] = agg_extra
                            findings.append(
                                {
                                    "id": z3s.canonical_finding_id(seed),
                                    "family": "logic",
                                    "kind": "penalty-inversion",
                                    "basis": basis,
                                    "taxonomy": "legislativeDefect",
                                    "reviewStatus": "underReview",
                                    "defect_class": "class_a_penalty_inversion",
                                    "domain": dom,
                                    "reg_short_title": r.short_title,
                                    "effective_date": r.effective,
                                    "citation_zh": _format_reg_citation(r.short_title, r.effective, ano, p, item_no),
                                    "provision_id": pid,
                                    "official_url": _provision_url(art, p),
                                    "words": inv["sentence"],
                                    "target_citation": "",
                                    "z3_status": "sat_counterexample",
                                    "z3_witness": json.dumps(witness_obj, ensure_ascii=False, sort_keys=True),
                                    "inversion_or_conflict_band": band,
                                    "explanation_zh": exp_zh,
                                    "explanation_en": exp_en,
                                    "amendment_hint_zh": amend_zh,
                                    "lean_decl": ldecl,
                                    "lean_file": lfile,
                                    "as_of": AS_OF_DATE,
                                }
                            )

    # ------------------------------------------------------------------
    # CLASS (b): Discrete integer ratio / seat / quorum unsatisfiability
    # ------------------------------------------------------------------
    ratio_pat = re.compile(
        rf"(?:应?多于|比[^，。；]{{0,16}}多|少于|占[^，。；]{{0,16}})[^，。；]{{0,20}}?{z3s.FRAC_RE}(?:至|到){z3s.FRAC_RE}"
    )
    discrete_kw = re.compile(r"(?:代表|候选人|委员|名额|席位|人数|成员|董事|监事|股东|组成人员|理事|专家)")
    for r in admin_regs:
        dom = _domain_for(r.short_title)
        for ano in sorted(r.articles, key=lambda x: article_parts(x) if x != 0 else (0, 0)):
            art = r.articles[ano]
            art_str = str(ano)
            for p in art.paragraphs:
                t = z3s.para_full_text(p)
                if not discrete_kw.search(t):
                    continue
                if re.search(r"罚款|罚金|货值|资金|价款|销售额|营业额|产值|停电|面积|工资|津贴", t):
                    continue
                for m in ratio_pat.finditer(t):
                    f1 = z3s.parse_fraction_groups(m.group(1), m.group(2), m.group(3))
                    f2 = z3s.parse_fraction_groups(m.group(4), m.group(5), m.group(6))
                    if f1 is None or f2 is None or f1 > f2:
                        continue
                    zr = z3s.z3_solve_ratio_unsat(f1, f2, max_n=20)
                    if not zr["unsat_ns"]:
                        continue
                    unsat_ns = zr["unsat_ns"]
                    ns_str = ", ".join(str(x) for x in unsat_ns)
                    band = f"n ∈ {{{ns_str}}}"
                    seed = f"admin_z3|class_b|{r.path}|art{art_str}|p{arba._para_id_token(ano, p)}|{f1}|{f2}"
                    basis, ldecl, lfile = _lean_info(r.short_title, art_str, "integer-unsat")
                    findings.append(
                        {
                            "id": z3s.canonical_finding_id(seed),
                            "family": "logic",
                            "kind": "integer-unsat",
                            "basis": basis,
                            "taxonomy": "legislativeDefect",
                            "reviewStatus": "underReview",
                            "defect_class": "class_b_integer_ratio_unsat",
                            "domain": dom,
                            "reg_short_title": r.short_title,
                            "effective_date": r.effective,
                            "citation_zh": _format_reg_citation(r.short_title, r.effective, ano, p),
                            "provision_id": _format_provision_id(r.path, ano, p),
                            "official_url": _provision_url(art, p),
                            "words": t.strip(),
                            "target_citation": "",
                            "z3_status": "unsat_domain_gap",
                            "z3_witness": json.dumps(
                                {
                                    "ratio_lo": str(f1),
                                    "ratio_hi": str(f2),
                                    "unsat_seats_n": unsat_ns,
                                    "smallest_solvable_n": zr["first_sat_n"],
                                    "smallest_solvable_excess_d": zr["first_sat_d"],
                                    "patch_all_sat_1_to_20": zr["patch_all_sat"],
                                },
                                ensure_ascii=False,
                                sort_keys=True,
                            ),
                            "inversion_or_conflict_band": band,
                            "explanation_zh": f"离散人数比例区间 [{f1}, {f2}] 在 {band} 时自然数域无解。",
                            "explanation_en": f"Discrete integer ratio [{f1}, {f2}] has no integer solution for {band}.",
                            "amendment_hint_zh": "增补小名额离散保底规则，保证全部正整数名额均可满足。",
                            "lean_decl": ldecl,
                            "lean_file": lfile,
                            "as_of": AS_OF_DATE,
                        }
                    )

        # Record Z3-verified satisfiable discrete committee/quorum rules as honest negative controls
        panel_checks = {
            ("上海航运交易所管理规定", "6"): ("shanghai_shipping_council", "理事会 1+1..2+5..7 且总人数为单数"),
            ("医疗事故处理条例", "25"): ("medical_accident_panel", "专家鉴定组人数为单数且主要学科专家不少于 1/2"),
            ("人体器官捐献和移植条例", "18"): ("organ_transplant_ethics", "移植医学专家不超过 1/4 且经 2/3 以上委员同意"),
            ("人体器官捐献和移植条例", "28"): ("organ_transplant_ethics", "活体器官伦理委员会 2/3 以上委员同意"),
            ("规划环境影响评价条例", "18"): ("plan_eia_review_group", "审查小组专家人数不得少于总人数的 1/2"),
        }
        for (reg_name, target_art), (rk, desc) in panel_checks.items():
            if r.short_title != reg_name:
                continue
            for ano in r.articles:
                if str(ano) == target_art:
                    sat_res = z3_verify_discrete_panel_sat(label=f"{reg_name}_art{target_art}", rule_kind=rk)
                    if sat_res["sat"]:
                        discrete_quorum_verified_sat.append(
                            {
                                "reg": reg_name,
                                "article": target_art,
                                "rule": desc,
                                "witness": sat_res["witness"],
                            }
                        )

    # ------------------------------------------------------------------
    # CLASS (c): Boundary gaps & substantive inclusive overlaps
    # ------------------------------------------------------------------
    val_re = comparison_value_pattern("亿元|万元|千元|百元|十元|元|周岁|年|个月|日|天|小时|人|名|倍|%|亩|公顷|平方米|吨|公斤|千克|克|米|公里|千米")

    def _norm_val(m: re.Match[str]) -> tuple[str, Fraction] | None:
        if m.group(1):
            v = parse_comparison_number(m, 1)
            return ("pct", v / 100) if v is not None else None
        if m.group(2) and m.group(3):
            d = parse_comparison_number(m, 2, integer_only=True)
            n = parse_comparison_number(m, 3, integer_only=True)
            return ("pct", n / d) if (d and n is not None) else None
        v = parse_comparison_number(m, 4)
        u = m.group(5)
        if v is None:
            return None
        ym = {"元": 1, "十元": 10, "百元": 100, "千元": 1000, "万元": 10000, "亿元": 100000000}
        if u in ym:
            return ("yuan", v * ym[u])
        if u == "%":
            return ("pct", v / 100)
        if u in ("日", "天"):
            return ("day", v)
        return (u, v)

    comp_patterns = comparison_patterns(val_re)

    for r in admin_regs:
        dom = _domain_for(r.short_title)
        reg_full_text = "\n".join(z3s.article_full_text(a) for a in r.articles.values())
        has_reg_excl_note = bool(_EXPLICIT_EXCL_NOTE_RE.search(reg_full_text))

        for ano in sorted(r.articles, key=lambda x: article_parts(x) if x != 0 else (0, 0)):
            art = r.articles[ano]
            art_str = str(ano)
            full = z3s.article_full_text(art)

            # C1: Strict inequality boundary gaps — check per item when items exist, else per article
            gap_units: list[tuple[Any | None, int | None, str]] = []
            has_items = any(getattr(p, "items", []) for p in art.paragraphs)
            if has_items:
                for p in art.paragraphs:
                    if p.items:
                        for idx_i, it in enumerate(p.items, 1):
                            gap_units.append((p, idx_i, z3s.item_text(it)))
                    else:
                        gap_units.append((p, None, p.text))
            else:
                gap_units.append((art.paragraphs[0] if art.paragraphs else None, None, full))

            seen_gap_keys: set[tuple[Any, ...]] = set()
            for p_obj, item_no, utext in gap_units:
                ucomps: list[tuple[str, str, Fraction, int, int, str]] = []
                for pat, op in comp_patterns:
                    for m in re.finditer(pat, utext):
                        nv = _norm_val(m)
                        if nv is None:
                            continue
                        after = utext[m.end() : m.end() + 12]
                        if re.match(r"(?:的)?(?:罚款|罚金|有期徒刑|拘役|管制|行政拘留|拘留|没收)", after):
                            continue
                        if op == ">=":
                            following = re.compile(rf"{val_re}(?:以下|以内)").match(utext, m.end())
                            if following is not None and _norm_val(following) is not None:
                                continue
                        if op == "<=" and re.search(r"以上$", utext[max(0, m.start() - 4) : m.start()]):
                            continue
                        ucomps.append((op, nv[0], nv[1], m.start(), m.end(), m.group(0)))

                by_uv: dict[tuple[str, Fraction], list[tuple[str, str, Fraction, int, int, str]]] = {}
                for c in ucomps:
                    by_uv.setdefault((c[1], c[2]), []).append(c)

                for (unit, val), lst in sorted(by_uv.items(), key=lambda kv: (kv[0][0], kv[0][1])):
                    ops = {c[0] for c in lst}
                    if ">" in ops and "<" in ops and ">=" not in ops and "<=" not in ops:
                        # Anti-FP guard: explicit `X和不满X` / `X或者不满X` covers equality!
                        lt_toks = [c for c in lst if c[0] == "<"]
                        # A strict comparison operand is not an equality guard.
                        explicit_eq = any(
                            _norm_val(eq) == (unit, val)
                            and not any(
                                c[0] in ("<", ">")
                                and c[3] < eq.end() and eq.start() < c[4]
                                for c in ucomps
                            )
                            for lt in lt_toks
                            for eq in re.compile(rf"{val_re}(?:和|以及|或者|与)$").finditer(
                                utext, 0, lt[3]
                            )
                        )
                        if explicit_eq:
                            explicit_equal_guards_filtered.append(
                                {
                                    "reg": r.short_title,
                                    "article": art_str,
                                    "tokens": [c[5] for c in lst],
                                    "reason": "原文以“X和不满X”显性覆盖等号点，Z3 确认无边界真空，自动滤除。",
                                }
                            )
                            continue

                        gk = (item_no, unit, val)
                        if gk in seen_gap_keys:
                            continue
                        seen_gap_keys.add(gk)

                        zr = z3s.z3_solve_boundary_gap(val)
                        if not zr["gap_sat"]:
                            continue
                        val_disp = (
                            z3s.format_yuan_zh(int(val * 100))
                            if unit == "yuan"
                            else (f"{val * 100}%" if unit == "pct" else f"{val}{unit}")
                        )
                        gt_tok = next(c[5] for c in lst if c[0] == ">")
                        lt_tok = next(c[5] for c in lst if c[0] == "<")
                        basis, ldecl, lfile = _lean_info(r.short_title, art_str, "boundary-gap")
                        seed = f"admin_z3|class_c_gap|{r.path}|art{art_str}|i{item_no or 0}|{unit}|{val}"
                        findings.append(
                            {
                                "id": z3s.canonical_finding_id(seed),
                                "family": "logic",
                                "kind": "boundary-gap",
                                "basis": basis,
                                "taxonomy": "legislativeDefect",
                                "reviewStatus": "underReview",
                                "defect_class": "class_c_boundary_gap_overlap",
                                "domain": dom,
                                "reg_short_title": r.short_title,
                                "effective_date": r.effective,
                                "citation_zh": _format_reg_citation(
                                    r.short_title,
                                    r.effective,
                                    ano,
                                    p_obj if item_no is not None else None,
                                    item_no,
                                ),
                                "provision_id": _format_provision_id(
                                    r.path,
                                    ano,
                                    p_obj if item_no is not None else None,
                                    item_no,
                                ),
                                "official_url": _provision_url(art, p_obj),
                                "words": utext.strip(),
                                "target_citation": "",
                                "z3_status": "sat_counterexample",
                                "z3_witness": json.dumps(
                                    {
                                        "unit": unit,
                                        "uncovered_value": zr["witness"],
                                        "matched_tokens": [c[5] for c in lst],
                                        "patch_gap_free_verified": zr["patch_verified"],
                                    },
                                    ensure_ascii=False,
                                    sort_keys=True,
                                ),
                                "inversion_or_conflict_band": f"x = {val_disp}",
                                "explanation_zh": (
                                    f"条文同一分档对临界值 {val_disp} 同时采用严格大于（“{gt_tok}”）与严格小于（“{lt_tok}”），"
                                    f"Z3 求解证成当 x = {val_disp} 时两分支均不命中，落入字面规范真空。"
                                ),
                                "explanation_en": (
                                    f"Strict inequality gap at {val_disp}: neither '{gt_tok}' ('>') nor '{lt_tok}' ('<') "
                                    f"covers x = {val_disp} (Z3 counterexample verified)."
                                ),
                                "amendment_hint_zh": (
                                    f"将高档“{gt_tok}”修订为含本数“{val_disp}以上”（或将低档“{lt_tok}”修订为“不超过{val_disp}”），"
                                    f"Z3 与 Lean 均验证消除真空且互斥。"
                                ),
                                "lean_decl": ldecl,
                                "lean_file": lfile,
                                "as_of": AS_OF_DATE,
                            }
                        )

            # C2a: Adjacent multi-tier `X以上Y以下` table check (Geological Disaster Reg Art. 4 vs 5 well-drafted peers)
            tier_matches = []
            for m in _TIER_RANGE_RE.finditer(full):
                after = full[m.end() : m.end() + 10]
                if re.match(r"(?:的)?(?:罚款|罚金|拘留|徒刑)", after):
                    continue
                v1 = parse_cn_number(m.group(1))
                v2 = parse_cn_number(m.group(3))
                if v1 is not None and v2 is not None:
                    tier_matches.append((m.group(2), v1, m.group(4), v2, m.group(0)))
            shared_tier_bounds = [
                (tier_matches[i][4], tier_matches[j][4])
                for i in range(len(tier_matches))
                for j in range(len(tier_matches))
                if i != j and tier_matches[i][2] == tier_matches[j][0] and tier_matches[i][3] == tier_matches[j][1]
            ]
            if shared_tier_bounds:
                if has_reg_excl_note:
                    explicit_boundary_notes_filtered.append(
                        {
                            "reg": r.short_title,
                            "article": art_str,
                            "shared_sample": list(shared_tier_bounds[0]),
                            "reason": "同法规已明文规定“以上包括本数，以下不包括本数”，相邻分级区间半开互斥，自动滤除。",
                        }
                    )
                elif r.short_title == "地质灾害防治条例" and art_str == "4":
                    zr_geo = z3_solve_geological_tier_overlaps()
                    basis, ldecl, lfile = _lean_info(r.short_title, art_str, "boundary-overlap")
                    seed = f"admin_z3|class_c_geo_tiers|{r.path}|art{art_str}"
                    findings.append(
                        {
                            "id": z3s.canonical_finding_id(seed),
                            "family": "logic",
                            "kind": "boundary-overlap",
                            "basis": basis,
                            "taxonomy": "legislativeDefect",
                            "reviewStatus": "underReview",
                            "defect_class": "class_c_boundary_gap_overlap",
                            "domain": dom,
                            "reg_short_title": r.short_title,
                            "effective_date": r.effective,
                            "citation_zh": _format_reg_citation(r.short_title, r.effective, ano),
                            "provision_id": _format_provision_id(r.path, ano),
                            "official_url": _provision_url(art),
                            "words": full.strip(),
                            "target_citation": "对照：《生产安全事故报告和调查处理条例》第3条（明文规定“以下不包括本数”）",
                            "z3_status": "sat_counterexample",
                            "z3_witness": json.dumps(zr_geo, ensure_ascii=False, sort_keys=True),
                            "inversion_or_conflict_band": "死亡 3/10/30 人 & 直接经济损失 100/500/1000 万元（全部 6 个临界点）",
                            "explanation_zh": (
                                "《地质灾害防治条例》全 49 条未像《生产安全事故报告和调查处理条例》第 3 条等 5 部同类法规那样规定“以上包括本数、以下不包括本数”。"
                                "按立法技术规范，“以上”“以下”默认均含本数，Z3 证成第 4 条四级灾害分级（特大型/大型/中型/小型）的全部 6 个临界点"
                                "（死亡 3 人、10 人、30 人及直接经济损失 100 万元、500 万元、1000 万元）均同时命中相邻两个应急响应级别。"
                            ),
                            "explanation_en": (
                                "Unlike five sibling disaster regulations that explicitly exclude the upper bound ('以下不包括本数'), "
                                "Geological Disaster Prevention Regulation (49 articles) omits that clause; Z3 proves all 6 grade boundaries "
                                "(3/10/30 deaths and RMB 1M/5M/10M loss) simultaneously match two adjacent emergency tiers."
                            ),
                            "amendment_hint_zh": (
                                "在第 4 条末尾增补第 2 款：“本条所称的‘以上’包括本数，所称的‘以下’不包括本数”，"
                                "Z3 与 Lean 均验证修补后四级分区严格互斥且无真空。"
                            ),
                            "lean_decl": ldecl,
                            "lean_file": lfile,
                            "as_of": AS_OF_DATE,
                        }
                    )

            # C2b: Local branch inclusive fine overlaps (source-anchored evidence)
            art_comps: list[tuple[str, str, Fraction, int, int, str]] = []
            for pat, op in comp_patterns:
                for m in re.finditer(pat, full):
                    nv = _norm_val(m)
                    if nv is None:
                        continue
                    after = full[m.end() : m.end() + 12]
                    if re.match(r"(?:的)?(?:罚款|罚金|有期徒刑|拘役|管制|行政拘留|拘留|没收)", after):
                        continue
                    if op == ">=":
                        following = re.compile(rf"{val_re}(?:以下|以内)").match(full, m.end())
                        if following is not None and _norm_val(following) is not None:
                            continue
                    if op == "<=" and re.search(r"以上$", full[max(0, m.start() - 4) : m.start()]):
                        continue
                    art_comps.append((op, nv[0], nv[1], m.start(), m.end(), m.group(0)))
            by_uv_art: dict[tuple[str, Fraction], list[tuple[str, str, Fraction, int, int, str]]] = {}
            for c in art_comps:
                by_uv_art.setdefault((c[1], c[2]), []).append(c)
            for (unit, val), lst in sorted(by_uv_art.items(), key=lambda kv: (kv[0][0], kv[0][1])):
                ops = {c[0] for c in lst}
                if ">=" in ops and "<=" in ops:
                    ev = _admin_inclusive_overlap_evidence(r.short_title, art_str, unit, val, full, lst)
                    if ev is None:
                        continue
                    paired, model = ev
                    zr = z3s.z3_solve_boundary_overlap(
                        val,
                        lo_val_at_thr=model["lo_val"],
                        hi_val_at_thr=model["hi_val"],
                        lo_modality=model["lo_modality"],
                        hi_modality=model["hi_modality"],
                    )
                    if not zr["substantive_conflict"]:
                        continue
                    val_disp = z3s.format_yuan_zh(int(val * 100)) if unit == "yuan" else f"{val}{unit}"
                    pos = paired[0][3]
                    line_start = full.rfind("\n", 0, pos) + 1
                    line_quote = full[line_start:].split("\n", 1)[0].strip()
                    basis, ldecl, lfile = _lean_info(r.short_title, art_str, "boundary-overlap")
                    seed = f"admin_z3|class_c_ovl|{r.path}|art{art_str}|{unit}|{val}"
                    w_obj: dict[str, Any] = {
                        "unit": unit,
                        "overlap_value": zr["witness"],
                        "matched_tokens": [c[5] for c in paired],
                        "branch_modalities": [model["hi_modality"], model["lo_modality"]],
                        "conflict_type": model["conflict_type"],
                        "hi_floor_yuan": str(model["hi_floor"]),
                        "lo_floor_yuan": str(model["lo_floor"]),
                        "patch_disjoint_verified": zr["patch_verified"],
                    }
                    if "hi_ceil" in model:
                        w_obj["hi_ceil_yuan"] = str(model["hi_ceil"])
                        w_obj["lo_ceil_yuan"] = str(model["lo_ceil"])
                    findings.append(
                        {
                            "id": z3s.canonical_finding_id(seed),
                            "family": "logic",
                            "kind": "boundary-overlap",
                            "basis": basis,
                            "taxonomy": "legislativeDefect",
                            "reviewStatus": "underReview",
                            "defect_class": "class_c_boundary_gap_overlap",
                            "domain": dom,
                            "reg_short_title": r.short_title,
                            "effective_date": r.effective,
                            "citation_zh": _format_reg_citation(r.short_title, r.effective, ano),
                            "provision_id": _format_provision_id(r.path, ano),
                            "official_url": _provision_url(art),
                            "words": line_quote,
                            "target_citation": "",
                            "z3_status": "sat_counterexample",
                            "z3_witness": json.dumps(w_obj, ensure_ascii=False, sort_keys=True),
                            "inversion_or_conflict_band": f"x = {val_disp}",
                            "explanation_zh": model["exp_zh"],
                            "explanation_en": model["exp_en"],
                            "amendment_hint_zh": model["amend_zh"],
                            "lean_decl": ldecl,
                            "lean_file": lfile,
                            "as_of": AS_OF_DATE,
                        }
                    )

    # ------------------------------------------------------------------
    # CLASS (d): Age / period / reconsideration & direct-litigation deadline clashes
    # ------------------------------------------------------------------
    # D1: Cross-article age overlaps (scanned across all 584 regulations)
    for r in admin_regs:
        dom = _domain_for(r.short_title)
        age_entries: list[tuple[str, Any, str, int, str, str]] = []
        for ano, art in r.articles.items():
            full = z3s.article_full_text(art)
            if "周岁" not in full:
                continue
            for pat, op in (
                (rf"(?:年满|已满|满)({CN_INT_N})周岁", ">="),
                (rf"({CN_INT_N})周岁以上", ">="),
                (rf"({CN_INT_N})周岁以下", "<="),
            ):
                for m in re.finditer(pat, full):
                    v = parse_cn_number(m.group(1))
                    if v is not None and v.denominator == 1:
                        line_q = next((ln.strip() for ln in full.splitlines() if m.group(0) in ln), full[:160])
                        age_entries.append((str(ano), ano, op, int(v.numerator), m.group(0), line_q))
        by_age: dict[int, list[tuple[str, Any, str, int, str, str]]] = {}
        for e in age_entries:
            by_age.setdefault(e[3], []).append(e)
        for age_v, elist in sorted(by_age.items()):
            for a_le in [e for e in elist if e[2] == "<="]:
                for a_ge in [e for e in elist if e[2] == ">="]:
                    if a_le[0] == a_ge[0]:
                        continue
                    t_le = z3s.article_full_text(r.articles[a_le[1]])
                    t_ge = z3s.article_full_text(r.articles[a_ge[1]])
                    if not (
                        re.search(r"(?:担任|条件|资格|录用|聘任|任职)", t_le)
                        and re.search(r"(?:免职|退休|终止|辞退|不得担任|解聘)", t_ge)
                    ):
                        continue
                    zr = z3s.z3_solve_age_overlap(0, age_v, age_v)
                    if zr["overlap_sat"]:
                        basis, ldecl, lfile = _lean_info(r.short_title, a_le[0], "age-boundary-overlap")
                        seed = f"admin_z3|class_d_age|{r.path}|art{a_le[0]}|art{a_ge[0]}|{age_v}"
                        findings.append(
                            {
                                "id": z3s.canonical_finding_id(seed),
                                "family": "logic",
                                "kind": "age-boundary-overlap",
                                "basis": basis,
                                "taxonomy": "legislativeDefect",
                                "reviewStatus": "underReview",
                                "defect_class": "class_d_age_period_limitation",
                                "domain": dom,
                                "reg_short_title": r.short_title,
                                "effective_date": r.effective,
                                "citation_zh": f"{_format_reg_citation(r.short_title, r.effective, a_le[1])} × 第{a_ge[0]}条",
                                "provision_id": _format_provision_id(r.path, a_le[1]),
                                "official_url": _provision_url(r.articles[a_le[1]]),
                                "words": f"第{a_le[0]}条：{a_le[5]} / 第{a_ge[0]}条：{a_ge[5]}",
                                "target_citation": f"《{r.short_title}》第{a_ge[0]}条",
                                "z3_status": "sat_counterexample",
                                "z3_witness": json.dumps(
                                    {
                                        "overlap_age_years": zr["witness_age"],
                                        "eligibility_range": [0, age_v],
                                        "dismissal_threshold": age_v,
                                        "patch_disjoint_verified": zr["patch_verified"],
                                    },
                                    ensure_ascii=False,
                                    sort_keys=True,
                                ),
                                "inversion_or_conflict_band": f"age = {age_v}周岁",
                                "explanation_zh": f"任职上限“{a_le[4]}”与免职线“{a_ge[4]}”在 {age_v} 周岁重叠。",
                                "explanation_en": f"Age boundary overlap at {age_v} years across Arts. {a_le[0]} and {a_ge[0]}.",
                                "amendment_hint_zh": f"将任职上限修订为不含本数的“不满{age_v}周岁”。",
                                "lean_decl": ldecl,
                                "lean_file": lfile,
                                "as_of": AS_OF_DATE,
                            }
                        )

    # D3: Legacy Administrative Reconsideration < 60 days vs Administrative Reconsideration Law (2023) Art. 20
    if "六十日内提出行政复议申请" in xzfy_art20 and "超过六十日的除外" in xzfy_art20:
        for r in admin_regs:
            dom = _domain_for(r.short_title)
            for ano in sorted(r.articles, key=lambda x: article_parts(x) if x != 0 else (0, 0)):
                art = r.articles[ano]
                art_str = str(ano)
                seen_rec: set[int] = set()
                for p in art.paragraphs:
                    ptext = z3s.para_full_text(p)
                    if "复议" not in ptext:
                        continue
                    for sent in re.split(r"(?<=[。；\n])", ptext):
                        if "复议" not in sent:
                            continue
                        if re.search(r"(?:人民法院[^。]{0,30}裁定|向[^，。；]{0,20}人民法院申请复议|赔偿义务机关)", sent):
                            emergency_or_judicial_filtered.append(
                                {"reg": r.short_title, "article": art_str, "reason": "司法裁定复议或赔偿程序（非行政复议）"}
                            )
                            continue
                        m_rec = _RECONSIDER_SENT_RE.search(sent)
                        if not m_rec:
                            continue
                        nv = parse_cn_number(m_rec.group(1))
                        if nv is None or nv.denominator != 1:
                            continue
                        special_days = int(nv.numerator)
                        if special_days >= 60:
                            continue
                        # Distinguish emergency pre-event assembly licensing expedited 3-day review
                        if r.short_title == "集会游行示威法实施条例" and art_str == "14":
                            emergency_or_judicial_filtered.append(
                                {
                                    "reg": r.short_title,
                                    "article": art_str,
                                    "days": special_days,
                                    "reason": "对应《集会游行示威法》第13条事前紧急许可3日加急复议轨道（配合提前5日申请制度），非一般滞后条款，自动排除。",
                                }
                            )
                            continue
                        if special_days in seen_rec:
                            continue
                        seen_rec.add(special_days)
                        zr = z3s.z3_solve_reconsideration_clash(special_days, general_days=60)
                        if not zr["clash_sat"]:
                            continue
                        basis, ldecl, lfile = _lean_info(r.short_title, art_str, "period-limitation-clash")
                        seed = f"admin_z3|class_d_reconsider|{r.path}|art{art_str}|{special_days}"
                        findings.append(
                            {
                                "id": z3s.canonical_finding_id(seed),
                                "family": "logic",
                                "kind": "period-limitation-clash",
                                "basis": basis,
                                "taxonomy": "legislativeDefect",
                                "reviewStatus": "underReview",
                                "defect_class": "class_d_age_period_limitation",
                                "domain": dom,
                                "reg_short_title": r.short_title,
                                "effective_date": r.effective,
                                "citation_zh": f"{_format_reg_citation(r.short_title, r.effective, ano, p)} × 《行政复议法》（2024-01-01）第20条",
                                "provision_id": _format_provision_id(r.path, ano, p),
                                "official_url": _provision_url(art, p),
                                "words": sent.strip(),
                                "target_citation": "《行政复议法》第20条第1款",
                                "z3_status": "sat_counterexample",
                                "z3_witness": json.dumps(
                                    {
                                        "special_reg_days": special_days,
                                        "admin_reconsideration_law_days": 60,
                                        "norm_level": "adminRegulation",
                                        "proviso_requires_national_law": True,
                                        "min_conflict_day": zr["min_conflict_day"],
                                        "max_conflict_day": zr["max_conflict_day"],
                                        "conflict_window_days": zr["conflict_window_days"],
                                    },
                                    ensure_ascii=False,
                                    sort_keys=True,
                                ),
                                "inversion_or_conflict_band": f"第 {zr['min_conflict_day']}–{zr['max_conflict_day']} 日（共 {zr['conflict_window_days']} 日冲突窗口）",
                                "explanation_zh": (
                                    f"《行政复议法》（2023修订，2024-01-01施行）第20条第1款规定行政复议申请期限为 60 日，"
                                    f"且但书双重限定仅“法律”规定且“超过六十日”方可例外。本行政法规（现行版本 {r.effective}）仍沿用 {special_days} 日旧复议期限，"
                                    f"同时违背位阶保留（行政法规≠法律）与 60 日底线（{special_days} < 60）；Z3 证成第 {zr['min_conflict_day']} 至第 {zr['max_conflict_day']} 日共 {zr['conflict_window_days']} 日直接冲突。"
                                ),
                                "explanation_en": (
                                    f"Cross-tier limitation clash: this administrative regulation ({r.effective}) imposes a {special_days}-day "
                                    f"reconsideration limit, failing both the hierarchy ('法律' only) and 60-day floor ('> 60') of Administrative Reconsideration Law (2023) Art. 20; "
                                    f"conflict window days [{zr['min_conflict_day']}, {zr['max_conflict_day']}]."
                                ),
                                "amendment_hint_zh": "将“15日内申请复议”修订为“依法申请行政复议”（或对齐 60 日底线），消除与上位法《行政复议法》第20条的直接抵触。",
                                "lean_decl": ldecl,
                                "lean_file": lfile,
                                "as_of": AS_OF_DATE,
                            }
                        )

    # D4: Legacy Direct Administrative Litigation < 6 months vs Administrative Litigation Law (2017) Art. 46
    if "直接向人民法院提起诉讼的" in xzss_art46 and "六个月内提出" in xzss_art46:
        for r in admin_regs:
            dom = _domain_for(r.short_title)
            for ano in sorted(r.articles, key=lambda x: article_parts(x) if x != 0 else (0, 0)):
                art = r.articles[ano]
                art_str = str(ano)
                seen_lit: set[int] = set()
                for p in art.paragraphs:
                    ptext = z3s.para_full_text(p)
                    if "起诉" not in ptext and "提起诉讼" not in ptext and "提起行政诉讼" not in ptext:
                        continue
                    for sent in re.split(r"(?<=[。\n])", ptext):
                        if "起诉" not in sent and "提起诉讼" not in sent and "提起行政诉讼" not in sent:
                            continue
                        # Filter out post-reconsideration / post-appeal 15-day suits (validly matching ALL Art. 45!)
                        if re.search(r"复议决定|复议通知|复议期满|对复议|行政复议不服|对答复不服|处理决定书", sent):
                            post_reconsideration_suits_filtered.append(
                                {"reg": r.short_title, "article": art_str, "reason": "复议或上级处理后15日起诉期，符合《行政诉讼法》第45条"}
                            )
                            continue
                        m_lit = _DIRECT_LITIGATION_RE.search(sent) or _JOINT_RECON_AND_SUIT_RE.search(sent)
                        if not m_lit:
                            continue
                        nv = parse_cn_number(m_lit.group(1))
                        u = m_lit.group(2)
                        if nv is None or nv.denominator != 1:
                            continue
                        special_days = int(nv.numerator) * (30 if u == "个月" else 1)
                        if special_days >= DIRECT_LITIGATION_FLOOR_DAYS:
                            continue
                        if special_days in seen_lit:
                            continue
                        seen_lit.add(special_days)
                        zr = z3_solve_direct_litigation_clash(special_days, DIRECT_LITIGATION_FLOOR_DAYS)
                        if not zr["clash_sat"]:
                            continue

                        # Doctrinal honesty: Scenic Area Reg Art. 51 mirrors Land Admin Law Art. 83 (demolition 15d)
                        is_scenic_demo = r.short_title == "风景名胜区条例" and art_str == "51"
                        taxonomy = "interpretiveGap" if is_scenic_demo else "legislativeDefect"
                        scenic_note_zh = (
                            "（注：本条系参照《土地管理法》第83条责令限期拆除15日起诉条款拟定，涉违法占地拆除时可援引该上位法律依据，但对非土地类风景名胜区违建仍缺乏全国性法律明文授权，故克制定性为解释与衔接空白 `interpretiveGap`。）"
                            if is_scenic_demo
                            else ""
                        )
                        scenic_note_en = (
                            " (Note: mirrors Land Administration Law Art. 83 for illegal land demolition; classified conservatively as interpretiveGap for non-land scenic structures.)"
                            if is_scenic_demo
                            else ""
                        )

                        basis, ldecl, lfile = _lean_info(r.short_title, art_str, "litigation-limitation-clash")
                        seed = f"admin_z3|class_d_litigation|{r.path}|art{art_str}|{special_days}"
                        findings.append(
                            {
                                "id": z3s.canonical_finding_id(seed),
                                "family": "logic",
                                "kind": "litigation-limitation-clash",
                                "basis": basis,
                                "taxonomy": taxonomy,
                                "reviewStatus": "underReview",
                                "defect_class": "class_d_age_period_limitation",
                                "domain": dom,
                                "reg_short_title": r.short_title,
                                "effective_date": r.effective,
                                "citation_zh": f"{_format_reg_citation(r.short_title, r.effective, ano, p)} × 《行政诉讼法》（2017修正）第46条",
                                "provision_id": _format_provision_id(r.path, ano, p),
                                "official_url": _provision_url(art, p),
                                "words": sent.strip(),
                                "target_citation": "《行政诉讼法》第46条第1款",
                                "z3_status": "sat_counterexample",
                                "z3_witness": json.dumps(
                                    {
                                        "special_reg_days": special_days,
                                        "admin_litigation_law_floor_days": DIRECT_LITIGATION_FLOOR_DAYS,
                                        "norm_level": "adminRegulation",
                                        "proviso_requires_national_law": True,
                                        "min_conflict_day": zr["min_conflict_day"],
                                        "max_conflict_day": zr["max_conflict_day"],
                                        "conflict_window_days": zr["conflict_window_days"],
                                    },
                                    ensure_ascii=False,
                                    sort_keys=True,
                                ),
                                "inversion_or_conflict_band": f"第 {zr['min_conflict_day']}–{zr['max_conflict_day']} 日（≥ {zr['conflict_window_days']} 日冲突窗口）",
                                "explanation_zh": (
                                    f"《行政诉讼法》（2017修正）第46条第1款确立直接起诉期限为 6 个月（保守下界 {DIRECT_LITIGATION_FLOOR_DAYS} 日），"
                                    f"且仅允许“法律另有规定的除外”（行政法规无权克减）。本条（现行版本 {r.effective}）仍将直接向法院起诉的期限限定为 {special_days} 日，"
                                    f"Z3 证成当事人在第 {zr['min_conflict_day']} 至第 {zr['max_conflict_day']} 日直接起诉时本条判定超期而上位法判定合法有效。{scenic_note_zh}"
                                ),
                                "explanation_en": (
                                    f"Cross-tier direct-litigation clash: this administrative regulation ({r.effective}) restricts direct suit to {special_days} days, "
                                    f"whereas Administrative Litigation Law Art. 46 guarantees 6 months (>= {DIRECT_LITIGATION_FLOOR_DAYS} days, national-law override only); "
                                    f"conflict window days [{zr['min_conflict_day']}, {zr['max_conflict_day']}].{scenic_note_en}"
                                ),
                                "amendment_hint_zh": "将直接起诉的“15日内”修订为“依法向人民法院提起诉讼”（或删除自设短期限以适用《行政诉讼法》第46条6个月规定）。",
                                "lean_decl": ldecl,
                                "lean_file": lfile,
                                "as_of": AS_OF_DATE,
                            }
                        )

    # Canonical deterministic sort
    findings.sort(
        key=lambda row: (
            row["defect_class"],
            row["kind"],
            row["domain"],
            row["reg_short_title"],
            row["provision_id"],
            row["id"],
        )
    )

    distributions = _finding_statistics(findings)
    distinct_regs = sorted({f["reg_short_title"] for f in findings})
    summary = {
        "schema_version": SCHEMA_VERSION,
        "as_of": AS_OF_DATE,
        "pinned_mirror_commit": PINNED_COMMIT,
        "z3_version": z3.get_version_string() if z3 is not None else "",
        "live_admin_regs_scanned": len(admin_regs),
        "unnumbered_admin_regs_scanned": unnumbered_regs_total,
        "articles_scanned": numbered_articles_total,
        "paragraphs_scanned": numbered_paragraphs_total,
        "unnumbered_lines_scanned": unnumbered_lines_total,
        "monotone_penalty_rules_verified_ok": monotone_rules_verified,
        "floor_clamped_rules_verified_ok": clamped_rules_verified,
        "discrete_quorum_rules_verified_sat": discrete_quorum_verified_sat,
        "explicit_equal_guards_filtered": explicit_equal_guards_filtered,
        "explicit_boundary_notes_filtered": explicit_boundary_notes_filtered,
        "emergency_or_judicial_reconsiderations_filtered": emergency_or_judicial_filtered,
        "post_reconsideration_suits_filtered": post_reconsideration_suits_filtered,
        "distinct_regulations_with_findings": len(distinct_regs),
        "total_findings": len(findings),
        **distributions,
    }
    return {"summary": summary, "findings": findings}


# ---------------------------------------------------------------------------
# Serialization & Warm, Readable Chinese Report Generation
# ---------------------------------------------------------------------------


def render_json_text(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def render_csv_text(findings: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for row in findings:
        writer.writerow(row)
    return buf.getvalue()


def _format_witness_zh(f: dict[str, Any]) -> str:
    w = json.loads(f["z3_witness"])
    cls = f["defect_class"]
    if cls == "class_a_penalty_inversion":
        bx = z3s.format_yuan_zh(int(w["base_x_fen"]))
        llo = z3s.format_yuan_zh(int(w["lighter_or_low_floor_fen"]))
        lhi = z3s.format_yuan_zh(int(w["lighter_or_low_ceil_fen"]))
        hlo = z3s.format_frac_yuan_zh(Fraction(str(w["heavier_or_high_floor_fen"])))
        hhi = z3s.format_frac_yuan_zh(Fraction(str(w["heavier_or_high_ceil_fen"])))
        patch_ok = "通过" if w.get("patch_monotone_verified") else "未验证"
        if w.get("floor_inversion") and not w.get("ceiling_inversion"):
            return f"反例基数 {bx}：低档定额区间 [{llo}, {lhi}]，高档比例区间反降为 [{hlo}, {hhi}]（下限由 {llo} 跌至 {hlo}；单调补丁 Z3 核验：{patch_ok}）"
        extra = "；存在较重档最高罚低于较轻档最低罚的全区间倒挂" if w.get("complete_interval_inversion") else ""
        return f"反例基数 {bx}：较轻/低档区间 [{llo}, {lhi}]，较重/高档上限反降至 {hhi}{extra}（单调补丁 Z3 核验：{patch_ok}）"
    if cls == "class_c_boundary_gap_overlap":
        if f["kind"] == "boundary-gap":
            toks = "」「".join(w["matched_tokens"])
            return f"临界值 x = {w['uncovered_value']} 同时落空于「{toks}」（修法无真空 Z3 核验：通过）"
        if "overlaps" in w:
            return f"全部 {w['overlap_count']} 个分级临界点（死亡 3/10/30 人、损失 100/500/1000 万元）均同时落入相邻两档（半开分区补丁 Z3 核验：通过）"
        toks = "」「".join(w["matched_tokens"])
        return f"临界点 x = {w['overlap_value']} 同时触发「{toks}」（修法互斥性 Z3 核验：通过）"
    if f["kind"] == "period-limitation-clash":
        return (
            f"行政法规 {w['special_reg_days']} 日 < 《行政复议法》{w['admin_reconsideration_law_days']} 日"
            f"（且不满足“法律规定”位阶要求）；第 {w['min_conflict_day']}–{w['max_conflict_day']} 日共 {w['conflict_window_days']} 日冲突"
        )
    if f["kind"] == "litigation-limitation-clash":
        return (
            f"行政法规 {w['special_reg_days']} 日 < 《行政诉讼法》6 个月（保守下界 {w['admin_litigation_law_floor_days']} 日，"
            f"且行政法规无权克减）；第 {w['min_conflict_day']}–{w['max_conflict_day']} 日共 ≥ {w['conflict_window_days']} 日冲突"
        )
    return json.dumps(w, ensure_ascii=False)


def render_report_md(payload: dict[str, Any]) -> str:
    """Render a warm, clear, publication-grade Chinese audit report directly from z3_findings.json."""
    s = payload["summary"]
    findings: list[dict[str, Any]] = payload["findings"]
    by_cls = s["by_defect_class"]
    by_kind = s["by_kind"]

    kind_zh = {
        "penalty-inversion": "罚则上下限倒挂",
        "integer-unsat": "离散人数比例无解",
        "boundary-gap": "临界边界真空",
        "boundary-overlap": "临界边界重叠冲突",
        "age-boundary-overlap": "年龄边界重叠",
        "period-limitation-clash": "15日行政复议期跨层级冲突",
        "litigation-limitation-clash": "15日直接起诉期跨层级冲突",
    }
    tax_zh = {
        "legislativeDefect": "疑似立法技术瑕疵（待法学复核）",
        "interpretiveGap": "解释与衔接空白（待法学复核）",
        "constructiveLeave": "立法有意留白",
    }

    # Select flagship spotlight findings in curated order
    spotlight: list[dict[str, Any]] = []
    seen_spot_ids: set[str] = set()
    for reg, art, kind in FLAGSHIP_SPOTLIGHT_KEYS:
        for f in findings:
            if (
                f["reg_short_title"] == reg
                and f["kind"] == kind
                and f"/art{art}" in f["provision_id"]
                and f["id"] not in seen_spot_ids
            ):
                spotlight.append(f)
                seen_spot_ids.add(f["id"])
                break

    lines: list[str] = [
        "# 国务院 584 部现行行政法规 Z3 数值、罚则与期限全网体检报告（M3.4 扩展）",
        "",
        f"> **体检基准日**：`{s['as_of']}` · **官方原文固定锚点**：[`lexifina/china-law@{s['pinned_mirror_commit'][:10]}`](https://github.com/lexifina/china-law/tree/{s['pinned_mirror_commit']})（已与司法部国家行政法规库对账锁定） · **求解器**：Z3 `{s['z3_version']}`（精确整数与有理数算术）",
        "",
        f"如果说全国人大及其常委会制定的 300 部法律构成了国家法治的骨架，那么国务院制定的 **{s['live_admin_regs_scanned']} 部现行有效行政法规**（共 **{s['articles_scanned']:,} 条编号条文、{s['paragraphs_scanned']:,} 款**，另含 {s['unnumbered_admin_regs_scanned']} 部无条号全文法规 {s['unnumbered_lines_scanned']:,} 行）就是每天直接落到企业、市民与一线执法机关手边的“操作细则”。",
        "",
        f"我们把面向 300 部全国法律打磨成熟的 Z3 自动数值求解与防误报引擎，完整扩展到了全部 584 部现行行政法规。每一条检出的线索都直接回溯到固定官方原文，由 Z3 给出精确到“分”和“日”的反例见证，并由纯内核 Lean 4.36.0 定理（[`CnLaw/Findings/AdminRegsZ3Discoveries.lean`](../CnLaw/Findings/AdminRegsZ3Discoveries.lean)，零 `sorry`、仅依赖标准逻辑公理）完成了全部 {s['total_findings']} 处问题的形式化证成与修法补丁验证。所有新发现均如实标注为待法学复核（`underReview`），供立法工作者、实务律师与法学研究者按条核查。",
        "",
        "## 一、全网扫描总览：数字背后的规律与诚实边界",
        "",
        "| 核验维度 | 实测结果 | 简要说明 |",
        "|---|---:|---|",
        f"| 覆盖现行国务院行政法规 | **{s['live_admin_regs_scanned']} 部** | 100% 覆盖与司法部国家行政法规库对账确认现行有效的全部行政法规（自动剔除 99 部已废止、15 部滞后版本及 18 部待核目录） |",
        f"| 逐条解析正文规模 | **{s['articles_scanned']:,} 条 / {s['paragraphs_scanned']:,} 款** | 含全部项级条文 `（一）（二）...` 及 {s['unnumbered_admin_regs_scanned']} 部无条号全文（{s['unnumbered_lines_scanned']:,} 行） |",
        f"| Z3 验证单调一致的罚则（免误报通过） | **{s['monotone_penalty_rules_verified_ok']} 条 + {s['floor_clamped_rules_verified_ok']} 条兜底折算** | 包含 2024 年《人类遗传资源管理条例》第 36、39、41、42 条等衔接严密的现代条文 |",
        f"| Z3 验证可满足的离散人数/比例规则 | **{len(s['discrete_quorum_rules_verified_sat'])} 条（0 处无解）** | 如《医疗事故处理条例》第 25 条、《人体器官捐献和移植条例》第 18 条，行政法规未见选举法式自然数无解 |",
        f"| 防误报守门自动过滤的合规条文 | **{len(s['explicit_equal_guards_filtered'])} 处显性等号 + {len(s['explicit_boundary_notes_filtered'])} 部含本数附注 + {len(s['emergency_or_judicial_reconsiderations_filtered'])} 处司法/加急复议 + {len(s['post_reconsideration_suits_filtered'])} 处复议后起诉** | 包括《生产安全事故报告和调查处理条例》第 3 条等 5 部自带“以下不包括本数”的法规，以及《集会游行示威法实施条例》第 14 条 3 日加急轨道 |",
        f"| **最终检出并由 Lean 4 证成的有效问题** | **{s['total_findings']} 处（横跨 {s['distinct_regulations_with_findings']} 部法规）** | 100% 附官方逐字原文、Z3 精确反例与 Lean 4.36.0 补丁定理，统一标为 `underReview` 供法学复核 |",
        "",
        "### 四大求解类别分布",
        "",
        "| 类别 | 检出条文数 | 核心机理与本次发现亮点 |",
        "|---|---:|---|",
        f"| **Class A · 罚则上下限与轻重倒挂** | **{by_cls.get('class_a_penalty_inversion', 0)}** | 既含 2024–2026 年最新施行的《两用物项出口管制条例》《互联网信息服务管理办法》《道路运输条例》《消费者权益保护法实施条例》《殡葬管理条例》《麻醉药品和精神药品管理条例》，也含多部金融、价格与药品监管老条例；既有“多赚 1 元上限暴跌 75 万”的上限倒挂，也首次检出 2026 年《道路运输条例》第 74 条的**纯下限倒挂**。 |",
        f"| **Class B · 离散人数/席位比例无解** | **{by_cls.get('class_b_integer_ratio_unsat', 0)}** | **诚实阴性结果**：差额选举比例区间保留于全国人大法律层面；行政法规中的单数席位与比例门槛经 Z3 与 Lean 4 验证全部存在自然数解。 |",
        f"| **Class C · 临界点真空与边界重叠** | **{by_cls.get('class_c_boundary_gap_overlap', 0)}** | 检出 **5 处严格真空**（含《飞行基本规则》第 72 条恰好 8 公里能见度真空、2026 年《道路运输条例》第 63 条 1 万/2 万元真空、《危险废物经营许可证管理办法》第 23 条 10 万元真空）与 **5 处实质重叠**（含《地质灾害防治条例》第 4 条遗漏“以下不包括本数”导致四级应急响应全部 6 个临界点重叠）。 |",
        f"| **Class D · 年龄与跨层级救济期限冲突** | **{by_cls.get('class_d_age_period_limitation', 0)}** | 年龄与提前报告期未见冲突；但在救济期限上系统检出 **{by_kind.get('period-limitation-clash', 0)} 处**仍写“15 日内申请复议”的条文（直接抵触 2023 年《行政复议法》第 20 条 60 日底线与法律位阶保留）及 **{by_kind.get('litigation-limitation-clash', 0)} 处**仍写“15 日内直接起诉”的条文（直接抵触《行政诉讼法》第 46 条 6 个月直接起诉期）。 |",
        "",
        "## 二、重点代表案例精读（跨领域 24 处典型发现）",
        "",
        "下面精选横跨数字电信、出口管制、交通民航、地质应急、医药卫生、金融证券、文化版权与行政救济等领域的典型条款，按“原文怎么写—算出来会怎样—怎么改最稳妥”三步呈现，无需任何代码背景即可独立核验。",
        "",
    ]

    for idx, f in enumerate(spotlight, 1):
        quoted_body = "> " + "\n> ".join(ln.strip() for ln in f["words"].splitlines() if ln.strip())
        short_decl = f["lean_decl"].split(".")[-1] if f["lean_decl"] else "—"
        lines.extend(
            [
                f"### {idx}. {f['citation_zh']}",
                "",
                f"- **所属领域与类别**：{f['domain']} · {kind_zh.get(f['kind'], f['kind'])} · {tax_zh.get(f['taxonomy'], f['taxonomy'])} · [核对官方固定镜像原文]({f['official_url']})",
                f"- **受影响区间 / 临界点**：{f['inversion_or_conflict_band']}",
                f"- **Lean 4 形式化证明**：[`{short_decl}`](../{f['lean_file']})",
                "- **官方逐字原文**：",
                "",
                quoted_body,
                "",
                f"- **算术与规范分析**：{f['explanation_zh']}",
                f"- **Z3 精确见证**：{_format_witness_zh(f)}",
                f"- **修法参考建议**：{f['amendment_hint_zh']}",
                "",
            ]
        )

    lines.extend(
        [
            f"## 三、全量 {s['total_findings']} 处发现分表索引",
            "",
            "完整机读数据已同步输出至 [`results/admin_regs_z3/z3_findings.json`](../results/admin_regs_z3/z3_findings.json) 与 [`results/admin_regs_z3/z3_findings.csv`](../results/admin_regs_z3/z3_findings.csv)。",
            "",
            "### 3.1 Class A：罚则上下限与轻重倒挂全览（共 "
            + str(by_cls.get("class_a_penalty_inversion", 0))
            + " 处）",
            "",
            "| 法规与条文 | 所属领域 | 受影响倒挂区间 | Lean 4 定理 | 核心说明 |",
            "|---|---|---|---|---|",
        ]
    )
    for f in findings:
        if f["defect_class"] == "class_a_penalty_inversion":
            lines.append(
                f"| [{f['citation_zh']}]({f['official_url']}) | {f['domain']} | {f['inversion_or_conflict_band']} | `{f['lean_decl'].split('.')[-1]}` | {f['explanation_zh']} |"
            )

    lines.extend(
        [
            "",
            "### 3.2 Class C：临界边界真空与重叠冲突全览（共 "
            + str(by_cls.get("class_c_boundary_gap_overlap", 0))
            + " 处）",
            "",
            "| 法规与条文 | 类型 | 临界点 / 重叠点 | Lean 4 定理 | 核心说明 |",
            "|---|---|---|---|---|",
        ]
    )
    for f in findings:
        if f["defect_class"] == "class_c_boundary_gap_overlap":
            lines.append(
                f"| [{f['citation_zh']}]({f['official_url']}) | {kind_zh.get(f['kind'], f['kind'])} | {f['inversion_or_conflict_band']} | `{f['lean_decl'].split('.')[-1]}` | {f['explanation_zh']} |"
            )

    lines.extend(
        [
            "",
            "### 3.3 Class D：跨层级行政复议与直接起诉期限冲突全览（共 "
            + str(by_cls.get("class_d_age_period_limitation", 0))
            + " 处）",
            "",
            "| 法规与条文 | 冲突类型 | 冲突时间窗口 | 定性 | Lean 4 定理 |",
            "|---|---|---|---|---|",
        ]
    )
    for f in findings:
        if f["defect_class"] == "class_d_age_period_limitation":
            lines.append(
                f"| [{f['citation_zh']}]({f['official_url']}) | {kind_zh.get(f['kind'], f['kind'])} | {f['inversion_or_conflict_band']} | `{f['taxonomy']}` | `{f['lean_decl'].split('.')[-1]}` |"
            )

    lines.extend(
        [
            "",
            "## 四、防误报守门与诚实阴性核验记录",
            "",
            "为了避免把立法者有意设计的规则误报为漏洞，本次全网体检特别记录了五类被自动验证无误或克制排除的情形：",
            "",
            f"1. **Class B 诚实阴性对照（{len(s['discrete_quorum_rules_verified_sat'])} 条可满足离散规则）**：全部 584 部行政法规中未出现类似《选举法》第 31 条、《地方组织法》第 27 条的离散人数比例无解漏洞；对《上海航运交易所管理规定》第 6 条（总人数单数）、《医疗事故处理条例》第 25 条（单数鉴定组 + 1/2 专家）、《人体器官捐献和移植条例》第 18/28 条（≤ 1/4 移植专家 + ≥ 2/3 同意）和《规划环境影响评价条例》第 18 条（≥ 1/2 专家），Z3 均构造出合法整数解并在 Lean 4 中留存证明。",
            f"2. **自带“以下不包括本数”的 5 部灾害/安全法规自动放行**：与《地质灾害防治条例》第 4 条形成鲜明对照，《生产安全事故报告和调查处理条例》第 3 条、《特种设备安全监察条例》第 63 条、《森林草原防灭火条例》第 45 条、《电力安全事故应急处置和调查处理条例》第 37 条与《铁路交通事故应急救援和调查处理条例》第 11 条均在正文或附则明文规定“以上包括本数、以下不包括本数”，引擎自动识别并放行。",
            f"3. **显性等号补足条款自动放行（{len(s['explicit_equal_guards_filtered'])} 处）**：1955 年《国务院关于处理国家机关工作人员退职、退休时计算工作年限的暂行规定》第九条虽出现“超过六个月”与“不满六个月”，但紧接写明“六个月和不满六个月的，按半年计算”，已完整覆盖等号点，引擎自动排除。",
            f"4. **单调罚则与现代衔接条款验证通过（{s['monotone_penalty_rules_verified_ok']} 条 + {s['floor_clamped_rules_verified_ok']} 条兜底折算）**：2024 年《人类遗传资源管理条例》第 36、39、41、42 条及 2023 年《认证认可条例》第 66 条等条款经 Z3 验证全区间单调不降，零误报。",
            f"5. **事前紧急复议与复议后 15 日起诉严格区分**：《集会游行示威法实施条例》第 14 条的 3 日复议期系配合活动前 5 日申请的加急事前轨道，自动排除；《医疗用毒性药品管理办法》第 12 条、《尘肺病防治条例》第 24 条等复议答复后 15 日起诉期与《行政诉讼法》第 45 条完全一致，自动排除；对 2026 年《风景名胜区条例》第 51 条因参照《土地管理法》第 83 条 15 日限期拆除起诉期，诚实将其定性为 `interpretiveGap`。",
            "",
            "## 五、离线复验与全量重现命令",
            "",
            "```sh",
            "# 离线校验已提交 JSON / CSV / Markdown 报告同步性、编码与 Lean 定理存在性（无需外部镜像）",
            "python3 scripts/admin_regs_z3_sweep.py --check",
            "",
            "# 使用固定官方镜像全量重跑 584 部行政法规 Z3 求解并逐字节比对",
            "python3 scripts/admin_regs_z3_sweep.py --mirror <path-to-china-law> --check",
            "",
            "# 运行单元测试（覆盖四大求解器、防误报守门、反例算术重放与产物同步）",
            "python3 -m unittest discover -s scripts/tests -p test_admin_regs_z3_sweep.py",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Offline Committed Artifact Validator (works in CI without external mirror)
# ---------------------------------------------------------------------------


def _independent_replay_witness(f: dict[str, Any], errors: list[str]) -> None:
    """Independently verify exact integer/rational arithmetic of each finding's Z3 witness."""
    fid = f.get("id", "?")
    try:
        w = json.loads(f["z3_witness"], object_pairs_hook=z3s._unique_json_object)
    except Exception as exc:  # noqa: BLE001
        errors.append(f"Invalid z3_witness JSON for {fid}: {exc}")
        return
    if not isinstance(w, dict):
        errors.append(f"z3_witness must be a JSON object for {fid}")
        return

    kind = f.get("kind")
    if kind == "penalty-inversion":
        bx = w.get("base_x_fen")
        llo = w.get("lighter_or_low_floor_fen")
        lhi = w.get("lighter_or_low_ceil_fen")
        if any(type(v) is not int or v < 0 for v in (bx, llo, lhi)):
            errors.append(f"Invalid integer fen witness fields for {fid}")
            return
        try:
            hlo = Fraction(str(w["heavier_or_high_floor_fen"]))
            hhi = Fraction(str(w["heavier_or_high_ceil_fen"]))
        except (KeyError, ValueError, ZeroDivisionError) as exc:
            errors.append(f"Invalid rational fine witness for {fid}: {exc}")
            return
        ceil_inv = hhi < lhi
        floor_inv = llo > 0 and hlo < llo
        if w.get("ceiling_inversion") is not ceil_inv or w.get("floor_inversion") is not floor_inv:
            errors.append(f"Inversion flags mismatch arithmetic for {fid}")
        if not (ceil_inv or floor_inv):
            errors.append(f"Witness fails to prove ceiling or floor inversion for {fid}")
        if w.get("complete_interval_inversion") is not (llo > 0 and hhi < llo):
            errors.append(f"complete_interval_inversion flag mismatch for {fid}")
    elif kind == "boundary-gap":
        if not w.get("patch_gap_free_verified") or not w.get("uncovered_value"):
            errors.append(f"Incomplete boundary-gap witness for {fid}")
        if {"overlap_value", "overlaps", "overlap_count", "patch_disjoint_verified"} & w.keys():
            errors.append(f"Boundary-gap witness kind mismatch for {fid}")
    elif kind == "boundary-overlap":
        if not w.get("patch_disjoint_verified"):
            errors.append(f"Unverified boundary-overlap patch for {fid}")
        if {"uncovered_value", "patch_gap_free_verified"} & w.keys():
            errors.append(f"Boundary-overlap witness kind mismatch for {fid}")
        # Classify by key presence so a falsey field cannot hide a mixed witness.
        if {"overlaps", "overlap_count"} & w.keys():
            overlaps = w.get("overlaps")
            valid = (
                "overlap_value" not in w
                and isinstance(overlaps, list) and bool(overlaps)
                and type(w.get("overlap_count")) is int
                and w["overlap_count"] == len(overlaps)
            )
        else:
            value = w.get("overlap_value")
            valid = isinstance(value, str) and bool(value)
        if not valid:
            errors.append(f"Incomplete boundary-overlap witness for {fid}")
    elif kind == "age-boundary-overlap":
        # Age and deadline findings share class D, but not their evidence shape.
        if (
            not {"overlap_age_years", "eligibility_range", "dismissal_threshold"} <= w.keys()
            or not w.get("patch_disjoint_verified")
            or "special_reg_days" in w
        ):
            errors.append(f"Incomplete or mismatched age-boundary-overlap witness for {fid}")
    elif kind == "period-limitation-clash":
        sp = w.get("special_reg_days")
        gen = w.get("admin_reconsideration_law_days")
        if type(sp) is not int or type(gen) is not int or not (0 < sp < gen):
            errors.append(f"Invalid reconsideration clash days for {fid}")
            return
        if (
            w.get("min_conflict_day") != sp + 1
            or w.get("max_conflict_day") != gen
            or w.get("conflict_window_days") != gen - sp
        ):
            errors.append(f"Reconsideration conflict window arithmetic mismatch for {fid}")
    elif kind == "litigation-limitation-clash":
        sp = w.get("special_reg_days")
        gen = w.get("admin_litigation_law_floor_days")
        if type(sp) is not int or type(gen) is not int or not (0 < sp < gen):
            errors.append(f"Invalid litigation clash days for {fid}")
            return
        if (
            w.get("min_conflict_day") != sp + 1
            or w.get("max_conflict_day") != gen
            or w.get("conflict_window_days") != gen - sp
        ):
            errors.append(f"Litigation conflict window arithmetic mismatch for {fid}")
    elif kind == "integer-unsat":
        lo = Fraction(str(w["ratio_lo"]))
        hi = Fraction(str(w["ratio_hi"]))
        unsat = [n for n in range(1, 21) if ceil(lo * n) > floor(hi * n)]
        if w.get("unsat_seats_n") != unsat:
            errors.append(f"integer-unsat arithmetic mismatch for {fid}")


def _check_finding_sources(findings: list[dict[str, Any]]) -> list[str]:
    """Bind findings to live editions in the verified offline regulation lock."""
    try:
        lock = arc.verify_committed_artifacts(lock_path=arc.LOCK_PATH)
        if lock["mirror"]["commit"] != PINNED_COMMIT or lock["as_of"] != AS_OF_DATE:
            raise ValueError("admin source lock has a different pinned commit or as_of")
        sources: dict[tuple[str, str], str] = {}
        for regulation in lock["instruments"]:
            if regulation["status"] != "in_force":
                continue
            title, effective, source = (
                regulation["short_title"], regulation["effective"], regulation["path"]
            )
            if not all(isinstance(value, str) and value for value in (title, effective, source)):
                raise ValueError("admin source lock requires short_title, effective and path")
            key = (title, effective)
            if key in sources:
                raise ValueError(f"ambiguous admin source identity: {key!r}")
            sources[key] = source
    except (OSError, KeyError, TypeError, AttributeError, ValueError, RecursionError) as exc:
        return [f"Cannot validate admin finding sources: {exc}"]

    errors: list[str] = []
    for finding in findings:
        fid = finding.get("id")
        key = (finding.get("reg_short_title"), finding.get("effective_date"))
        source = sources.get(key) if all(isinstance(value, str) for value in key) else None
        if source is None:
            errors.append(f"Unknown in-force admin source edition for {fid}: {key!r}")
            continue
        if not z3s._citation_matches_edition(finding.get("citation_zh"), *key):
            errors.append(f"citation_zh does not match source edition for {fid}")
        provision_id = finding.get("provision_id")
        prefix = f"/cn/admin_reg/{_reg_slug(source)}/"
        if not isinstance(provision_id, str) or not provision_id.startswith(prefix):
            errors.append(f"provision_id does not match source regulation for {fid}")
        if not z3s._source_url_matches(finding.get("official_url"), source):
            errors.append(f"official_url does not match pinned source {source!r} for {fid}")
    return errors


def _check_input_statistics(summary: dict[str, Any]) -> list[str]:
    """Cross-check scan counts against the same-edition committed batch audit.

    Both generators count numbered articles/paragraphs separately from unnumbered
    body lines. This checks their agreement, not a fresh parse of the mirror.
    """
    source = str(BATCH_SUMMARY_PATH)
    try:
        batch = json.loads(
            BATCH_SUMMARY_PATH.read_text(encoding="utf-8"),
            object_pairs_hook=z3s._unique_json_object,
        )
    except (OSError, ValueError, RecursionError) as exc:
        return [f"Invalid admin-reg batch summary {source}: {exc}"]
    if not isinstance(batch, dict):
        return [f"Invalid admin-reg batch summary {source}: expected a JSON object"]

    errors: list[str] = []
    for field, expected in (("as_of", AS_OF_DATE), ("pinned_mirror_commit", PINNED_COMMIT)):
        if batch.get(field) != expected:
            errors.append(f"{source}.{field} must equal {expected!r}, got {batch.get(field)!r}")
    if errors:
        return errors

    for field, batch_field in (
        ("live_admin_regs_scanned", "live_admin_regs_scanned"),
        ("articles_scanned", "total_articles_scanned"),
        ("paragraphs_scanned", "total_paragraphs_scanned"),
        ("unnumbered_admin_regs_scanned", "unnumbered_admin_regs_scanned"),
        ("unnumbered_lines_scanned", "unnumbered_text_lines_scanned"),
    ):
        actual, expected = summary.get(field), batch.get(batch_field)
        valid_expected = type(expected) is int and expected >= 0
        if not valid_expected:
            errors.append(f"{source}.{batch_field} must be a non-negative integer, got {expected!r}")
        if type(actual) is not int or actual < 0:
            errors.append(f"summary.{field} must be a non-negative integer, got {actual!r}")
        elif valid_expected and actual != expected:
            errors.append(f"summary.{field} must equal {expected} from {source}.{batch_field}, got {actual}")
    return errors


def _theorem_words(source: str) -> set[str]:
    # Only consume the keyword, so even adjacent matches remain visible.
    # Non-word names keep the original exact, escaped search below.
    return set(re.findall(r"\btheorem(?=\s+(\w+)\b)", source))


def check_committed_outputs() -> list[str]:
    """Validate committed JSON, CSV, Markdown report, and Lean theorem links offline."""
    errors: list[str] = []
    for p in (OUT_JSON, OUT_CSV, OUT_REPORT):
        if not p.is_file():
            errors.append(f"Missing output file: {p.relative_to(ROOT)}")
    if errors:
        return errors

    raw_json = OUT_JSON.read_bytes()
    if raw_json.startswith(b"\xef\xbb\xbf") or b"\r\n" in raw_json:
        return ["z3_findings.json must be UTF-8 (no BOM) with LF line endings"]
    try:
        payload = json.loads(raw_json.decode("utf-8"), object_pairs_hook=z3s._unique_json_object)
    except (ValueError, RecursionError) as exc:
        return [f"Invalid z3_findings.json: {exc}"]
    if not isinstance(payload, dict):
        return ["z3_findings.json must contain a JSON object"]
    summary = payload.get("summary")
    findings = payload.get("findings")
    if not isinstance(summary, dict):
        return ["z3_findings.json summary must be an object"]
    if not isinstance(findings, list) or not all(isinstance(f, dict) for f in findings):
        return ["z3_findings.json findings must be an array of objects"]

    errors.extend(_check_finding_sources(findings))
    for field, expected in (
        ("schema_version", SCHEMA_VERSION),
        ("as_of", AS_OF_DATE),
        ("pinned_mirror_commit", PINNED_COMMIT),
        ("live_admin_regs_scanned", EXPECTED_LIVE_ADMIN_REGS),
    ):
        if summary.get(field) != expected:
            errors.append(f"summary.{field} must equal {expected!r}, got {summary.get(field)!r}")

    errors.extend(_check_input_statistics(summary))

    if type(summary.get("total_findings")) is not int or summary["total_findings"] != len(findings):
        errors.append(f"summary.total_findings must equal {len(findings)}")
    distinct_regs = len({f.get("reg_short_title") for f in findings if isinstance(f.get("reg_short_title"), str)})
    if (
        type(summary.get("distinct_regulations_with_findings")) is not int
        or summary["distinct_regulations_with_findings"] != distinct_regs
    ):
        errors.append(f"summary.distinct_regulations_with_findings must equal {distinct_regs}")

    for i, f in enumerate(findings):
        if f.get("as_of") != summary.get("as_of"):
            errors.append(f"findings[{i}].as_of must equal summary.as_of")
        for field in FINDING_DISTRIBUTIONS.values():
            if not isinstance(f.get(field), str):
                errors.append(f"findings[{i}].{field} must be a string")
    if not errors:
        expected_dists = _finding_statistics(findings)
        for dist_key, expected_counts in expected_dists.items():
            actual_counts = summary.get(dist_key)
            if (
                not isinstance(actual_counts, dict)
                or any(type(v) is not int for v in actual_counts.values())
                or actual_counts != expected_counts
            ):
                errors.append(f"summary.{dist_key} does not match integer counts from findings")

    # Verify CSV matches JSON byte-for-byte
    expected_csv = render_csv_text(findings)
    actual_csv_bytes = OUT_CSV.read_bytes()
    if actual_csv_bytes.startswith(b"\xef\xbb\xbf") or b"\r\n" in actual_csv_bytes:
        errors.append("z3_findings.csv must be UTF-8 (no BOM) with LF line endings")
    try:
        actual_csv = actual_csv_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"Invalid UTF-8 in z3_findings.csv: {exc}")
    else:
        if actual_csv != expected_csv:
            errors.append("z3_findings.csv is out of sync with z3_findings.json")

    # Verify per-finding integrity, witness arithmetic, and Lean theorem presence
    seen_ids: set[str] = set()
    valid_kinds_by_class = {
        "class_a_penalty_inversion": ("penalty-inversion",),
        "class_b_integer_ratio_unsat": ("integer-unsat",),
        "class_c_boundary_gap_overlap": ("boundary-gap", "boundary-overlap"),
        "class_d_age_period_limitation": (
            "age-boundary-overlap", "period-limitation-clash", "litigation-limitation-clash",
        ),
    }
    valid_taxonomies = {"legislativeDefect", "interpretiveGap", "constructiveLeave"}
    lean_cache: dict[str, tuple[str, set[str]]] = {}
    for f in findings:
        fid = f.get("id", "")
        if not isinstance(fid, str) or not re.fullmatch(r"[0-9a-f]{12}", fid):
            errors.append(f"Invalid finding id: {fid!r}")
        elif fid in seen_ids:
            errors.append(f"Duplicate finding id: {fid}")
        else:
            seen_ids.add(fid)
        defect_class, kind = f.get("defect_class"), f.get("kind")
        allowed_kinds = valid_kinds_by_class.get(defect_class, ()) if isinstance(defect_class, str) else ()
        if not allowed_kinds:
            errors.append(f"Invalid defect_class for {fid}: {defect_class!r}")
        elif kind not in allowed_kinds:
            errors.append(f"Invalid kind for {fid}: {kind!r} not allowed for defect_class {defect_class!r}")
        if f.get("taxonomy") not in valid_taxonomies:
            errors.append(f"Invalid taxonomy for {fid}: {f.get('taxonomy')!r}")
        if not f.get("words") or len(str(f["words"])) < 8:
            errors.append(f"Missing or too-short verbatim words for {fid}")
        if re.search(r"全文第\d+款", str(f.get("citation_zh", ""))):
            errors.append(f"Fabricated unnumbered paragraph citation for {fid}: {f.get('citation_zh')!r}")
        # Do not dispatch a witness to an unrelated replay branch or treat an
        # unknown kind as an unregistered mechanical finding.
        if kind in allowed_kinds:
            _independent_replay_witness(f, errors)
            _check_lean_registration(f, errors)

        if f.get("basis") == "proved":
            decl = str(f.get("lean_decl", ""))
            lfile = str(f.get("lean_file", ""))
            if not decl or not lfile:
                errors.append(f"Proved finding {fid} missing lean_decl or lean_file")
            else:
                if lfile not in lean_cache:
                    lp = ROOT / lfile
                    text = lp.read_text(encoding="utf-8") if lp.is_file() else ""
                    lean_cache[lfile] = (text, _theorem_words(text))
                text, words = lean_cache[lfile]
                if not text:
                    errors.append(f"Missing Lean file {lfile} referenced by {fid}")
                else:
                    short_thm = decl.rsplit(".", 1)[-1]
                    found = (short_thm in words if re.fullmatch(r"\w+", short_thm)
                             else re.search(rf"\btheorem\s+{re.escape(short_thm)}\b", text))
                    if not found:
                        errors.append(f"Missing theorem {short_thm} in {lfile} referenced by {fid}")

    # Verify Markdown report byte-for-byte
    rep_bytes = OUT_REPORT.read_bytes()
    if rep_bytes.startswith(b"\xef\xbb\xbf") or b"\r\n" in rep_bytes:
        errors.append("admin_regs_z3_audit.md must be UTF-8 (no BOM) with LF line endings")
    if not rep_bytes.endswith(b"\n"):
        errors.append("admin_regs_z3_audit.md must end with trailing newline")
    try:
        rep_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"Invalid UTF-8 in admin_regs_z3_audit.md: {exc}")
    try:
        expected_report = render_report_md(payload).encode("utf-8")
    except (KeyError, ArithmeticError, AttributeError, RecursionError, TypeError, ValueError) as exc:
        errors.append(f"Cannot render admin_regs_z3_audit.md from z3_findings.json: {exc}")
    else:
        if rep_bytes != expected_report:
            errors.append("admin_regs_z3_audit.md is out of sync with z3_findings.json")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mirror", type=pathlib.Path, help="Path to pinned lexifina/china-law mirror")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="Run full 584-reg Z3 sweep and write JSON, CSV, and report")
    mode.add_argument(
        "--check",
        action="store_true",
        help="With --mirror: full Z3 sweep byte-for-byte check; without --mirror: offline committed-artifact check",
    )
    mode.add_argument(
        "--check-committed",
        action="store_true",
        help="Validate committed JSON/CSV/Markdown artifacts offline without requiring --mirror",
    )
    args = parser.parse_args(argv)

    if args.check_committed or (args.check and args.mirror is None):
        errs = check_committed_outputs()
        if errs:
            for e in errs:
                print(f"ERROR: {e}", file=sys.stderr)
            return 1
        print("Committed M3.4 admin-regs Z3 findings JSON, CSV, report, and Lean links validated cleanly.")
        return 0

    if not args.mirror or not args.mirror.is_dir():
        parser.error("--mirror <path-to-china-law> is required for --write")

    payload = run_admin_regs_z3_sweep(args.mirror)
    json_text = render_json_text(payload)
    csv_text = render_csv_text(payload["findings"])
    report_text = render_report_md(payload)

    if args.write:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        OUT_REPORT.parent.mkdir(parents=True, exist_ok=True)
        OUT_JSON.write_text(json_text, encoding="utf-8", newline="\n")
        OUT_CSV.write_text(csv_text, encoding="utf-8", newline="\n")
        OUT_REPORT.write_text(report_text, encoding="utf-8", newline="\n")
        s = payload["summary"]
        print(
            f"Wrote {s['total_findings']} Z3 findings across {s['live_admin_regs_scanned']} admin regs "
            f"({s['articles_scanned']:,} articles; {s['distinct_regulations_with_findings']} regs with findings) -> "
            f"{OUT_JSON.relative_to(ROOT)}, {OUT_CSV.relative_to(ROOT)}, {OUT_REPORT.relative_to(ROOT)}"
        )
        return 0

    mismatches = []
    for path, expected in ((OUT_JSON, json_text), (OUT_CSV, csv_text), (OUT_REPORT, report_text)):
        if not path.is_file() or path.read_text(encoding="utf-8") != expected:
            mismatches.append(str(path.relative_to(ROOT)))
    if mismatches:
        print("OUT OF SYNC:", ", ".join(mismatches), file=sys.stderr)
        return 1
    errs = check_committed_outputs()
    if errs:
        for e in errs:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print("Full 584-regulation Z3 sweep reproduced all committed artifacts byte-for-byte.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
