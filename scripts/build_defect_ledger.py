#!/usr/bin/env python3
"""Deterministic unified 2-bucket defect ledger engine for LEAN-CHINA-LAW.

Ingests and deduplicates all 7 defect discovery channels into exactly two
public review buckets:
  1. `confirmed`            (已人工复核实锤 — doctrinally adjudicated items)
  2. `candidate_to_review`  (机器筛出待人工复核 — deduplicated machine-screened
                             candidates awaiting human legal review, each tagged
                             with `has_lean_proof`, exact Lean module/theorems,
                             department, verbatim quote, and review links)

The 7 ingested channels are:
  1. `core_deep_audit`        — results/faults.json (results/summary.json)
  2. `national_static_300`    — results/national_310/faults.jsonl
  3. `national_semantic_300`  — reports/national_300_semantic_audit/survived_candidates.jsonl
                                joined with results/national_300_semantic_audit/proof_index_part_{a,b}.json
  4. `national_z3_300`        — results/national_300_z3/z3_findings.json
                                joined with Part A/B proof indices & deep semantics
  5. `deep_semantics_exposed` — deterministic AST/docstring scanner over CnLaw/Semantics/**/*.lean
                                enforcing the No-Hiding Rule for conflicts exposed during
                                positive deep semantic formalization
  6. `admin_regs_z3`          — results/admin_regs_z3/z3_findings.json (584 State Council admin
                                regulations Z3 sweep linked to CnLaw/Findings/AdminRegsZ3Discoveries.lean)
  7. `ji_static_audit`        — results/ji_static_audit/faults.jsonl (727 SPC/SPP judicial
                                interpretations static audit linked to CnLaw/Generated/JudicialInterpAudit.lean)

Usage:
  python scripts/build_defect_ledger.py
  python scripts/build_defect_ledger.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import quote as url_quote

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import sync_registry  # noqa: E402
from national_batch_audit import (  # noqa: E402
    STATIC_CERTIFICATE, STATIC_DECLS, require_static_witness, static_witness_ids,
)
from topic_base import TopicBaseError, read_base_file  # noqa: E402

SCHEMA_VERSION = "cnlaw.unified_defect_ledger.v1"
GITHUB_REPO = "https://github.com/lean-cn-law/lean-cn-law"
GITHUB_BLOB = f"{GITHUB_REPO}/blob/main"
LEDGER_OUTPUT_REL = Path("results") / "unified_defects_ledger.json"

# Official PRC 8 legal departments + Constitution (aligned to NPC 306-statute taxonomy)
DEPARTMENT_ORDER: tuple[str, ...] = (
    "宪法",
    "宪法相关法",
    "民法商法",
    "行政法",
    "经济法",
    "社会法",
    "生态环境法",
    "刑法",
    "诉讼与非诉讼程序法",
)

DEPARTMENT_META: dict[str, dict[str, Any]] = {
    "宪法": {
        "slug": "constitution",
        "en": "Constitution",
        "issue_number": 442,
    },
    "宪法相关法": {
        "slug": "constitutional-related",
        "en": "Constitutional-Related Law",
        "issue_number": 442,
    },
    "民法商法": {
        "slug": "civil-commercial",
        "en": "Civil & Commercial Law",
        "issue_number": 443,
    },
    "行政法": {
        "slug": "administrative",
        "en": "Administrative Law",
        "issue_number": 444,
    },
    "经济法": {
        "slug": "economic",
        "en": "Economic Law",
        "issue_number": 445,
    },
    "社会法": {
        "slug": "social",
        "en": "Social Law",
        "issue_number": 446,
    },
    "生态环境法": {
        "slug": "ecological-environment",
        "en": "Ecological & Environmental Law",
        "issue_number": 447,
    },
    "刑法": {
        "slug": "criminal",
        "en": "Criminal Law",
        "issue_number": 448,
    },
    "诉讼与非诉讼程序法": {
        "slug": "procedural",
        "en": "Procedural Law",
        "issue_number": 449,
    },
}

SEMANTICS_DIR_TO_DEPT: dict[str, str] = {
    "Constitutional": "宪法相关法",
    "CivilCommercial": "民法商法",
    "Administrative": "行政法",
    "Economic": "经济法",
    "Social": "社会法",
    "Ecology": "生态环境法",
    "Criminal": "刑法",
    "Procedural": "诉讼与非诉讼程序法",
}

CHANNEL_ORDER: tuple[str, ...] = (
    "core_deep_audit",
    "national_semantic_300",
    "national_z3_300",
    "national_static_300",
    "deep_semantics_exposed",
    "admin_regs_z3",
    "ji_static_audit",
)

CHANNEL_LABELS: dict[str, dict[str, str]] = {
    "core_deep_audit": {"zh": "重点法规深度形式化复核", "en": "Core Statute Deep Audit"},
    "national_semantic_300": {"zh": "300 部法律语义对照排查", "en": "300-Law Semantic Screening"},
    "national_z3_300": {"zh": "300 部法律数值与边界自动求解", "en": "300-Law Numeric & Boundary Solver"},
    "national_static_300": {"zh": "300 部法律文本与引用核查", "en": "300-Law Text & Reference Check"},
    "deep_semantics_exposed": {"zh": "专题建模发现的规范冲突", "en": "Conflicts Surfaced During Modeling"},
    "admin_regs_z3": {"zh": "584 部行政法规数值与边界求解", "en": "584 Admin Regs Numeric Solver"},
    "ji_static_audit": {"zh": "727 件司法解释文本与引用核查", "en": "727 Judicial Interpretations Reference Check"},
}


def _fmt_exact_yuan(yuan: Fraction) -> str:
    if yuan == 0:
        return "0 元"
    if yuan >= 10000:
        wan = yuan / 10000
        if wan.denominator == 1:
            return f"{int(wan):,} 万元"
        if (wan * 10).denominator == 1:
            return f"{float(wan):,.1f} 万元"
        if (wan * 100).denominator == 1:
            return f"{float(wan):,.2f} 万元"
    if yuan.denominator == 1:
        return f"{int(yuan):,} 元"
    if (yuan * 100).denominator == 1:
        return f"{float(yuan):,.2f} 元"
    return f"{float(yuan):,.2f} 元（精确值 {yuan.numerator}/{yuan.denominator} 元）"


def _fmt_fen(val: Any) -> str:
    return _fmt_exact_yuan(Fraction(str(val).strip()) / 100)


def _fmt_unit_value(val: Any, unit: str) -> str:
    s = str(val).strip()
    if unit == "pct":
        frac = Fraction(s) * 100
        if frac.denominator == 1:
            return f"{int(frac)}%"
        return f"{float(frac):.2f}".rstrip("0").rstrip(".") + "%"
    if unit == "yuan":
        return _fmt_exact_yuan(Fraction(s))
    return f"{s} {unit}".strip()


def _parse_z3_witness(raw: Any) -> Any:
    if isinstance(raw, dict) and raw:
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return raw.strip()
        return parsed
    return None


def _format_z3_witness_zh(witness: dict[str, Any], raw_kind: str = "") -> str:
    """Translate structured Z3 solver witnesses into intuitive Chinese legal scenarios."""
    if not isinstance(witness, dict) or not witness:
        return ""

    if "base_x_fen" in witness and "lighter_or_low_ceil_fen" in witness:
        base = _fmt_fen(witness["base_x_fen"])
        lo_lo = _fmt_fen(witness["lighter_or_low_floor_fen"])
        lo_hi = _fmt_fen(witness["lighter_or_low_ceil_fen"])
        hi_lo = _fmt_fen(witness["heavier_or_high_floor_fen"])
        hi_hi = _fmt_fen(witness["heavier_or_high_ceil_fen"])
        subkind = str(witness.get("subkind", ""))
        if witness.get("complete_interval_inversion"):
            inv_note = "（区间整体倒挂：高档或较重档上限反低于低档或较轻档下限）"
        elif witness.get("ceiling_inversion") and witness.get("floor_inversion"):
            inv_note = "（法定罚款上限与下限同时倒挂）"
        elif witness.get("ceiling_inversion"):
            inv_note = "（法定罚款上限倒挂）"
        elif witness.get("floor_inversion"):
            inv_note = "（法定罚款下限倒挂）"
        else:
            inv_note = ""
        if subkind == "zero_fallback_inversion":
            text = (
                f"反例情景：无基数（0 元）时兜底定额档法定罚款幅度为 {lo_lo}至 {lo_hi}，"
                f"而计算基数仅为 {base}时，按比例/倍数计罚档反为 {hi_lo}至 {hi_hi}{inv_note}。"
            )
        elif subkind == "severity_tier_inversion":
            text = (
                f"反例情景：取计算基数 {base}时，较轻情形档法定罚款幅度为 {lo_lo}至 {lo_hi}，"
                f"而较重情形档法定罚款幅度反为 {hi_lo}至 {hi_hi}{inv_note}。"
            )
        else:
            text = (
                f"反例情景：基数低于 {base}时的低档法定罚款幅度为 {lo_lo}至 {lo_hi}，"
                f"而基数增至 {base}时切换为高档，法定罚款幅度反为 {hi_lo}至 {hi_hi}{inv_note}。"
            )
        aggr = witness.get("aggravated_zero_fallback")
        if isinstance(aggr, list) and aggr:
            raws = [str(x.get("fix_raw", "")).strip() for x in aggr if isinstance(x, dict) and x.get("fix_raw")]
            if raws:
                text += f"同条加重情形的无基数兜底另规定为“{'；'.join(raws)}”。"
        return text

    if "admin_reconsideration_law_days" in witness:
        law_d = witness["admin_reconsideration_law_days"]
        is_admin_reg = "special_reg_days" in witness or witness.get("norm_level") == "adminRegulation"
        spec_d = witness.get("special_reg_days", witness.get("special_law_days"))
        mn = witness["min_conflict_day"]
        mx = witness["max_conflict_day"]
        win = witness["conflict_window_days"]
        ref_law = "上位法" if is_admin_reg else "《行政复议法》"
        return (
            f"反例情景：本条复议期限为 {spec_d} 日，而《行政复议法》基准期限为 {law_d} 日；"
            f"当事人在第 {mn} 至第 {mx} 日（共 {win} 天窗口期）申请复议时，本条判定已超期，{ref_law}仍允许受理。"
        )

    if "admin_litigation_law_floor_days" in witness:
        law_d = witness["admin_litigation_law_floor_days"]
        is_admin_reg = "special_reg_days" in witness or witness.get("norm_level") == "adminRegulation"
        spec_d = witness.get("special_reg_days", witness.get("special_law_days"))
        mn = witness["min_conflict_day"]
        mx = witness["max_conflict_day"]
        win = witness["conflict_window_days"]
        ref_law = "上位法" if is_admin_reg else "《行政诉讼法》"
        return (
            f"反例情景：本条直接起诉期限为 {spec_d} 日，而《行政诉讼法》法定起诉期限为 6 个月（保守按 {law_d} 日计）；"
            f"当事人在第 {mn} 至第 {mx} 日（共 {win} 天窗口期）起诉时，本条判定已超期，{ref_law}判定有效。"
        )

    if isinstance(witness.get("overlaps"), list) and witness["overlaps"]:
        metric_labels = {
            "deaths": ("死亡人数", "人"),
            "direct_loss_wan": ("直接经济损失", "万元"),
        }
        parts = []
        for ov in witness["overlaps"]:
            if not isinstance(ov, dict):
                continue
            m_name, m_unit = metric_labels.get(str(ov.get("metric", "")), (str(ov.get("metric", "")), ""))
            tiers = " / ".join(str(t) for t in (ov.get("tiers") or []))
            parts.append(f"{m_name} {ov.get('value')} {m_unit}（{tiers}）".strip())
        cnt = witness.get("overlap_count", len(parts))
        return f"反例情景：共有 {cnt} 处分级临界点同时落入相邻两档：{'；'.join(parts)}。"

    if "overlap_value" in witness:
        unit = str(witness.get("unit", ""))
        val_str = _fmt_unit_value(witness["overlap_value"], unit)
        tokens = list(dict.fromkeys(str(t) for t in (witness.get("matched_tokens") or []) if str(t).strip()))
        tok_str = "”与“".join(tokens) if tokens else str(val_str)
        mod_map = {"mandatory": "必处", "discretionary": "可处"}
        mods = [mod_map.get(str(m), str(m)) for m in (witness.get("branch_modalities") or [])]
        detail_parts = []
        if len(mods) == 2 and mods[0] != mods[1]:
            detail_parts.append(f"处罚性质分别为“{mods[0]}”与“{mods[1]}”")
        if "hi_floor_yuan" in witness and "lo_floor_yuan" in witness:
            hi_fl = _fmt_exact_yuan(Fraction(str(witness["hi_floor_yuan"])))
            lo_fl = _fmt_exact_yuan(Fraction(str(witness["lo_floor_yuan"])))
            if "hi_ceil_yuan" in witness and "lo_ceil_yuan" in witness:
                hi_cl = _fmt_exact_yuan(Fraction(str(witness["hi_ceil_yuan"])))
                lo_cl = _fmt_exact_yuan(Fraction(str(witness["lo_ceil_yuan"])))
                detail_parts.append(f"高档罚款幅度为 {hi_fl}至 {hi_cl}，低档为 {lo_fl}至 {lo_cl}")
            else:
                detail_parts.append(f"高档罚款下限为 {hi_fl}，低档罚款下限为 {lo_fl}")
        tail = f"；两档口径冲突（{'，'.join(detail_parts)}）" if detail_parts else "；两档适用结果冲突"
        sp = "" if val_str and ord(val_str[-1]) >= 0x4E00 else " "
        return f"反例情景：当数值恰好等于临界点 {val_str}{sp}时，条文中的“{tok_str}”同时命中{tail}。"

    if "uncovered_value" in witness:
        unit = str(witness.get("unit", ""))
        val_str = _fmt_unit_value(witness["uncovered_value"], unit)
        tokens = list(dict.fromkeys(str(t) for t in (witness.get("matched_tokens") or []) if str(t).strip()))
        tok_str = "”与“".join(tokens) if tokens else "高低两档"
        sp = "" if val_str and ord(val_str[-1]) >= 0x4E00 else " "
        return f"反例情景：当数值恰好等于临界点 {val_str}{sp}时，条文中的“{tok_str}”均未覆盖该点，落入字面规则空白。"

    if "matched_phrase" in witness and "min_threshold" in witness:
        return (
            f"反例情景：按字面“{witness['matched_phrase']}”，当实际募集份额恰好等于法定最低门槛"
            f"（均为 {witness['min_threshold']} 单位）时，反不满足严格大于条件。"
        )

    if "unsat_seats_n" in witness:
        seats = "、".join(str(x) for x in witness["unsat_seats_n"])
        return (
            f"反例情景：按法定差额比例 {witness.get('ratio_lo')} 至 {witness.get('ratio_hi')}，"
            f"当应选名额为 {seats} 人时，不存在满足条件的整数差额人数"
            f"（最小有解名额为 {witness.get('smallest_solvable_n')} 人，对应差额 {witness.get('smallest_solvable_excess_d')} 人）。"
        )

    if "unsat_months" in witness:
        months = "、".join(str(x) for x in witness["unsat_months"])
        return (
            f"反例情景：条文要求提前 {witness.get('lead_months')} 个月办理"
            f"（期限上限 {witness.get('cap_months')} 个月），当实际期限为 {months} 个月时，法定期限约束无解。"
        )

    if "overlap_age_years" in witness and isinstance(witness.get("eligibility_range"), list):
        lo, hi = witness["eligibility_range"][:2]
        return (
            f"反例情景：任职年龄区间为 {lo} 至 {hi} 周岁，而免职门槛同时为 {witness.get('dismissal_threshold')} 周岁；"
            f"在恰好 {witness['overlap_age_years']} 周岁时同时命中任职资格与免职条件。"
        )

    if "first_post_submit_objection_day" in witness:
        return (
            f"反例情景：送审期限为 {witness.get('submit_days')} 日、异议期为 {witness.get('objection_days')} 日；"
            f"自第 {witness['first_post_submit_objection_day']} 日起仍在法定异议期内，但送审节点已过，存在程序衔接空档。"
        )

    pairs = [f"{k}={v}" for k, v in sorted(witness.items()) if not str(k).startswith("patch_")]
    return f"反例情景：自动求解器给出的边界参数为 {'；'.join(pairs)}。"

TOPIC_LABELS: dict[str, dict[str, str]] = {
    "arithmetic_or_penalty_inversion": {"zh": "罚则/税费/量刑数值倒挂或断崖", "en": "Arithmetic / Penalty Inversion or Cliff"},
    "threshold_or_boundary_gap": {"zh": "临界点真空或边界重叠", "en": "Threshold Gap or Overlap"},
    "deadlock_or_contradiction": {"zh": "逻辑矛盾、程序死锁或顺位循环", "en": "Logical Contradiction, Deadlock, or Cycle"},
    "stale_or_broken_ref": {"zh": "援引已废止旧法或失效条号", "en": "Stale or Broken Statutory Reference"},
    "stale_agency_name": {"zh": "机构改革旧称沿用", "en": "Outdated Agency Name"},
    "punctuation_error": {"zh": "法条标点与括号失衡", "en": "Statutory Punctuation Mismatch"},
    "conflicting_definition": {"zh": "跨法法定定义口径分歧", "en": "Cross-Statute Definition Divergence"},
    "procedure_or_limitation_clash": {"zh": "程序期限或救济衔接冲突", "en": "Procedural / Limitation Clash"},
    "obligation_or_ambiguity_gap": {"zh": "权利义务、解释口径或救济空白", "en": "Obligation, Ambiguity, or Remedy Gap"},
    "cross_statute_clash": {"zh": "跨法或上下位法规范冲突", "en": "Cross-Statute / Hierarchy Clash"},
}

# Aggregate or shared multi-statute theorems that must NEVER cause cross-statute merging on theorem equality alone
SHARED_GENERIC_THEOREMS: frozenset[str] = frozenset(
    {
        "CnLaw.Generated.NationalAudit310.all_repealed_citations_verified",
        "CnLaw.Generated.NationalAudit310.all_punctuation_imbalances_verified",
        "CnLaw.Generated.JudicialInterpAudit.all_dangling_para_verified",
        "CnLaw.Generated.JudicialInterpAudit.all_repealed_citations_verified",
        "CnLaw.Generated.JudicialInterpAudit.all_punctuation_imbalances_verified",
        "CnLaw.Semantics.NationalZ3Discoveries.reconsideration_15day_clashes_with_art20",
        "CnLaw.Findings.AdminRegsZ3Discoveries.adminReg_reconsideration_15day_clashes_with_art20",
        "CnLaw.Findings.AdminRegsZ3Discoveries.adminReg_direct_litigation_15day_clashes_with_art46",
        "CnLaw.Findings.AdminRegsZ3Discoveries.financialPenalty_zero_fallback_complete_inversion",
        "CnLaw.Findings.AdminRegsZ3Discoveries.wildlifeReg_zero_catch_inversion",
        "CnLaw.Findings.AdminRegsZ3Discoveries.internetInfo_art19_telecom_art69_ceiling_inversion",
        "CnLaw.Findings.AdminRegsZ3Discoveries.copyrightReg_art36_networkReg_art18_art19_floor_overlap_at_50k",
        "CnLaw.Findings.NationalAudit.Ecological.zeroFallback_inversion_band",
        "CnLaw.Findings.NationalAudit.Ecological.zeroFallback_patched_monotone",
        "CnLaw.Semantics.MovableSecurityPriority.k_cycle_waterfall_impossibility",
        "CnLaw.Semantics.MovableSecurityPriority.cycle3_waterfall_impossibility",
    }
)

_CN_DIGITS: dict[str, int] = {
    "零": 0,
    "〇": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
}

# Other declarations consume an immediate docstring even if the registry does
# not return them as public theorems.
_DOC_CONSUMER_RE = re.compile(
    r"^(?:(?:open|set_option|attribute|variable|universe)\b[^\n]*?\bin\s+)*"
    r"(?:@\[[^\]]*\]\s*|(?:protected|noncomputable|unsafe|partial)\s+)*"
    r"(?:private|def|abbrev|structure|inductive|class|instance|example|lemma|axiom|opaque|"
    r"namespace|section|end)\b"
)
_BLOCK_COMMENT_DELIMITER = re.compile(r"/-|-/")

# Positive / conservation / patch / safety theorem name filters (strictly excluded)
_SEM_SAFE_NAME_RE = re.compile(
    r"(?:"
    r"no_conflict|no_clash|no_gap|no_inversion|no_cliff|no_deadlock|no_divergence|"
    r"no_overlap|no_mismatch|no_contradiction|no_trap|no_paradox|no_drop|no_double|"
    r"no_false_conflict|no_half_gap|no_k_cycle|no_3cycle|no_cycle|acyclic|not_robust|"
    r"agrees?|agree_|patched|repaired|fixed|(?<!non_)monotone|non_decreasing|"
    r"conserve|conservation|consistent|consistency|sound|complete|partition_ok|valid_ok|"
    r"within_bounds|bounded|well_formed|disjoint_ok|eliminates|eliminated|resolves|resolved|"
    r"prevents|prevented|free_of|avoids|safe|preserve|invariant|"
    r"inverted_window_never_active|burden_inversion|proof_inversion|burdens_inversion|"
    r"slpa_fidelity|slpa_strict|slpa_total|slpa_irrefl|slpa_trans|slpa_asymm|"
    r"art415_acyclic_closure"
    r")",
    re.I,
)

# Unmistakable statutory defect/conflict theorem name signals
_SEM_DEFECT_NAME_RE = re.compile(
    r"(?:"
    r"non_monotone|penalty_inversion|ceiling_inversion|double_inversion|"
    r"strictly_below_art\d+_inversion|concrete_\w*_inversion|"
    r"deadlock|pathology\d|3cycle|mutual_priority|pmsi_pledge_conflict|"
    r"simultaneous_timestamp_gap|unregistered_mortgage_gap|"
    r"art403_art414_contradiction|no_asymmetric_union|"
    r"unsat|unsolvable|ceiling_below_\w*_floor|ceiling_drop|ceiling_lower|"
    r"minFine_jump|false_record_gap|false_record_collapses|"
    r"readings_diverge|interpretation_divergence|base_divergence|scope_divergence|"
    r"amount_divergence|dispatch_vs_receipt_asymmetry|hierarchy_downgrade|"
    r"negative_base_trap|empty_eligible_impossible|backfill_empty_others_impossible|"
    r"dilutes_below|zero_quorum|exceeds_actual_debt|same_day_wills_no_unique|"
    r"avoidance_lost|silence_asymmetry|subrogation_depth_asymmetry|"
    r"outdated|stale_ref|shifted_ref|paradox|loophole|bonus_all_six_cliffs|"
    r"probation_cliff_at_36_months|severance_cliff_concrete"
    r")",
    re.I,
)

# Explicit statutory defect/conflict prose inside a theorem's `/-- ... -/` docstring
_SEM_DEFECT_DOC_RE = re.compile(
    r"(?:"
    r"核心缺陷定理|漏洞证明|罚则倒挂|双倒挂|主从倒挂|跨条轻重倒挂|上界倒挂|"
    r"算术断崖|顺位病理|病理\s*[IVX0-9]+|偶数董事会对半僵局|程序死锁|减资死锁|"
    r"基数落空|基数归零|口径分歧|解释分歧|逻辑分歧|字面矛盾|文本冲突|"
    r"文本真空|定义域空白|legislativeDefect|interpretiveGap|无公司罚款依据|"
    r"3-循环|循环优先|双向互优|无法构成非对称"
    r")",
    re.I,
)

# Explicit non-defect disclaimers inside a theorem docstring (respect author annotations)
_SEM_DOC_DISCLAIMER_RE = re.compile(
    r"(?:"
    r"不作为[^。]*入库|不是立法漏洞|非立法漏洞|防误报|守恒定理|"
    r"消除倒挂|消除断崖|消除死锁|无倒挂|无冲突|不触发倒挂|消除病理"
    r")",
    re.I,
)


def cn_to_int(raw: str) -> int:
    s = raw.strip()
    if s.isdigit():
        return int(s)
    total = 0
    cur = 0
    for ch in s:
        if ch in _CN_DIGITS:
            cur = _CN_DIGITS[ch]
        elif ch == "千":
            total += (cur or 1) * 1000
            cur = 0
        elif ch == "百":
            total += (cur or 1) * 100
            cur = 0
        elif ch == "十":
            total += (cur or 1) * 10
            cur = 0
    return total + cur


def normalize_law_name(name: str) -> str:
    clean = name.strip().strip("《》")
    clean = re.sub(r"^中华人民共和国", "", clean)
    return clean.strip()


def parse_primary_law_and_articles(text: str) -> tuple[str, list[int]]:
    # Prefer official PRC statutory titles (avoid matching cited academic paper titles in 《...》)
    statute_laws = re.findall(
        r"《([^》]{2,42}(?:法|法典|条例|规定|办法|解释|规则|决定|通知|公告|宪法))》",
        text,
    )
    law = normalize_law_name(statute_laws[0]) if statute_laws else ""
    if not law:
        # Handle headings like "# 刑法总则：..." or "Civil Code Arts. ..." before generic 《...》 fallback
        if re.search(r"刑法总则|刑法第", text):
            law = "刑法"
        elif re.search(r"民法典|Civil Code", text):
            law = "民法典"
        elif re.search(r"劳动合同法|劳务派遣", text):
            law = "劳动合同法"
        else:
            generic = re.findall(r"《([^》]+)》", text)
            law = normalize_law_name(generic[0]) if generic else ""
    primary_seg = re.split(r"\s*×\s*《|与《|联动《|（结合", text)[0]
    arts = [
        cn_to_int(m)
        for m in re.findall(r"第\s*([0-9一二三四五六七八九十百千零〇两]+)\s*条", primary_seg)
    ]
    if not arts:
        arts = [
            cn_to_int(m)
            for m in re.findall(r"第\s*([0-9一二三四五六七八九十百千零〇两]+)\s*条", text)
        ]
    return law, sorted({a for a in arts if a > 0})


def canonical_department(raw: str, *, lean_file: str = "", law: str = "") -> str:
    dept = (raw or "").strip()
    if dept in DEPARTMENT_META:
        return dept
    if dept in SEMANTICS_DIR_TO_DEPT:
        return SEMANTICS_DIR_TO_DEPT[dept]
    if lean_file:
        m = re.match(r"CnLaw/Semantics/([^/]+)/", lean_file.replace("\\", "/"))
        if m and m.group(1) in SEMANTICS_DIR_TO_DEPT:
            return SEMANTICS_DIR_TO_DEPT[m.group(1)]
    law_norm = normalize_law_name(law)
    if law_norm == "宪法":
        return "宪法"
    if any(k in law_norm for k in ("劳动", "工会", "社会保险", "矿山安全", "母婴保健")):
        return "社会法"
    if any(k in law_norm for k in ("个人所得税", "税收", "商业银行", "反垄断", "出口管制", "价格", "公路")):
        return "经济法"
    if any(k in law_norm for k in ("刑法",)):
        return "刑法"
    if any(k in law_norm for k in ("诉讼", "仲裁", "引渡", "海事诉讼")):
        return "诉讼与非诉讼程序法"
    if any(k in law_norm for k in ("民法典", "公司法", "企业破产法", "证券", "保险", "票据", "海商")):
        return "民法商法"
    if any(k in law_norm for k in ("生态", "环境", "森林", "草原", "水土", "野生动物", "湿地", "矿产")):
        return "生态环境法"
    if any(k in law_norm for k in ("立法法", "选举", "组织法", "国家赔偿")):
        return "宪法相关法"
    return "行政法"


def _classify_admin_reg_department(domain: str, reg_short_title: str) -> str:
    """Map an active State Council administrative regulation into the official 8-department taxonomy."""
    title = normalize_law_name(reg_short_title)
    dom = (domain or "").strip()
    if any(k in title for k in ("证券", "著作权", "信息网络传播权", "特殊标志", "世界博览会标志")):
        return "民法商法"
    if any(k in title for k in ("野生动物", "野生药材", "海洋倾废", "污染环境", "危险废物", "风景名胜区")):
        return "生态环境法"
    if any(k in title for k in ("尘肺病", "劳动", "社会保险", "工伤")):
        return "社会法"
    if dom in {"金融与货币监管", "出口管制与宏观经济", "市场秩序与价格监管"}:
        return "经济法"
    return "行政法"


def _classify_ji_department(citation: str, target_citation: str, words: str = "") -> str:
    """Map an SPC/SPP judicial interpretation finding into the official 8-department taxonomy."""
    m = re.match(r"^《([^》]+)》", citation)
    title = m.group(1) if m else citation
    target = target_citation or ""
    if any(k in title for k in ("劳动争议",)):
        return "社会法"
    if any(k in title for k in ("环境侵权", "生态环境", "矿业权")):
        return "生态环境法"
    if any(k in title for k in ("农村集体土地行政", "国际贸易行政", "行政审判庭")):
        return "行政法"
    if any(
        k in title
        for k in (
            "民事诉讼",
            "刑事诉讼",
            "行政诉讼",
            "仲裁",
            "执行异议",
            "执行案件",
            "债权文书执行",
            "案件管辖",
            "审查起诉期间",
            "综合治理类司法建议",
        )
    ):
        return "诉讼与非诉讼程序法"
    if any(k in title for k in ("毒品", "嫖宿", "拐卖", "刑法")):
        return "刑法"
    if any(k in title for k in ("反不正当竞争", "商业秘密")):
        return "经济法"
    if any(
        k in title
        for k in (
            "公司法",
            "企业破产",
            "专利",
            "知识产权",
            "房屋登记",
            "会计师事务所",
            "船舶碰撞",
            "财产保全错误",
            "脱钩企业",
            "民事",
        )
    ):
        return "民法商法"
    if any(k in target for k in ("民事诉讼法", "刑事诉讼法", "行政诉讼法", "仲裁法")):
        return "诉讼与非诉讼程序法"
    if "刑法" in target:
        return "刑法"
    if any(k in target for k in ("生态环境法典", "环境保护法", "污染防治法")):
        return "生态环境法"
    if any(k in target for k in ("民法典", "民法通则", "物权法", "公司法", "专利法", "海商法")):
        return "民法商法"
    if any(k in target for k in ("反不正当竞争法",)):
        return "经济法"
    return "行政法"


def _parse_ji_citation(citation: str) -> tuple[str, list[int]]:
    """Extract (normalized_title, article_numbers) from a JI citation without capturing numbers inside the title."""
    m = re.match(r"^《([^》]+)》(.*)$", citation.strip())
    if m:
        law = normalize_law_name(m.group(1))
        suffix = m.group(2)
        arts = [
            cn_to_int(x)
            for x in re.findall(r"第\s*([0-9一二三四五六七八九十百千零〇两]+)\s*条", suffix)
        ]
        return law, sorted({a for a in arts if a > 0})
    return parse_primary_law_and_articles(citation)


def map_topic_class(raw_kind: str) -> str:
    k = (raw_kind or "").strip()
    if k in {
        "non-monotone-cliff",
        "penalty-inversion",
        "step-jump",
        "arithmetic_cliff_or_inversion",
        "fine-inversion",
        "fine-cliff",
    }:
        return "arithmetic_or_penalty_inversion"
    if k in {
        "boundary-gap",
        "boundary-overlap",
        "age-boundary-overlap",
        "integer-unsat",
        "threshold_gap_or_overlap",
        "threshold-gap",
        "threshold-overlap",
    }:
        return "threshold_or_boundary_gap"
    if k in {
        "partial-order-deadlock",
        "logical_contradiction_or_deadlock",
        "priority-pathology",
        "deadlock",
    }:
        return "deadlock_or_contradiction"
    if k in {"refToInactive", "danglingRef", "substantive_stale_or_broken_link"}:
        return "stale_or_broken_ref"
    if k == "staleName":
        return "stale_agency_name"
    if k == "punctuation":
        return "punctuation_error"
    if k == "conflictingDefinition":
        return "conflicting_definition"
    if k in {
        "procedure_or_limitation_clash",
        "period-limitation-clash",
        "litigation-limitation-clash",
        "deadline-ordering-gap",
        "deadline-unsat",
    }:
        return "procedure_or_limitation_clash"
    if k in {
        "obligation_or_remedy_gap",
        "ambiguity-or-gap",
        "option-trap",
        "asymmetric-default",
    }:
        return "obligation_or_ambiguity_gap"
    if k in {"cross_statute_or_hierarchy_clash"}:
        return "cross_statute_clash"
    return "obligation_or_ambiguity_gap"


def _make_review_urls(department: str, citation: str, item_id: str, review_bucket: str) -> dict[str, str]:
    issue_num = DEPARTMENT_META.get(department, {}).get("issue_number", 443)
    dept_issue_url = f"{GITHUB_REPO}/issues/{issue_num}"
    title_param = url_quote(f"[法学复核] {citation} ({item_id})", safe="")
    form_url = f"{GITHUB_REPO}/issues/new?template=legal_review.yml&title={title_param}"
    primary = form_url if review_bucket == "confirmed" else dept_issue_url
    return {
        "review_url": primary,
        "department_issue_url": dept_issue_url,
        "review_form_url": form_url,
    }


def _lean_file_priority(lean_file: str) -> int:
    if not lean_file:
        return 99
    if lean_file.startswith("CnLaw/Semantics/"):
        return 1
    if lean_file.startswith("CnLaw/Findings/NationalAudit/"):
        return 2
    if lean_file.startswith("CnLaw/Findings/"):
        return 3
    if lean_file.startswith("CnLaw/Generated/"):
        return 4
    return 5


def _format_articles_zh(articles: list[int]) -> str:
    if not articles:
        return ""
    if len(articles) == 1:
        return f"第{articles[0]}条"
    return "、".join(f"第{a}条" for a in articles)


def _clean_doc_text(raw: str) -> str:
    text = raw.strip()
    text = re.sub(r"\[反空洞锚定理\s*#?\d+[^\]]*\]\s*", "", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _read_block_comment(lines: list[str], index: int, part: str) -> tuple[int, str, str]:
    """Return the block text and the remaining code on its closing line."""
    depth = 1
    body = []
    while True:
        for token in _BLOCK_COMMENT_DELIMITER.finditer(part):
            depth += 1 if token[0] == "/-" else -1
            if depth == 0:
                body.append(part[:token.start()])
                return index, "\n".join(body).strip(), part[token.end():].lstrip()
        body.append(part)
        if index + 1 == len(lines):
            return index, "\n".join(body).strip(), ""
        index += 1
        part = lines[index]


def _extract_theorem_blocks(source: str) -> list[tuple[str, str, str, str]]:
    """Return list of (canonical_name, short_name, immediate_docstring, nearest_section_doc) for public theorems."""
    return list(_theorem_blocks(source.replace("\r\n", "\n")))


# A renderer can assemble multiple independent ledgers in the same process.
# Key on the entire source (including comments) and keep only immutable rows.
@lru_cache(maxsize=2048)
def _theorem_blocks(normalized: str) -> tuple[tuple[str, str, str, str], ...]:
    declarations: dict[str, int] = {}
    continued_lines: dict[int, int | None] = {}
    sync_registry.scan_public_theorems_in_source(normalized, lines=declarations, continued_lines=continued_lines)
    if not declarations:
        return ()
    names_by_line = {line: name for name, line in declarations.items()}

    documents: dict[str, tuple[str, str]] = {}
    lines = normalized.split("\n")
    i = 0
    pending_doc: str = ""
    current_section: str = ""
    while i < len(lines):
        code_start = continued_lines.get(i + 1, 0)
        if code_start is None:
            i += 1
            continue
        s = lines[i][code_start:].strip()
        blank = code_start == 0 and not s
        while s.startswith("/-"):
            marker = s[:3]
            i, text, s = _read_block_comment(lines, i, s[3:] if marker in ("/-!", "/--") else s[2:])
            pending_doc = text if marker == "/--" else ""
            if marker == "/-!" and text:
                current_section = text
        full = names_by_line.get(i + 1)
        if full is not None:
            documents[full] = (pending_doc, current_section)
            pending_doc = ""
        elif blank or _DOC_CONSUMER_RE.match(s):
            pending_doc = ""
        i += 1
    return tuple(
        (name, name.rsplit(".", 1)[-1], *documents.get(name, ("", "")))
        for name in declarations
    )


def _deep_semantics_topic_group(
    short_name: str, doc: str, section_doc: str = ""
) -> tuple[str, list[int], str, bool]:
    """Derive deterministic (group_key, article_numbers, topic_class, articles_explicit) for an exposed semantics theorem."""
    # Check numbered MovableSecurityPriority pathologies first (pathology1..pathology5)
    pm = re.match(r"^pathology(\d)[a-z]?_", short_name, re.I)
    if pm:
        pnum = pm.group(1)
        arts = [int(a) for a in re.findall(r"art(\d+)", short_name, re.I)]
        if pnum == "1" and not arts:
            arts = [403, 414]
        elif pnum == "2" and not arts:
            arts = [403]
        elif pnum == "3" and not arts:
            arts = [415]
        elif pnum == "4" and not arts:
            arts = [416]
        elif pnum == "5" and not arts:
            arts = [414, 415]
        return f"pathology{pnum}", sorted(set(arts)), "deadlock_or_contradiction", True

    if short_name == "no_asymmetric_union_art403_art414":
        return "pathology1", [403, 414], "deadlock_or_contradiction", True
    if "subordination_flip_induces_3cycle" in short_name:
        return "pathology2", [403, 409], "deadlock_or_contradiction", True

    # Extract article numbers from theorem name -> docstring -> nearest section heading (excluding broad multi-article module header)
    arts = [int(a) for a in re.findall(r"art(\d+)", short_name, re.I)]
    explicit = bool(arts)
    if not arts:
        # Exclude secondary interpretation references like "解释第 57 条"
        doc_primary = re.sub(r"解释第\s*[0-9一二三四五六七八九十百千零〇两]+\s*条", "", doc)
        arts = [cn_to_int(a) for a in re.findall(r"第\s*([0-9一二三四五六七八九十百千零〇两]+)\s*条", doc_primary)]
        explicit = bool(arts)
    if not arts and section_doc:
        sec_arts = [cn_to_int(a) for a in re.findall(r"第\s*([0-9一二三四五六七八九十百千零〇两]+)\s*条", section_doc)]
        sec_arts = sorted({a for a in sec_arts if a > 0})
        arts = sec_arts
        # Only treat section header articles as narrow explicit targets when <= 3 articles
        explicit = 0 < len(sec_arts) <= 3
    arts = sorted({a for a in arts if a > 0})

    # Classify topic cleanly
    combined = f"{short_name} {doc}"
    if re.search(r"(?:inversion|cliff|minFine_jump|ceiling_below|ceiling_drop|ceiling_lower|non_monotone|倒挂|断崖)", combined, re.I):
        tcls = "arithmetic_or_penalty_inversion"
    elif re.search(r"(?:deadlock|contradiction|3cycle|cycle|paradox|pathology|impossible|死锁|僵局|矛盾|循环)", combined, re.I):
        tcls = "deadlock_or_contradiction"
    elif re.search(r"(?:dispatch_vs_receipt|deadline|limitation|period|起算|期间)", combined, re.I):
        tcls = "procedure_or_limitation_clash"
    elif re.search(r"(?:outdated|stale_ref|shifted|废止|失效引用)", combined, re.I):
        tcls = "stale_or_broken_ref"
    elif re.search(r"(?:gap|vacuum|boundary|基数落空|空白|真空|无公司罚款依据)", combined, re.I):
        tcls = "threshold_or_boundary_gap"
    else:
        tcls = "obligation_or_ambiguity_gap"

    if arts:
        if set(arts) & {70, 71} and "inversion" in short_name.lower():
            return "art70_71_inversion", [70, 71], tcls, True
        if 253 in arts and ("art252" in short_name.lower() or "withdrawal" in short_name.lower() or "shareholder" in short_name.lower()):
            return "art253_inversion", [253], tcls, True
        if 250 in arts:
            return "art250_inversion", [250], tcls, True
        if 256 in arts:
            return "art256_gap", [256], "arithmetic_or_penalty_inversion", True
        return f"art{'_'.join(str(a) for a in arts[:2])}_{tcls}", arts, tcls, explicit
    return f"topic_{tcls}", arts, tcls, False


def scan_deep_semantics_conflicts(root: Path = ROOT) -> list[dict[str, Any]]:
    """Deterministically scan CnLaw/Semantics/**/*.lean for exposed statutory conflict theorems.

    Enforces the No-Hiding Rule: statutory conflicts, inversions, deadlocks, priority cycles,
    and interpretive divergences proved during positive deep semantic formalization are
    surfaced automatically, while positive conservation/monotonicity/patch theorems and
    author-annotated non-defect observations are filtered out.
    """
    sem_root = root / "CnLaw" / "Semantics"
    if not sem_root.is_dir():
        return []

    findings: list[dict[str, Any]] = []
    for path in sorted(sem_root.rglob("*.lean")):
        rel = path.relative_to(root).as_posix()
        source = path.read_text(encoding="utf-8").replace("\r\n", "\n")

        # Extract module header docstring for law name & fallback articles
        hdr_m = re.search(r"/-!(.*?)-/", source, re.S)
        hdr = hdr_m.group(1) if hdr_m else ""
        hdr_law, hdr_arts = parse_primary_law_and_articles(hdr)
        dept = canonical_department("", lean_file=rel, law=hdr_law)

        # Extract any quoted official text from module header if present
        hdr_quote = ""
        qm = re.search(r"“([^”]{12,260})”", hdr)
        if qm:
            hdr_quote = qm.group(1).strip()

        grouped: dict[str, dict[str, Any]] = {}
        for full_name, short_name, doc, section_doc in _extract_theorem_blocks(source):
            if _SEM_SAFE_NAME_RE.search(short_name):
                continue
            if doc and _SEM_DOC_DISCLAIMER_RE.search(doc):
                continue

            name_hit = bool(_SEM_DEFECT_NAME_RE.search(short_name))
            doc_hit = bool(doc and _SEM_DEFECT_DOC_RE.search(doc))
            if not (name_hit or doc_hit):
                continue

            # Exclude generic multi-statute/impossibility lemmas from creating standalone items
            if full_name in SHARED_GENERIC_THEOREMS:
                continue

            gkey, arts, tcls, explicit = _deep_semantics_topic_group(short_name, doc, section_doc)
            if not arts:
                arts = hdr_arts
                explicit = 0 < len(hdr_arts) <= 3
            law_for_thm = hdr_law
            if not law_for_thm:
                law_for_thm, _ = parse_primary_law_and_articles(doc)
            if not law_for_thm:
                law_for_thm = path.stem

            grp = grouped.setdefault(
                gkey,
                {
                    "law": law_for_thm,
                    "department": dept,
                    "articles": set(),
                    "articles_explicit": explicit,
                    "topic_class": tcls,
                    "lean_file": rel,
                    "theorems": [],
                    "docs": [],
                    "quote": hdr_quote,
                },
            )
            grp["articles"].update(arts)
            grp["articles_explicit"] = grp["articles_explicit"] or explicit
            if full_name not in grp["theorems"]:
                grp["theorems"].append(full_name)
            if doc:
                cleaned_doc = _clean_doc_text(doc)
                if cleaned_doc and cleaned_doc not in grp["docs"]:
                    grp["docs"].append(cleaned_doc)

        for gkey in sorted(grouped):
            grp = grouped[gkey]
            arts_sorted = sorted(grp["articles"])
            law = grp["law"]
            art_label = _format_articles_zh(arts_sorted)
            citation_zh = f"《{law}》{art_label}" if art_label else f"《{law}》"
            summary_zh = grp["docs"][0] if grp["docs"] else f"{citation_zh}存在形式化证成的规则冲突或数值边界问题。"
            # Keep title crisp (<= 90 chars)
            title_zh = summary_zh.split("。")[0].strip()
            if len(title_zh) > 88:
                title_zh = title_zh[:85].rstrip("，、：；") + "…"
            uid_src = f"deep_semantics_exposed|{rel}|{gkey}"
            uid = hashlib.sha256(uid_src.encode("utf-8")).hexdigest()[:12]
            findings.append(
                {
                    "source_channel": "deep_semantics_exposed",
                    "source_id": uid,
                    "law": law,
                    "articles": arts_sorted,
                    "citation_zh": citation_zh,
                    "department": grp["department"],
                    "topic_class": grp["topic_class"],
                    "raw_kind": grp["topic_class"],
                    "priority": "high",
                    "title_zh": title_zh,
                    "summary_zh": " ".join(grp["docs"][:2]) if grp["docs"] else summary_zh,
                    "summary_en": "",
                    "counterexample_zh": "",
                    "quote": grp["quote"],
                    "official_url": "",
                    "has_lean_proof": True,
                    "lean_file": rel,
                    "lean_theorems": sorted(grp["theorems"]),
                    "review_bucket": "candidate_to_review",
                    "taxonomy": None,
                    "_articles_explicit": grp["articles_explicit"],
                }
            )

    return findings


def _load_proof_indices(root: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Load Part A (211) & Part B (182) proof indices and Z3 resolved map."""
    base = root / "results" / "national_300_semantic_audit"
    by_candidate: dict[str, dict[str, Any]] = {}
    z3_resolved: dict[str, dict[str, Any]] = {}

    part_a_path = base / "proof_index_part_a.json"
    if part_a_path.exists():
        pa = json.loads(part_a_path.read_text(encoding="utf-8"))
        for item in pa.get("items", []):
            cid = str(item.get("candidate_id", "")).strip()
            if cid:
                by_candidate[cid] = item
        for z in pa.get("z3_unproved_resolved", []):
            zid = str(z.get("z3_finding_id", "")).strip()
            if zid:
                z3_resolved[zid] = z

    part_b_path = base / "proof_index_part_b.json"
    if part_b_path.exists():
        pb = json.loads(part_b_path.read_text(encoding="utf-8"))
        for item in pb.get("candidates", []):
            cid = str(item.get("candidate_id", "")).strip()
            if cid:
                by_candidate[cid] = item

    return by_candidate, z3_resolved


def _specific_theorems(theorems: list[str]) -> set[str]:
    return {t for t in theorems if t and t not in SHARED_GENERIC_THEOREMS}


def _topics_compatible_for_merge(ch_a: str, topic_a: str, ch_b: str, topic_b: str, raw_a: str = "", raw_b: str = "") -> bool:
    if topic_a == topic_b:
        return True
    pair = {topic_a, topic_b}
    # Never merge stale agency names, punctuation errors, or conflicting definitions into semantic logic defects
    isolated = {"stale_agency_name", "punctuation_error", "conflicting_definition"}
    if topic_a in isolated or topic_b in isolated:
        return False
    # Z3 integer-unsat / boundary-gap vs semantic logical_contradiction_or_deadlock
    if pair == {"threshold_or_boundary_gap", "deadlock_or_contradiction"}:
        return True
    # Core art15 guarantee deadlock (`ambiguity-or-gap`) vs semantic `logical_contradiction_or_deadlock`
    if pair == {"obligation_or_ambiguity_gap", "deadlock_or_contradiction"}:
        if "core_deep_audit" in {ch_a, ch_b}:
            return True
    # Z3 penalty-inversion vs semantic arithmetic / obligation gap on the same article
    if "national_z3_300" in {ch_a, ch_b}:
        if pair == {"arithmetic_or_penalty_inversion", "obligation_or_ambiguity_gap"}:
            return True
        if pair == {"threshold_or_boundary_gap", "procedure_or_limitation_clash"} and raw_b in {"deadline-unsat", "deadline-ordering-gap"}:
            return True
    return False


def _core_semantic_incompatible(core_entry: dict[str, Any], sem_entry: dict[str, Any]) -> bool:
    """Guard distinct legal issues that happen to touch the same article in Core vs Semantic."""
    core_id = core_entry["source_ids"][0]["id"] if core_entry.get("source_ids") else ""
    sem_id = sem_entry.get("source_id", "")
    # Civil Code Art. 1121: `64564114a634` is 3-person confirmed heir-scope divergence;
    # `a74b04053355` is 2-person underReview simultaneous-death model (`sem 23513c342968` matches a74b04053355, NOT 64564114a634).
    if core_id == "64564114a634" and sem_id == "23513c342968":
        return True
    # Individual Income Tax Law Art. 2/3/6: core items concern annual bonus cliffs & deduction traps;
    # sem `532aaf0e8b05` concerns non-resident comprehensive income tax rate.
    if core_entry["law"] == "个人所得税法" and sem_id == "532aaf0e8b05":
        return True
    # Company Law Art. 52: core `98879a7ec5f6` is Art. 52/66 capital-reduction voting denominator;
    # sem `172b0dcf4a85` is dispatch-vs-receipt timing, and `7762c6e95365` is one-person backfill.
    if core_id == "98879a7ec5f6" and sem_id in {"172b0dcf4a85", "7762c6e95365"}:
        return True
    return False


def _merge_into(target: dict[str, Any], inc: dict[str, Any]) -> None:
    """Deterministically merge an incoming channel record into an existing ledger entry."""
    ch = inc["source_channel"]
    if ch not in target["source_channels"]:
        target["source_channels"].append(ch)
        target["source_channels"].sort(key=lambda c: CHANNEL_ORDER.index(c) if c in CHANNEL_ORDER else 99)

    sid_rec = {"channel": ch, "id": inc["source_id"]}
    if sid_rec not in target["source_ids"]:
        target["source_ids"].append(sid_rec)

    # Merge articles
    merged_arts = sorted(set(target["articles"]) | set(inc["articles"]))
    target["articles"] = merged_arts

    # Merge Lean proofs (never lose an existing proof; prefer deeper lean_file as primary)
    if inc.get("has_lean_proof"):
        target["has_lean_proof"] = True
    inc_file = (inc.get("lean_file") or "").strip()
    if inc_file:
        if inc_file not in target["lean_files"]:
            target["lean_files"].append(inc_file)
            target["lean_files"].sort(key=lambda f: (_lean_file_priority(f), f))
        target["lean_file"] = target["lean_files"][0]
    for thm in inc.get("lean_theorems") or []:
        if thm and thm not in target["lean_theorems"]:
            target["lean_theorems"].append(thm)
    target["lean_theorems"].sort()

    # Fill missing descriptive fields without overwriting higher-priority authoritative text
    if not target.get("quote") and inc.get("quote"):
        target["quote"] = inc["quote"]
    if not target.get("counterexample_zh") and inc.get("counterexample_zh"):
        target["counterexample_zh"] = inc["counterexample_zh"]
    if not target.get("summary_en") and inc.get("summary_en"):
        target["summary_en"] = inc["summary_en"]
    if not target.get("official_url") and inc.get("official_url"):
        target["official_url"] = inc["official_url"]
    if inc.get("priority") == "high":
        target["priority"] = "high"


def _make_entry(inc: dict[str, Any]) -> dict[str, Any]:
    lean_file = (inc.get("lean_file") or "").strip()
    lean_files = [lean_file] if lean_file else []
    lean_theorems = sorted({t for t in (inc.get("lean_theorems") or []) if t})
    has_proof = bool(inc.get("has_lean_proof") and (lean_file or lean_theorems))
    return {
        "id": f"{inc['source_channel']}:{inc['source_id']}",
        "primary_id": inc["source_id"],
        "review_bucket": inc["review_bucket"],
        "taxonomy": inc.get("taxonomy"),
        "law": inc["law"],
        "articles": sorted({a for a in inc.get("articles", []) if a > 0}),
        "citation_zh": inc["citation_zh"],
        "department": inc["department"],
        "department_en": DEPARTMENT_META.get(inc["department"], {}).get("en", inc["department"]),
        "topic_class": inc["topic_class"],
        "topic_label_zh": TOPIC_LABELS.get(inc["topic_class"], {}).get("zh", inc["topic_class"]),
        "topic_label_en": TOPIC_LABELS.get(inc["topic_class"], {}).get("en", inc["topic_class"]),
        "priority": inc.get("priority", "standard"),
        "title_zh": inc["title_zh"],
        "summary_zh": inc["summary_zh"],
        "summary_en": inc.get("summary_en", ""),
        "counterexample_zh": inc.get("counterexample_zh", ""),
        "quote": inc.get("quote", ""),
        "official_url": inc.get("official_url", ""),
        "has_lean_proof": has_proof,
        "lean_file": lean_file,
        "lean_files": lean_files,
        "lean_theorems": lean_theorems,
        "source_channels": [inc["source_channel"]],
        "source_ids": [{"channel": inc["source_channel"], "id": inc["source_id"]}],
        "_raw_kind": inc.get("raw_kind", ""),
    }


def build_ledger(root: Path = ROOT, *, include_source_proofs: bool = False) -> dict[str, Any]:
    """Build the complete deduplicated 2-bucket defect ledger deterministically."""
    from review_ledger import apply_proof_scopes

    proof_by_cand, z3_resolved_a = _load_proof_indices(root)
    apply_proof_scopes(root, proof_by_cand)

    # Raw channel counters for funnel transparency
    channel_raw_counts: dict[str, int] = {ch: 0 for ch in CHANNEL_ORDER}
    entries: list[dict[str, Any]] = []

    def add_source(inc: dict[str, Any], matched: dict[str, Any] | None = None) -> dict[str, Any]:
        if matched is None:
            matched = _make_entry(inc)
            entries.append(matched)
        else:
            _merge_into(matched, inc)
        if include_source_proofs:
            # The public unions lose which source supplied a shared reference.
            matched.setdefault("_source_proofs", {})[inc["source_id"]] = {
                "lean_file": inc["lean_file"],
                "lean_theorems": sorted(set(inc["lean_theorems"])),
            }
        return matched

    # ------------------------------------------------------------------
    # Channel 1: Core deep audit (results/faults.json)
    # ------------------------------------------------------------------
    faults_path = root / "results" / "faults.json"
    if faults_path.exists():
        raw_faults = json.loads(faults_path.read_text(encoding="utf-8"))
        core_rows = raw_faults if isinstance(raw_faults, list) else raw_faults.get("faults", [])
        channel_raw_counts["core_deep_audit"] = len(core_rows)
        for row in core_rows:
            cit = str(row.get("citation_zh", "")).strip()
            law, arts = parse_primary_law_and_articles(cit)
            lean_file = str(row.get("lean_file", "")).strip()
            lean_decl = str(row.get("lean_decl", "")).strip()
            dept = canonical_department("", lean_file=lean_file, law=law)
            review_status = str(row.get("reviewStatus", "")).strip()
            bucket = "confirmed" if review_status == "confirmed" else "candidate_to_review"
            expl_zh = str(row.get("explanation_zh", "")).strip()
            title_zh = expl_zh.split("。")[0].strip() if expl_zh else cit
            if len(title_zh) > 88:
                title_zh = title_zh[:85].rstrip("，、：；") + "…"
            inc = {
                "source_channel": "core_deep_audit",
                "source_id": str(row.get("id", "")).strip(),
                "law": law or cit,
                "articles": arts,
                "citation_zh": cit,
                "department": dept,
                "topic_class": map_topic_class(str(row.get("kind", ""))),
                "raw_kind": str(row.get("kind", "")),
                "priority": "high",
                "title_zh": title_zh,
                "summary_zh": expl_zh,
                "summary_en": str(row.get("explanation_en", "")).strip(),
                "counterexample_zh": "",
                "quote": str(row.get("words", "")).strip(),
                "official_url": "",
                "has_lean_proof": bool(lean_file and lean_decl),
                "lean_file": lean_file,
                "lean_theorems": [lean_decl] if lean_decl else [],
                "review_bucket": bucket,
                "taxonomy": str(row.get("taxonomy", "")).strip() if bucket == "confirmed" else None,
            }
            add_source(inc)

    # ------------------------------------------------------------------
    # Channel 3: National 300-statute dual-LLM semantic audit + Part A/B proofs
    # (Ingested right after Core so Z3 & Static & Deep-Semantics can join cleanly onto rich semantic entries)
    # ------------------------------------------------------------------
    sem_path = root / "reports" / "national_300_semantic_audit" / "survived_candidates.jsonl"
    sem_entry_by_cand_id: dict[str, dict[str, Any]] = {}
    sem_proved_raw = 0
    sem_doctrinal_raw = 0
    if sem_path.exists():
        sem_rows = [
            json.loads(line)
            for line in sem_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        channel_raw_counts["national_semantic_300"] = len(sem_rows)
        for row in sem_rows:
            cid = str(row.get("id", "")).strip()
            pinfo = proof_by_cand.get(cid, {})
            pstatus = str(pinfo.get("proof_status", "")).strip()
            has_proof = pstatus.startswith("lean_proved") and bool(pinfo.get("lean_file"))
            if has_proof:
                sem_proved_raw += 1
            else:
                sem_doctrinal_raw += 1
            law = normalize_law_name(str(row.get("short_title") or row.get("title") or ""))
            arts = [int(a) for a in (row.get("articles") or []) if isinstance(a, int) and a > 0]
            if not arts and isinstance(row.get("primary_article"), int) and row["primary_article"] > 0:
                arts = [row["primary_article"]]
            arts = sorted(set(arts))
            art_label = _format_articles_zh(arts)
            citation_zh = f"《{law}》{art_label}" if art_label else f"《{law}》"
            dept = canonical_department(str(row.get("department", "")), law=law)
            tcls = map_topic_class(str(row.get("category", "")))
            title_zh = str(row.get("refined_title") or row.get("headline") or citation_zh).strip()
            summary_zh = str(row.get("analysis") or row.get("skeptic_reason") or title_zh).strip()
            if "scope_title" in pinfo:
                title_zh, summary_zh = pinfo["scope_title"], pinfo["summary_zh"]
            priority = "high" if str(row.get("severity", "")).lower() == "high" or str(pinfo.get("priority", "")).lower() == "high" else "standard"

            inc = {
                "source_channel": "national_semantic_300",
                "source_id": cid,
                "law": law,
                "articles": arts,
                "citation_zh": citation_zh,
                "department": dept,
                "topic_class": tcls,
                "raw_kind": str(row.get("category", "")),
                "priority": priority,
                "title_zh": title_zh,
                "summary_zh": summary_zh,
                "summary_en": "",
                "counterexample_zh": str(row.get("counterexample", "")).strip(),
                "quote": str(row.get("quote", "")).strip(),
                "official_url": "",
                "has_lean_proof": has_proof,
                "lean_file": str(pinfo.get("lean_file", "")).strip() if has_proof else "",
                "lean_theorems": list(pinfo.get("theorems") or []) if has_proof else [],
                "review_bucket": "candidate_to_review",
                "taxonomy": None,
            }

            # Deduplicate ONLY against Core entries (distinct survived_candidates rows are already deduplicated upstream)
            inc_spec_thms = _specific_theorems(inc["lean_theorems"])
            matched: dict[str, Any] | None = None
            for existing in entries:
                if "core_deep_audit" not in existing["source_channels"]:
                    continue
                if existing["law"] != inc["law"]:
                    continue
                if _core_semantic_incompatible(existing, inc):
                    continue
                if inc_spec_thms and (inc_spec_thms & _specific_theorems(existing["lean_theorems"])):
                    matched = existing
                    break
                if (set(inc["articles"]) & set(existing["articles"])) and _topics_compatible_for_merge(
                    "core_deep_audit",
                    existing["topic_class"],
                    "national_semantic_300",
                    inc["topic_class"],
                    existing.get("_raw_kind", ""),
                    inc["raw_kind"],
                ):
                    matched = existing
                    break
            sem_entry_by_cand_id[cid] = add_source(inc, matched)

    # ------------------------------------------------------------------
    # Channel 4: National 300-statute M3.4 Z3 solver (results/national_300_z3/z3_findings.json)
    # ------------------------------------------------------------------
    z3_path = root / "results" / "national_300_z3" / "z3_findings.json"
    z3_proved_raw = 0
    if z3_path.exists():
        z3_obj = json.loads(z3_path.read_text(encoding="utf-8"))
        z3_rows = z3_obj.get("findings", [])
        channel_raw_counts["national_z3_300"] = len(z3_rows)
        for row in z3_rows:
            zid = str(row.get("id", "")).strip()
            cit = str(row.get("citation_zh", "")).strip()
            law, arts = parse_primary_law_and_articles(cit)
            dept = canonical_department(str(row.get("department", "")), law=law)
            raw_kind = str(row.get("kind", "")).strip()
            tcls = map_topic_class(raw_kind)
            lean_file = str(row.get("lean_file", "")).strip()
            lean_decl = str(row.get("lean_decl", "")).strip()
            lean_thms = [lean_decl] if lean_decl else []

            # Enrich Z3 items resolved in Part A / Part B / LaborDispatchFine so 36/36 link to exact proofs
            explicit_sem_cid = ""
            if zid in z3_resolved_a:
                zr = z3_resolved_a[zid]
                explicit_sem_cid = str(zr.get("semantic_candidate_id", "")).strip()
                if not lean_file:
                    lean_file = str(zr.get("lean_file", "")).strip()
                for t in zr.get("theorems") or []:
                    if t and t not in lean_thms:
                        lean_thms.append(t)

            if not lean_file:
                # Match against proved Part A/B semantic records on same (law, article)
                for cid, pinfo in proof_by_cand.items():
                    if not str(pinfo.get("proof_status", "")).startswith("lean_proved"):
                        continue
                    plaw = normalize_law_name(str(pinfo.get("law", "")))
                    parts = [cn_to_int(m) for m in re.findall(r"第([0-9一二三四五六七八九十百千零〇两]+)条", str(pinfo.get("article", "")))]
                    if plaw == law and (set(arts) & set(parts)):
                        lean_file = str(pinfo.get("lean_file", "")).strip()
                        lean_thms = list(pinfo.get("theorems") or [])
                        explicit_sem_cid = cid
                        break

            has_proof = bool(lean_file and lean_thms)
            if has_proof:
                z3_proved_raw += 1

            expl_zh = str(row.get("explanation_zh", "")).strip()
            title_zh = expl_zh.split("。")[0].strip() if expl_zh else cit
            if len(title_zh) > 88:
                title_zh = title_zh[:85].rstrip("，、：；") + "…"
            witness_obj = _parse_z3_witness(row.get("z3_witness"))
            counter_zh = ""
            if isinstance(witness_obj, dict) and witness_obj:
                counter_zh = _format_z3_witness_zh(witness_obj, raw_kind)
            elif isinstance(witness_obj, str) and witness_obj:
                counter_zh = f"反例情景：{witness_obj}"

            inc = {
                "source_channel": "national_z3_300",
                "source_id": zid,
                "law": law or cit,
                "articles": arts,
                "citation_zh": cit,
                "department": dept,
                "topic_class": tcls,
                "raw_kind": raw_kind,
                "priority": "high",
                "title_zh": title_zh,
                "summary_zh": expl_zh,
                "summary_en": str(row.get("explanation_en", "")).strip(),
                "counterexample_zh": counter_zh,
                "quote": str(row.get("words", "")).strip(),
                "official_url": str(row.get("official_url", "")).strip(),
                "has_lean_proof": has_proof,
                "lean_file": lean_file,
                "lean_theorems": lean_thms,
                "review_bucket": "candidate_to_review",
                "taxonomy": None,
            }

            matched: dict[str, Any] | None = None
            if explicit_sem_cid and explicit_sem_cid in sem_entry_by_cand_id:
                matched = sem_entry_by_cand_id[explicit_sem_cid]
            else:
                inc_spec = _specific_theorems(lean_thms)
                for existing in entries:
                    if existing["law"] != inc["law"]:
                        continue
                    if inc_spec and (inc_spec & _specific_theorems(existing["lean_theorems"])):
                        matched = existing
                        break
                    if (
                        row.get("in_semantic_audit")
                        and (set(inc["articles"]) & set(existing["articles"]))
                        and _topics_compatible_for_merge(
                            existing["source_channels"][0],
                            existing["topic_class"],
                            "national_z3_300",
                            inc["topic_class"],
                            existing.get("_raw_kind", ""),
                            raw_kind,
                        )
                    ):
                        matched = existing
                        break
            add_source(inc, matched)

    # ------------------------------------------------------------------
    # Channel 2: National 300-statute static audit (results/national_310/faults.jsonl)
    # ------------------------------------------------------------------
    static_path = root / "results" / "national_310" / "faults.jsonl"
    if static_path.exists():
        static_rows = [
            json.loads(line)
            for line in static_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        channel_raw_counts["national_static_300"] = len(static_rows)
        static_lean_file = STATIC_CERTIFICATE
        static_theorems = None
        static_witnesses = {}
        for row in static_rows:
            sid = str(row.get("id", "")).strip()
            cit = str(row.get("citation", "")).strip()
            law, arts = parse_primary_law_and_articles(cit)
            dept = canonical_department(str(row.get("department", "")), law=law)
            raw_kind = str(row.get("kind", "")).strip()
            tcls = map_topic_class(raw_kind)
            is_proved = str(row.get("basis", "")).strip() == "proved"
            raw_decl = row.get("lean_decl")
            lean_decl = "" if raw_decl is None else str(raw_decl).strip()
            label = f"national_static_300 {sid}"
            if is_proved:
                if lean_decl != STATIC_DECLS.get(raw_kind):
                    raise ValueError(f"{label}: invalid {raw_kind} declaration: {lean_decl!r}")
                if static_theorems is None:
                    lean_abs = root / static_lean_file
                    if not lean_abs.is_file():
                        raise ValueError(f"{label}: missing {static_lean_file}")
                    source = lean_abs.read_text(encoding="utf-8")
                    static_theorems = set(sync_registry.scan_public_theorems_in_source(source))
                    static_witnesses = static_witness_ids(source)
                if lean_decl not in static_theorems:
                    raise ValueError(f"{label}: missing theorem {lean_decl}")
                require_static_witness(static_witnesses, raw_kind, row.get("id"))
            elif lean_decl:
                raise ValueError(f"{label}: non-proved declaration")
            expl_zh = str(row.get("explanation", "")).strip()
            title_zh = expl_zh.split("。")[0].strip() if expl_zh else cit
            if len(title_zh) > 88:
                title_zh = title_zh[:85].rstrip("，、：；") + "…"

            inc = {
                "source_channel": "national_static_300",
                "source_id": sid,
                "law": law or cit,
                "articles": arts,
                "citation_zh": cit,
                "department": dept,
                "topic_class": tcls,
                "raw_kind": raw_kind,
                "priority": "high" if is_proved else "standard",
                "title_zh": title_zh,
                "summary_zh": expl_zh,
                "summary_en": "",
                "counterexample_zh": "",
                "quote": str(row.get("words", "")).strip(),
                "official_url": str(row.get("official_url", "")).strip(),
                "has_lean_proof": is_proved,
                "lean_file": static_lean_file if is_proved else "",
                "lean_theorems": [lean_decl] if lean_decl else [],
                "review_bucket": "candidate_to_review",
                "taxonomy": None,
            }

            # Merge refToInactive static hits into matching stale_or_broken_ref semantic/static entries on same (law, article)
            matched = None
            if tcls == "stale_or_broken_ref" and arts:
                for existing in entries:
                    if (
                        existing["law"] == inc["law"]
                        and existing["topic_class"] == "stale_or_broken_ref"
                        and (set(existing["articles"]) & set(arts))
                    ):
                        matched = existing
                        break
            add_source(inc, matched)

    # ------------------------------------------------------------------
    # Channel 6: State Council 584 Admin-Reg M3.4 Z3 Sweep (results/admin_regs_z3/z3_findings.json)
    # ------------------------------------------------------------------
    admin_z3_path = root / "results" / "admin_regs_z3" / "z3_findings.json"
    admin_z3_proved_raw = 0
    if admin_z3_path.exists():
        admin_z3_obj = json.loads(admin_z3_path.read_text(encoding="utf-8"))
        admin_z3_rows = admin_z3_obj.get("findings", [])
        channel_raw_counts["admin_regs_z3"] = len(admin_z3_rows)
        verified_file_theorems: dict[str, set[str]] = {}
        seen_admin_z3_ids: set[str] = set()
        for row in admin_z3_rows:
            azid = str(row.get("id", "")).strip()
            if not azid or azid in seen_admin_z3_ids:
                raise ValueError(f"Missing or duplicate admin_regs_z3 id: {azid!r}")
            seen_admin_z3_ids.add(azid)

            cit = str(row.get("citation_zh", "")).strip()
            parsed_law, arts = parse_primary_law_and_articles(cit)
            law = normalize_law_name(str(row.get("reg_short_title") or "")) or parsed_law or cit
            dept = _classify_admin_reg_department(str(row.get("domain", "")), law)
            raw_kind = str(row.get("kind", "")).strip()
            tcls = map_topic_class(raw_kind)

            is_proved = str(row.get("basis", "")).strip() == "proved"
            lean_file = str(row.get("lean_file", "")).strip() if is_proved else ""
            lean_decl = str(row.get("lean_decl", "")).strip() if is_proved else ""
            if is_proved:
                if not lean_file or not lean_decl:
                    raise ValueError(f"admin_regs_z3 proved finding {azid} missing lean_file or lean_decl")
                lean_abs = root / lean_file
                if not lean_abs.is_file():
                    raise ValueError(f"admin_regs_z3 finding {azid} points to missing Lean file: {lean_file}")
                if lean_file not in verified_file_theorems:
                    verified_file_theorems[lean_file] = set(
                        sync_registry.scan_public_theorems_in_source(lean_abs.read_text(encoding="utf-8"))
                    )
                if lean_decl not in verified_file_theorems[lean_file]:
                    raise ValueError(
                        f"admin_regs_z3 finding {azid} references unverified Lean theorem {lean_decl} in {lean_file}"
                    )
                admin_z3_proved_raw += 1

            expl_zh = str(row.get("explanation_zh", "")).strip()
            title_zh = expl_zh.split("。")[0].strip() if expl_zh else cit
            if len(title_zh) > 88:
                title_zh = title_zh[:85].rstrip("，、：；") + "…"

            witness_obj = _parse_z3_witness(row.get("z3_witness"))
            counter_zh = ""
            if isinstance(witness_obj, dict) and witness_obj:
                counter_zh = _format_z3_witness_zh(witness_obj, raw_kind)
            elif isinstance(witness_obj, str) and witness_obj:
                counter_zh = f"反例情景：{witness_obj}"

            inc = {
                "source_channel": "admin_regs_z3",
                "source_id": azid,
                "law": law,
                "articles": arts,
                "citation_zh": cit,
                "department": dept,
                "topic_class": tcls,
                "raw_kind": raw_kind,
                "priority": "high" if is_proved else "standard",
                "title_zh": title_zh,
                "summary_zh": expl_zh,
                "summary_en": str(row.get("explanation_en", "")).strip(),
                "counterexample_zh": counter_zh,
                "quote": str(row.get("words", "")).strip(),
                "official_url": str(row.get("official_url", "")).strip(),
                "has_lean_proof": is_proved,
                "lean_file": lean_file,
                "lean_theorems": [lean_decl] if lean_decl else [],
                "review_bucket": "candidate_to_review",
                "taxonomy": None,
            }

            inc_spec = _specific_theorems(inc["lean_theorems"])
            matched = None
            for existing in entries:
                if existing["source_channels"] == ["admin_regs_z3"]:
                    continue
                if existing["law"] != inc["law"]:
                    continue
                if inc_spec and (inc_spec & _specific_theorems(existing["lean_theorems"])):
                    matched = existing
                    break
                if (set(inc["articles"]) & set(existing["articles"])) and _topics_compatible_for_merge(
                    existing["source_channels"][0],
                    existing["topic_class"],
                    "admin_regs_z3",
                    inc["topic_class"],
                    existing.get("_raw_kind", ""),
                    raw_kind,
                ):
                    matched = existing
                    break
            add_source(inc, matched)

    # ------------------------------------------------------------------
    # Channel 7: 727 SPC/SPP Judicial Interpretations Static Audit (results/ji_static_audit/faults.jsonl)
    # ------------------------------------------------------------------
    ji_static_path = root / "results" / "ji_static_audit" / "faults.jsonl"
    ji_static_proved_raw = 0
    ji_static_mechanical_raw = 0
    if ji_static_path.exists():
        ji_rows = [
            json.loads(line)
            for line in ji_static_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        channel_raw_counts["ji_static_audit"] = len(ji_rows)
        ji_lean_file = "CnLaw/Generated/JudicialInterpAudit.lean"
        ji_lean_abs = root / ji_lean_file
        ji_verified_thms: set[str] = set()
        if ji_lean_abs.is_file():
            ji_verified_thms = set(
                sync_registry.scan_public_theorems_in_source(ji_lean_abs.read_text(encoding="utf-8"))
            )
        seen_ji_ids: set[str] = set()
        for row in ji_rows:
            jid = str(row.get("id", "")).strip()
            if not jid or jid in seen_ji_ids:
                raise ValueError(f"Missing or duplicate ji_static_audit id: {jid!r}")
            seen_ji_ids.add(jid)

            cit = str(row.get("citation", "")).strip()
            law, arts = _parse_ji_citation(cit)
            target_cit = str(row.get("target_citation", "")).strip()
            words = str(row.get("words", "")).strip()
            dept = _classify_ji_department(cit, target_cit, words)
            raw_kind = str(row.get("kind", "")).strip()
            tcls = map_topic_class(raw_kind)

            basis = str(row.get("basis", "")).strip()
            is_proved = basis == "proved"
            lean_decl = str(row.get("lean_decl", "")).strip() if is_proved else ""
            if is_proved:
                if not ji_lean_abs.is_file():
                    raise ValueError(f"ji_static_audit proved finding {jid} missing Lean file: {ji_lean_file}")
                if not lean_decl or lean_decl not in ji_verified_thms:
                    raise ValueError(
                        f"ji_static_audit proved finding {jid} references unverified Lean theorem {lean_decl!r} in {ji_lean_file}"
                    )
                ji_static_proved_raw += 1
            else:
                ji_static_mechanical_raw += 1

            expl_zh = str(row.get("explanation", "")).strip()
            title_zh = expl_zh.split("。")[0].strip() if expl_zh else cit
            if len(title_zh) > 88:
                title_zh = title_zh[:85].rstrip("，、：；") + "…"

            inc = {
                "source_channel": "ji_static_audit",
                "source_id": jid,
                "law": law or cit,
                "articles": arts,
                "citation_zh": cit,
                "department": dept,
                "topic_class": tcls,
                "raw_kind": raw_kind,
                "priority": "high" if is_proved else "standard",
                "title_zh": title_zh,
                "summary_zh": expl_zh,
                "summary_en": "",
                "counterexample_zh": "",
                "quote": words,
                "official_url": str(row.get("official_url", "")).strip(),
                "has_lean_proof": is_proved,
                "lean_file": ji_lean_file if is_proved else "",
                "lean_theorems": [lean_decl] if lean_decl else [],
                "review_bucket": "candidate_to_review",
                "taxonomy": None,
            }

            matched = None
            if tcls == "stale_or_broken_ref" and arts:
                for existing in entries:
                    if existing["source_channels"] == ["ji_static_audit"]:
                        continue
                    if (
                        existing["law"] == inc["law"]
                        and existing["topic_class"] == "stale_or_broken_ref"
                        and (set(existing["articles"]) & set(arts))
                    ):
                        matched = existing
                        break
            add_source(inc, matched)

    # ------------------------------------------------------------------
    # Channel 5: Deep-Semantics Exposed Conflicts Scanner (CnLaw/Semantics/**/*.lean)
    # ------------------------------------------------------------------
    deep_exposed = scan_deep_semantics_conflicts(root)
    channel_raw_counts["deep_semantics_exposed"] = len(deep_exposed)
    deep_exposed_new_unique = 0
    for inc in deep_exposed:
        inc_spec = _specific_theorems(inc["lean_theorems"])
        matched = None
        for existing in entries:
            # Never collapse two distinct deep_semantics_exposed groups from the same file into each other
            if existing["source_channels"] == ["deep_semantics_exposed"]:
                continue
            if existing["law"] != inc["law"]:
                continue
            if inc_spec and (inc_spec & _specific_theorems(existing["lean_theorems"])):
                matched = existing
                break
            # Same lean_file + overlapping article (e.g. Company/Basic.lean, LaborContract/Basic.lean, IncomeTax.lean)
            if (
                inc["lean_file"] in existing["lean_files"]
                and (set(inc["articles"]) & set(existing["articles"]))
            ):
                matched = existing
                break
            # Same (law, article) + compatible topic class (only when articles are explicitly scoped, not a broad module header)
            if inc.get("_articles_explicit", True) and (set(inc["articles"]) & set(existing["articles"])) and _topics_compatible_for_merge(
                existing["source_channels"][0],
                existing["topic_class"],
                "deep_semantics_exposed",
                inc["topic_class"],
                existing.get("_raw_kind", ""),
                inc["raw_kind"],
            ):
                if existing["source_ids"] and existing["source_ids"][0]["id"] == "98879a7ec5f6":
                    continue
                matched = existing
                break
        add_source(inc, matched)
        if matched is None:
            deep_exposed_new_unique += 1

    # ------------------------------------------------------------------
    # Finalize entries: attach review URLs, Lean GitHub URLs, strip internal fields, sort deterministically
    # ------------------------------------------------------------------
    dept_rank = {d: i for i, d in enumerate(DEPARTMENT_ORDER)}
    for e in entries:
        e.pop("_raw_kind", None)
        urls = _make_review_urls(e["department"], e["citation_zh"], e["primary_id"], e["review_bucket"])
        e.update(urls)
        e["lean_file_url"] = f"{GITHUB_BLOB}/{e['lean_file']}" if e["lean_file"] else ""
        e["source_ids"].sort(key=lambda x: (CHANNEL_ORDER.index(x["channel"]) if x["channel"] in CHANNEL_ORDER else 99, x["id"]))

    entries.sort(
        key=lambda e: (
            0 if e["review_bucket"] == "confirmed" else 1,
            0 if e["has_lean_proof"] else 1,
            0 if e["priority"] == "high" else 1,
            dept_rank.get(e["department"], 99),
            e["law"],
            e["articles"][0] if e["articles"] else 999999,
            e["id"],
        )
    )

    confirmed = [e for e in entries if e["review_bucket"] == "confirmed"]
    candidates = [e for e in entries if e["review_bucket"] == "candidate_to_review"]

    confirmed_by_taxonomy = Counter(e["taxonomy"] for e in confirmed if e.get("taxonomy"))
    candidates_with_lean = sum(1 for e in candidates if e["has_lean_proof"])
    candidates_doctrinal_only = len(candidates) - candidates_with_lean
    total_with_lean = sum(1 for e in entries if e["has_lean_proof"])

    by_department: list[dict[str, Any]] = []
    for dept in DEPARTMENT_ORDER:
        d_entries = [e for e in entries if e["department"] == dept]
        d_conf = sum(1 for e in d_entries if e["review_bucket"] == "confirmed")
        d_cand = len(d_entries) - d_conf
        d_cand_proved = sum(1 for e in d_entries if e["review_bucket"] == "candidate_to_review" and e["has_lean_proof"])
        meta = DEPARTMENT_META[dept]
        by_department.append(
            {
                "department": dept,
                "department_en": meta["en"],
                "slug": meta["slug"],
                "issue_number": meta["issue_number"],
                "issue_url": f"{GITHUB_REPO}/issues/{meta['issue_number']}",
                "total": len(d_entries),
                "confirmed": d_conf,
                "candidate_to_review": d_cand,
                "candidate_with_lean_proof": d_cand_proved,
                "candidate_doctrinal_only": d_cand - d_cand_proved,
            }
        )

    channel_dedup_counts = {
        ch: sum(1 for e in entries if ch in e["source_channels"]) for ch in CHANNEL_ORDER
    }

    total_raw = sum(channel_raw_counts.values())
    total_dedup = len(entries)
    review_progress_pct = round((len(confirmed) / max(1, total_dedup)) * 100.0, 2)

    return {
        "schema_version": SCHEMA_VERSION,
        "buckets": {
            "confirmed": {
                "label_zh": "已人工复核确认",
                "label_en": "Confirmed & Doctrinally Adjudicated",
            },
            "candidate_to_review": {
                "label_zh": "机器筛出待人工复核",
                "label_en": "Machine-Screened Candidates Awaiting Review",
            },
        },
        "summary": {
            "total_deduplicated": total_dedup,
            "confirmed_total": len(confirmed),
            "confirmed_by_taxonomy": {
                "legislativeDefect": int(confirmed_by_taxonomy.get("legislativeDefect", 0)),
                "interpretiveGap": int(confirmed_by_taxonomy.get("interpretiveGap", 0)),
                "constructiveLeave": int(confirmed_by_taxonomy.get("constructiveLeave", 0)),
            },
            "candidate_to_review_total": len(candidates),
            "candidate_with_lean_proof": candidates_with_lean,
            "candidate_doctrinal_only": candidates_doctrinal_only,
            "total_with_lean_proof": total_with_lean,
            "review_progress_pct": review_progress_pct,
            "raw_channel_counts": channel_raw_counts,
            "raw_total_before_dedup": total_raw,
            "deduplicated_merged_count": total_raw - total_dedup,
            "channel_dedup_presence": channel_dedup_counts,
            "semantic_300_proved_raw": sem_proved_raw,
            "semantic_300_doctrinal_only_raw": sem_doctrinal_raw,
            "z3_300_proved_raw": z3_proved_raw,
            "admin_regs_z3_proved_raw": admin_z3_proved_raw,
            "ji_static_proved_raw": ji_static_proved_raw,
            "ji_static_mechanical_raw": ji_static_mechanical_raw,
            "deep_semantics_exposed_scanned": channel_raw_counts["deep_semantics_exposed"],
            "deep_semantics_exposed_new_unique": deep_exposed_new_unique,
        },
        "by_department": by_department,
        "channels": CHANNEL_LABELS,
        "topics": TOPIC_LABELS,
        "items": entries,
    }


def render_ledger_json(root: Path = ROOT) -> str:
    return json.dumps(build_ledger(root), ensure_ascii=False, indent=2) + "\n"


def check_topic_ledger(root: Path = ROOT, *, base: str | None = None) -> int:
    """Validate unified 2-bucket ledger generation deterministically in isolation.

    Topic PRs do not need to edit ``results/unified_defects_ledger.json`` (post-merge
    ``sync-status.yml`` refreshes it centrally). Always verifies deterministic build and
    the exact 2-bucket partition invariant; when ``base`` is given, rejects stale partial
    edits to ``results/unified_defects_ledger.json``.
    """
    out_path = root / LEDGER_OUTPUT_REL
    if not out_path.is_file():
        print(f"MISSING: {LEDGER_OUTPUT_REL}", file=sys.stderr)
        return 1
    rendered = render_ledger_json(root)
    if render_ledger_json(root) != rendered:
        print("Non-deterministic unified defect ledger generation", file=sys.stderr)
        return 1
    ledger = json.loads(rendered)
    s = ledger["summary"]
    if s["confirmed_total"] + s["candidate_to_review_total"] != s["total_deduplicated"]:
        print("Unified defect ledger 2-bucket partition invariant violated", file=sys.stderr)
        return 1
    if base is not None:
        rel = LEDGER_OUTPUT_REL.as_posix()
        try:
            prev = read_base_file(root, base, rel)
        except TopicBaseError as exc:
            print(exc, file=sys.stderr)
            return 1
        if prev is not None:
            cur = out_path.read_text(encoding="utf-8").replace("\r\n", "\n")
            prev_norm = prev.replace("\r\n", "\n")
            if cur != prev_norm and cur != rendered:
                print(
                    f"Restore base {rel} or regenerate the complete ledger with scripts/build_defect_ledger.py",
                    file=sys.stderr,
                )
                return 1
    print(
        f"Topic unified defect ledger check passed in isolation "
        f"(total={s['total_deduplicated']}, confirmed={s['confirmed_total']}, "
        f"candidate_to_review={s['candidate_to_review_total']})."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify results/unified_defects_ledger.json is up to date without writing",
    )
    parser.add_argument(
        "--check-topic",
        action="store_true",
        help="Validate unified defect ledger deterministically in isolation for topic PRs",
    )
    parser.add_argument(
        "--base",
        help="Base commit SHA for detecting partial edits to results/unified_defects_ledger.json in PRs",
    )
    args = parser.parse_args(argv)

    if args.base is not None and (not args.check_topic or not re.fullmatch(r"[a-f0-9]{40}", args.base)):
        parser.error("--base requires --check-topic and a full commit SHA")
    if args.check_topic and args.check:
        parser.error("--check-topic cannot be combined with --check")

    if args.check_topic:
        return check_topic_ledger(ROOT, base=args.base)

    out_path = ROOT / LEDGER_OUTPUT_REL
    rendered = render_ledger_json(ROOT)
    if args.check:
        if not out_path.exists():
            print(f"MISSING: {LEDGER_OUTPUT_REL}", file=sys.stderr)
            return 1
        current = out_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        if current != rendered:
            print(f"OUT OF SYNC: {LEDGER_OUTPUT_REL}", file=sys.stderr)
            return 1
        ledger = json.loads(rendered)
        s = ledger["summary"]
        print(
            f"Unified 2-bucket defect ledger check passed "
            f"(total={s['total_deduplicated']}, confirmed={s['confirmed_total']}, "
            f"candidate_to_review={s['candidate_to_review_total']}, "
            f"candidate_with_lean_proof={s['candidate_with_lean_proof']})."
        )
        return 0

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8", newline="\n")
    ledger = json.loads(rendered)
    s = ledger["summary"]
    print(
        f"Wrote {LEDGER_OUTPUT_REL}: total={s['total_deduplicated']} "
        f"(confirmed={s['confirmed_total']}, candidate_to_review={s['candidate_to_review_total']}, "
        f"candidate_with_lean_proof={s['candidate_with_lean_proof']}, "
        f"deep_semantics_exposed_new_unique={s['deep_semantics_exposed_new_unique']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
