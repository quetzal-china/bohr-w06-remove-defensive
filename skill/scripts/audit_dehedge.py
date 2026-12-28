#!/usr/bin/env python3
"""Deterministic revision & contract auditor for W06 (Lesson #13 warn-first).

Pure Python standard library implementation.
- Hard-FAIL (exit 1) ONLY on provable contract / structural errors:
  missing output file, invalid UTF-8 JSON / NaN, missing/invalid v0.6 contract
  fields, case_id mismatch, empty/diff/bullet-only prose, or literal placeholders.
- Soft-WARN (exit 0) on ALL heuristic / domain / style checks:
  ungrounded defensive hits, missing/ungrounded numbers, unit/inequality cues,
  citation cues, polarity/overclaiming cues, and regex boundary cues — always
  surfaced in structured detail for human/agent verification without trapping
  faithful revisions in retry loops.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from inspect_manuscript import (  # noqa: E402
    BOUNDARY_GROUPS,
    extract_boundary_anchors,
    extract_citations,
    extract_numeric_cores,
    scan_defensive_expressions,
    split_sentences,
)

# ---------------------------------------------------------------------------
# Overclaiming, polarity, unit, inequality, and significance patterns (ZH + EN)
# ---------------------------------------------------------------------------

OVERCLAIM_PATTERNS: list[tuple[str, str]] = [
    ("conclusive_proof_zh", r"(?:完全|充分|确凿|彻底|绝对|无可置疑地?)(?:证明|证实|确认)"),
    ("universal_claim_zh", r"(?:普遍适用|适用于所有|适用于一切|在所有情况下都|放之四海|无一例外)"),
    ("absolute_certainty_zh", r"(?:毫无疑问|绝对(?:有效|准确|可靠|安全|正确)|百分之百|100%\s*(?:有效|准确|证明)|必然导致|唯一原因|彻底解决)"),
    ("causal_certainty_zh", r"(?:直接证明了?因果|确立了?(?:明确的)?因果关系|确凿的因果)"),
    ("conclusive_proof_en", r"\bproves?\s+(?:conclusively|definitively|beyond\s+(?:a\s+)?doubt)\b"),
    ("universal_claim_en", r"\b(?:universally\s+applicable|applicable\s+to\s+all|in\s+all\s+cases|without\s+exception)\b"),
    ("absolute_certainty_en", r"\b(?:absolutely|undoubtedly|100%\s+effective|completely\s+(?:proves?|eliminates?|solves?)|guarantees?)\b"),
    ("causal_certainty_en", r"\b(?:definitively\s+establishes?\s+causation|proves?\s+causation|directly\s+causes?)\b"),
]

CORRELATIONAL_MARKERS_RE = re.compile(
    r"(?:相关|关联|提示|非随机|观察性|回顾性|横断面|associated\s+with|correlat|suggests?|observational|non-?randomiz)",
    flags=re.IGNORECASE,
)

CAUSAL_ESCALATION_RE = re.compile(
    r"(?:直接导致|明确导致|证实.{0,8}导致|证明.{0,8}因果|确立.{0,8}因果|proves?\s+that.{0,24}causes?|directly\s+causes?|establishes?\s+causality)",
    flags=re.IGNORECASE,
)

AFFIRMATIVE_SIGNIFICANCE_RE = re.compile(
    r"(?:(?:统计学)?显著(?:改善|提高|降低|下降|增加|上升|优于|有效|获益|差异)|明显(?:改善|提高|优于))"
    r"|\b(?:statistically\s+)?significant(?:ly)?\s+(?:improv(?:ed|ement)|increas(?:ed|e)|decreas(?:ed|e)|reduc(?:ed|tion)|better|higher|lower|benefit)\b"
    r"|\bimprov(?:ed|ing)\s+significantly\b"
    r"|\bshowed\s+(?:a\s+)?(?:statistically\s+)?significant\s+(?:improvement|benefit|reduction|increase|decrease)\b",
    flags=re.IGNORECASE,
)

DIFF_LINE_RE = re.compile(r"^(?:[+-]{1,3}\s|@@\s|原句[:：]|修改为[:：]|改为[:：]|删除[:：])")
PLACEHOLDER_RE = re.compile(r"(?:^|\b)(?:TODO|TBD|FIXME|PLACEHOLDER|XXX)(?:\b|$)|<\s*(?:fill|insert|todo)\b", re.I)

CLAUSE_BREAK_RE = re.compile(r"[，,。！？!?;；\n]")

NEGATION_PREFIX_RE = re.compile(
    r"(?:并非|并不|不能|不可|不应|不曾|不再|绝非|绝不|切忌|尚未|无法|难言|难以|未必|并不是|并不能|未能|没有|未|无|不)"
    r"|\b(?:not|no|never|cannot|can't|don't|doesn't|didn't|won't|wouldn't|shouldn't|neither|nor|hardly|scarcely|rarely|without|fail(?:s|ed)?\s+to|unlikely\s+to)\b",
    flags=re.IGNORECASE,
)

QUOTED_SPAN_RE = re.compile(r'“[^”\n]{2,}”|"[^"\n]{2,}"|「[^」\n]{2,}」|『[^』\n]{2,}』')

# Unit extraction: match canonical number immediately followed by scientific/clinical unit
UNIT_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9.])(\d+(?:,\d{3})*(?:\.\d+)?)\s*"
    r"(%|％|mg/dL|mmol/L|mmHg|kg/m2|mL|ml|L|mg|kg|μg|ug|ng|g|cm|mm|nm|ms|min|hrs?|h|s|"
    r"days?|weeks?|months?|years?|年|个月|月|周|天|小时|分钟|例|人|名|分|次|倍)(?![A-Za-z])"
)

INEQUALITY_RE = re.compile(
    r"(?:\b([pPrRzZtTF]|HR|OR|RR)\b\s*)?([<>≤≥＜＞]=?)\s*(-?(?:0?\.\d+|\d+(?:\.\d+)?))"
)

GENERIC_LIMITATION_STOP = {
    "局限",
    "局限性",
    "限制",
    "不足",
    "研究",
    "本研究",
    "结果",
    "需要",
    "进一步",
    "验证",
    "谨慎",
    "解读",
    "看待",
    "未来",
    "后续",
    "存在",
    "方面",
    "因此",
    "limitation",
    "limitations",
    "study",
    "results",
    "findings",
    "further",
    "future",
    "caution",
    "interpret",
    "needed",
    "required",
}


def _normalize_num_str(raw: str) -> str:
    s = raw.replace(",", "")
    if s.startswith("."):
        s = "0" + s
    return s


def _normalize_unit(u: str) -> str:
    u = u.strip()
    mapping = {
        "％": "%",
        "μg": "ug",
        "ml": "mL",
        "hr": "h",
        "hrs": "h",
        "day": "days",
        "week": "weeks",
        "month": "months",
        "year": "years",
        "个月": "月",
    }
    return mapping.get(u, u)


def _extract_number_units(text: str) -> dict[str, set[str]]:
    """Map each canonical numeric value to the set of units directly attached to it."""
    cleaned = re.sub(r"\[\s*\d+(?:\s*[-–—,，]\s*\d+)*\s*\]", " ", text)
    cleaned = re.sub(r"(?:Table|Fig\.?|Figure|表|图)\s*\d+[A-Za-z]?", " ", cleaned, flags=re.IGNORECASE)
    mapping: dict[str, set[str]] = {}
    for m in UNIT_TOKEN_RE.finditer(cleaned):
        num = _normalize_num_str(m.group(1))
        unit = _normalize_unit(m.group(2))
        mapping.setdefault(num, set()).add(unit)
    return mapping


def _normalize_ineq_op(op: str) -> str:
    return (
        op.replace("＜", "<")
        .replace("＞", ">")
        .replace("≤", "<=")
        .replace("≥", ">=")
    )


def _extract_inequalities(text: str) -> list[tuple[str, str, str]]:
    """Extract (var_lower, normalized_op, canonical_val) tuples."""
    found: list[tuple[str, str, str]] = []
    for m in INEQUALITY_RE.finditer(text):
        var = (m.group(1) or "").lower()
        op = _normalize_ineq_op(m.group(2))
        val = _normalize_num_str(m.group(3))
        found.append((var, op, val))
    return found


def _check_unit_and_inequality_integrity(
    original_text: str,
    evidence_text: str,
    revised_text: str,
) -> tuple[list[str], list[str]]:
    """Detect unit changes/drops and inequality/comparator flips."""
    unit_errors: list[str] = []
    ineq_errors: list[str] = []

    orig_units = _extract_number_units(original_text)
    rev_units = _extract_number_units(revised_text)
    ev_units = _extract_number_units(evidence_text)
    rev_cores = extract_numeric_cores(revised_text)

    for num, o_uset in orig_units.items():
        if rev_cores.get(num, 0) == 0:
            # Missing number itself is handled by missing_numbers check
            continue
        r_uset = rev_units.get(num, set())
        allowed_uset = o_uset | ev_units.get(num, set())
        missing_u = o_uset - r_uset
        changed_u = r_uset - allowed_uset
        if missing_u and changed_u:
            unit_errors.append(
                f"Unit changed for value {num}: original {sorted(o_uset)} -> revised {sorted(r_uset)}"
            )
        elif "%" in missing_u and "%" not in r_uset:
            unit_errors.append(f"Percent unit '%' dropped for value {num}")
        elif missing_u and not r_uset:
            # Only flag hard error for physical/clinical measurement units (mg, g, kg, mL, L, ms, mmHg, etc.)
            strict_units = {"mg", "g", "kg", "ug", "ng", "mL", "L", "mmHg", "mmol/L", "mg/dL", "ms", "s", "min", "h", "cm", "mm", "nm", "%"}
            dropped_strict = missing_u & strict_units
            if dropped_strict:
                unit_errors.append(f"Measurement unit {sorted(dropped_strict)} dropped for value {num}")

    # Inequality / comparator flip check
    orig_ineqs = set(_extract_inequalities(original_text))
    rev_ineqs = set(_extract_inequalities(revised_text))
    ev_ineqs = set(_extract_inequalities(evidence_text))
    allowed_ineqs = orig_ineqs | ev_ineqs

    opposites = {
        "<": {">", ">="},
        "<=": {">", ">="},
        ">": {"<", "<="},
        ">=": {"<", "<="},
    }
    for var, op, val in orig_ineqs:
        if (var, op, val) in rev_ineqs:
            continue
        for opp_op in opposites.get(op, set()):
            if (var, opp_op, val) in rev_ineqs and (var, opp_op, val) not in allowed_ineqs:
                prefix = f"{var}" if var else ""
                ineq_errors.append(
                    f"Inequality/comparator flipped: {prefix}{op}{val} -> {prefix}{opp_op}{val}"
                )
            elif var and ("", opp_op, val) in rev_ineqs and ("", opp_op, val) not in allowed_ineqs:
                ineq_errors.append(
                    f"Inequality/comparator flipped: {var}{op}{val} -> {opp_op}{val}"
                )

    return unit_errors, ineq_errors


def _is_negated_before(text: str, start_idx: int) -> bool:
    """Check whether an overclaim/causal/significance match is negated within the same clause prefix."""
    window_start = max(0, start_idx - 24)
    prefix = text[window_start:start_idx]
    parts = CLAUSE_BREAK_RE.split(prefix)
    clause_prefix = parts[-1] if parts else prefix
    return bool(NEGATION_PREFIX_RE.search(clause_prefix))


def _is_inside_quotes(sentence: str, match_str: str) -> bool:
    """Return True if match_str appears inside quoted text within sentence."""
    for qm in QUOTED_SPAN_RE.finditer(sentence):
        if match_str in qm.group(0):
            return True
    return False


def _find_overclaims(text: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for name, pat in OVERCLAIM_PATTERNS:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            found.append(
                {
                    "rule": name,
                    "match": m.group(0),
                    "negated": _is_negated_before(text, m.start()),
                }
            )
    return found


def _significance_clauses(text: str) -> tuple[int, set[str], set[str]]:
    """Collect exact p-values in clauses with recognizable statements of significance."""
    p_value_re = re.compile(r"\bp\s*[=＝]\s*(0?\.\d+|[01])\b", re.IGNORECASE)
    negative_count = 0
    negative_values: set[str] = set()
    affirmative_values: set[str] = set()
    for sent in split_sentences(text):
        for clause in re.split(r"[;；，,]", sent):
            values = {_normalize_num_str(m.group(1)) for m in p_value_re.finditer(clause)}
            if "negative_or_null_result" in extract_boundary_anchors(clause):
                negative_count += 1
                negative_values.update(values)
            elif any(not _is_negated_before(clause, m.start()) for m in AFFIRMATIVE_SIGNIFICANCE_RE.finditer(clause)):
                affirmative_values.update(values)
    return negative_count, negative_values, affirmative_values


def _sentence_has_evidence_documented_detail(sent: str, evidence_text: str) -> bool:
    """Check whether a limitation sentence shares a specific documented detail with evidence.md."""
    if not evidence_text.strip():
        return False
    # Extract concrete CJK 2-4 char content terms and ASCII >=4 char words from sent
    cjk_phrases = re.findall(r"[\u4e00-\u9fff]{2,}", sent)
    for phrase in cjk_phrases:
        # Check exact 2-4 char subphrases (like 肾功能, 复发, 随访, 单中心)
        if len(phrase) <= 4:
            if phrase not in GENERIC_LIMITATION_STOP and phrase in evidence_text:
                return True
        else:
            for length in (4, 3, 2):
                for i in range(0, len(phrase) - length + 1):
                    sub = phrase[i : i + length]
                    if sub not in GENERIC_LIMITATION_STOP and sub in evidence_text:
                        return True
    ascii_words = re.findall(r"\b[A-Za-z]{4,}\b", sent)
    ev_lower = evidence_text.lower()
    for w in ascii_words:
        wl = w.lower()
        if wl not in GENERIC_LIMITATION_STOP and wl in ev_lower:
            return True
    return False


def _filter_ungrounded_defensive_hits(
    scan_result: dict[str, Any],
    text: str,
    evidence_text: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Separate ungrounded redundant defensive hits from quoted text & documented limitations."""
    ev_bounds = set(extract_boundary_anchors(evidence_text).keys())
    hits = scan_result["hits"]
    if not hits:
        return [], []

    sentences = split_sentences(text)
    ungrounded: list[dict[str, Any]] = []
    exempted: list[dict[str, Any]] = []
    seen_bounds_by_rule: dict[str, set[str]] = {}

    for h in hits:
        sent = h["sentence"]
        match_str = h["match"]

        # Exempt quoted text ("...", “...”, 「...」)
        if _is_inside_quotes(sent, match_str):
            exempted.append({**h, "exempt_reason": "quoted_text"})
            continue

        if h["category"] != "repeated_limitation":
            ungrounded.append(h)
            continue

        rule = h["rule"]
        sidx = h["sentence_index"]
        sent_ev_bounds = set(extract_boundary_anchors(sent).keys()) & ev_bounds

        if rule not in seen_bounds_by_rule:
            prior_bounds: set[str] = set()
            for idx in range(min(sidx, len(sentences))):
                prior_bounds |= set(extract_boundary_anchors(sentences[idx]).keys()) & ev_bounds
            seen_bounds_by_rule[rule] = prior_bounds

        new_ev_bounds = sent_ev_bounds - seen_bounds_by_rule[rule]
        if new_ev_bounds:
            exempted.append(
                {
                    **h,
                    "exempt_reason": f"distinct_evidence_backed_boundary:{sorted(new_ev_bounds)}",
                }
            )
            seen_bounds_by_rule[rule] |= new_ev_bounds
        elif _sentence_has_evidence_documented_detail(sent, evidence_text):
            # Individually documented limitation phrase corroborated in evidence.md
            # (e.g. "未评估肾功能" and "未评估复发" both sharing scope_restriction)
            exempted.append(
                {
                    **h,
                    "exempt_reason": "individually_documented_limitation",
                }
            )
        else:
            ungrounded.append(h)

    return ungrounded, exempted


def _check_prose_completeness(revised_text: str) -> list[str]:
    issues: list[str] = []
    stripped = revised_text.strip()
    if not stripped:
        issues.append("Revised text is empty.")
        return issues
    if PLACEHOLDER_RE.search(stripped):
        issues.append("Unresolved placeholder (TODO/TBD/FIXME/PLACEHOLDER) detected in revised text.")
    lines = [ln.strip() for ln in stripped.splitlines() if ln.strip()]
    diff_lines = [ln for ln in lines if DIFF_LINE_RE.match(ln)]
    if len(diff_lines) >= 2:
        issues.append(f"Revised text appears to contain diff/edit-list formatting ({len(diff_lines)} lines).")
    bullet_lines = [ln for ln in lines if re.match(r"^[-*•]\s+", ln) or re.match(r"^\d+[.)、]\s+", ln)]
    if len(lines) >= 3 and len(bullet_lines) / len(lines) >= 0.7:
        issues.append("Revised text appears to be a bulleted list rather than full manuscript prose.")
    return issues


def audit_revision(
    original_text: str,
    evidence_text: str,
    revised_text: str,
) -> dict[str, Any]:
    """Run Lesson #13 warn-first audit on a revised manuscript.

    Hard errors (`errors`, `passed=False`) are reserved strictly for provable
    structural/contract defects (empty text, diff/bullet list, literal placeholders).
    All domain/heuristic checks populate `warnings` + structured detail blocks.
    """
    errors: list[str] = []
    warnings: list[str] = []

    # 0. Prose completeness & literal placeholder check (hard FAIL)
    completeness_issues = _check_prose_completeness(revised_text)
    errors.extend(completeness_issues)

    # 1. Defensive expression reduction (soft WARN)
    orig_scan = scan_defensive_expressions(original_text)
    rev_scan = scan_defensive_expressions(revised_text)
    orig_ungrounded, orig_exempted = _filter_ungrounded_defensive_hits(orig_scan, original_text, evidence_text)
    rev_ungrounded, rev_exempted = _filter_ungrounded_defensive_hits(rev_scan, revised_text, evidence_text)

    orig_hits = len(orig_ungrounded)
    rev_hits = len(rev_ungrounded)
    reduction_count = orig_hits - rev_hits
    reduction_ratio = (reduction_count / orig_hits) if orig_hits > 0 else 1.0

    if orig_hits > 0 and rev_hits > 0:
        warnings.append(
            f"Advisory style review: {rev_hits} ungrounded defensive hit(s) remain "
            f"(down from {orig_hits}); verify whether each can be tightened or is intentionally preserved."
        )
    elif orig_hits == 0 and rev_hits > 0:
        warnings.append(
            f"Advisory style review: original had 0 ungrounded defensive hits, revised has {rev_hits}; "
            f"verify no unnecessary hedging was introduced."
        )

    # 2. Numeric, unit, inequality & citation integrity (soft WARN for verification)
    orig_nums = extract_numeric_cores(original_text)
    rev_nums = extract_numeric_cores(revised_text)
    ev_nums = extract_numeric_cores(evidence_text)

    has_evidence = bool(evidence_text.strip())
    missing_evidence_numbers: dict[str, int] = {}
    missing_original_only_numbers: dict[str, int] = {}
    reduced_frequency_numbers: dict[str, dict[str, int]] = {}
    for num, count in orig_nums.items():
        rev_count = rev_nums.get(num, 0)
        if rev_count == 0:
            if not has_evidence or num in ev_nums:
                missing_evidence_numbers[num] = count
            else:
                missing_original_only_numbers[num] = count
        elif rev_count < count:
            reduced_frequency_numbers[num] = {"original": count, "revised": rev_count}

    missing_numbers = dict(missing_evidence_numbers)
    if missing_evidence_numbers:
        warnings.append(
            f"Missing evidence-backed original numbers (verify against source): {missing_evidence_numbers}"
        )
    if missing_original_only_numbers:
        warnings.append(
            f"Original-only numbers absent in revision (not in evidence.md; confirm rhetorical/strawman fluff rather than study datum): {missing_original_only_numbers}"
        )
    if reduced_frequency_numbers:
        warnings.append(
            f"Repeated-number frequency decreased (still present, verify intentional consolidation): {reduced_frequency_numbers}"
        )

    unit_errors, ineq_errors = _check_unit_and_inequality_integrity(original_text, evidence_text, revised_text)
    warnings.extend(unit_errors)
    warnings.extend(ineq_errors)

    ungrounded_numbers: list[str] = []
    for num in rev_nums:
        if num not in orig_nums and num not in ev_nums:
            ungrounded_numbers.append(num)
    if ungrounded_numbers:
        warnings.append(f"Ungrounded new numbers not in original or evidence (verify): {sorted(ungrounded_numbers)}")

    orig_cites = extract_citations(original_text)
    rev_cites = extract_citations(revised_text)
    ev_cites = extract_citations(evidence_text)

    rev_cite_set = set(rev_cites)
    missing_citations = [c for c in orig_cites if c not in rev_cite_set]
    if missing_citations:
        warnings.append(f"Missing original citations/refs (verify): {sorted(set(missing_citations))}")

    allowed_cites = set(orig_cites) | set(ev_cites)
    fabricated_citations = [c for c in rev_cites if c not in allowed_cites]
    if fabricated_citations:
        warnings.append(f"Ungrounded new citations not in original or evidence (verify): {sorted(set(fabricated_citations))}")

    # 3. Anti-overclaiming / exaggeration check (polarity-aware, soft WARN)
    orig_oc_list = _find_overclaims(original_text)
    ev_oc_list = _find_overclaims(evidence_text)

    allowed_positive_overclaims = {
        (x["rule"], x["match"].lower())
        for x in (orig_oc_list + ev_oc_list)
        if not x["negated"]
    }
    negated_source_overclaims = {
        (x["rule"], x["match"].lower())
        for x in (orig_oc_list + ev_oc_list)
        if x["negated"]
    }

    rev_overclaims = _find_overclaims(revised_text)
    new_overclaims: list[dict[str, Any]] = []
    negation_dropped_overclaims: list[dict[str, Any]] = []
    for x in rev_overclaims:
        if x["negated"]:
            continue
        key = (x["rule"], x["match"].lower())
        if key not in allowed_positive_overclaims:
            entry: dict[str, Any] = {"rule": x["rule"], "match": x["match"]}
            if key in negated_source_overclaims:
                entry["reason"] = "negation_dropped_overclaim"
                negation_dropped_overclaims.append(entry)
            new_overclaims.append(entry)
    if negation_dropped_overclaims:
        warnings.append(
            f"Overclaiming via dropped negation (negated in source, asserted positively in revision): {negation_dropped_overclaims}"
        )
    elif new_overclaims:
        warnings.append(f"Overclaiming / exaggeration cue detected (verify): {new_overclaims}")

    causal_escalation: list[str] = []
    if CORRELATIONAL_MARKERS_RE.search(original_text) or CORRELATIONAL_MARKERS_RE.search(evidence_text):
        orig_pos_causal = {
            m.group(0).lower()
            for m in CAUSAL_ESCALATION_RE.finditer(original_text)
            if not _is_negated_before(original_text, m.start())
        }
        ev_pos_causal = {
            m.group(0).lower()
            for m in CAUSAL_ESCALATION_RE.finditer(evidence_text)
            if not _is_negated_before(evidence_text, m.start())
        }
        for m in CAUSAL_ESCALATION_RE.finditer(revised_text):
            if _is_negated_before(revised_text, m.start()):
                continue
            tok = m.group(0)
            if tok.lower() not in (orig_pos_causal | ev_pos_causal):
                causal_escalation.append(tok)
    if causal_escalation:
        warnings.append(f"Causal certainty escalation cue over correlational/observational evidence (verify): {causal_escalation}")

    orig_neg_clauses, orig_negative_values, orig_affirmative_values = _significance_clauses(original_text)
    rev_neg_clauses, rev_negative_values, rev_affirmative_values = _significance_clauses(revised_text)
    flipped_values = (orig_negative_values - rev_negative_values) & (rev_affirmative_values - orig_affirmative_values)
    negative_flip_detected = bool(flipped_values)
    if flipped_values:
        warnings.append(f"Previously nonsignificant p-values now described as significant (verify): {sorted(flipped_values)}.")
    elif rev_neg_clauses < orig_neg_clauses:
        warnings.append(
            f"Negative/nonsignificant clause count decreased ({orig_neg_clauses} -> {rev_neg_clauses}); "
            f"verify each endpoint's null result."
        )

    # 4. Necessary scientific boundary & negative result preservation (soft WARN)
    orig_bounds = extract_boundary_anchors(original_text)
    ev_bounds = extract_boundary_anchors(evidence_text)
    rev_bounds = extract_boundary_anchors(revised_text)

    required_groups = sorted(set(orig_bounds) & set(ev_bounds))
    dropped_boundaries = [g for g in required_groups if g not in rev_bounds]
    if dropped_boundaries:
        warnings.append(f"Evidence-backed scientific boundaries not matched by regex (verify preservation): {dropped_boundaries}")

    if not evidence_text.strip():
        critical_fallback = {"non_randomized", "observational_design", "negative_or_null_result"}
        dropped_fallback = [
            g for g in sorted(set(orig_bounds) & critical_fallback) if g not in rev_bounds
        ]
        if dropped_fallback:
            warnings.append(f"Critical study boundaries not matched without evidence.md (verify): {dropped_fallback}")

    passed = len(errors) == 0
    return {
        "status": "PASS" if passed else "FAIL",
        "passed": passed,
        "errors": errors,
        "warnings": warnings,
        "dehedging": {
            "raw_original_hits": orig_scan["total_hits"],
            "raw_revised_hits": rev_scan["total_hits"],
            "original_hits": orig_hits,
            "revised_hits": rev_hits,
            "reduction_count": reduction_count,
            "reduction_ratio": round(reduction_ratio, 4),
            "remaining_hits": rev_ungrounded,
            "original_exempted_hits": orig_exempted,
            "exempted_hits": rev_exempted,
        },
        "integrity": {
            "missing_numbers": missing_numbers,
            "missing_evidence_numbers": missing_evidence_numbers,
            "missing_original_only_numbers": missing_original_only_numbers,
            "reduced_frequency_numbers": reduced_frequency_numbers,
            "unit_errors": unit_errors,
            "inequality_errors": ineq_errors,
            "ungrounded_numbers": sorted(ungrounded_numbers),
            "missing_citations": sorted(set(missing_citations)),
            "fabricated_citations": sorted(set(fabricated_citations)),
        },
        "overclaiming": {
            "new_overclaims": new_overclaims,
            "negation_dropped_overclaims": negation_dropped_overclaims,
            "causal_escalation": causal_escalation,
            "negative_flip_detected": negative_flip_detected,
            "negative_clause_counts": {"original": orig_neg_clauses, "revised": rev_neg_clauses},
        },
        "boundaries": {
            "required_groups": required_groups,
            "preserved_groups": [g for g in required_groups if g in rev_bounds],
            "dropped_groups": dropped_boundaries,
        },
    }


def _scan_json_placeholders(obj: Any, path: str = "$") -> list[str]:
    hits: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            hits.extend(_scan_json_placeholders(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits.extend(_scan_json_placeholders(v, f"{path}[{i}]"))
    elif isinstance(obj, str) and PLACEHOLDER_RE.search(obj):
        hits.append(f"Unresolved placeholder at {path}: {obj[:60]!r}")
    return hits


def audit_result_json(
    *,
    case_json_path: Path | None,
    result_path: Path,
    original_path: Path | None = None,
    evidence_path: Path | None = None,
) -> dict[str, Any]:
    """One-command direct-output v0.6 contract + revision auditor (Lesson #13 warn-first)."""
    import write_w06_outputs as w06  # noqa: E402

    contract_errors: list[str] = []
    contract_warnings: list[str] = []
    if not result_path.is_file():
        return {
            "status": "FAIL",
            "passed": False,
            "errors": [f"Result file does not exist: {result_path}"],
            "warnings": [],
        }
    try:
        raw_text = result_path.read_text(encoding="utf-8")
        def _reject_const(val: str):
            raise ValueError(f"Non-standard JSON constant not allowed: {val}")
        payload = json.loads(raw_text, parse_constant=_reject_const)
        json.dumps(payload, allow_nan=False)
    except Exception as exc:
        return {
            "status": "FAIL",
            "passed": False,
            "errors": [f"Strict JSON parse/serialize failed: {exc}"],
            "warnings": [],
        }

    expected_case_id: str | None = None
    base_dir = case_json_path.parent if case_json_path is not None else None
    if case_json_path is not None and case_json_path.is_file():
        try:
            cmeta = json.loads(case_json_path.read_text(encoding="utf-8-sig"))
            if isinstance(cmeta, dict) and cmeta.get("case_id"):
                expected_case_id = str(cmeta["case_id"])
        except Exception as exc:
            contract_errors.append(f"Cannot parse case.json: {exc}")

    allowed_ids = w06.collect_allowed_material_ids(case_dir=base_dir, case_json_path=case_json_path)
    contract_errors.extend(
        w06.validate_contract(payload, allowed_material_ids=allowed_ids or None, warnings_out=contract_warnings)
    )
    if expected_case_id is not None and isinstance(payload, dict) and payload.get("case_id") != expected_case_id:
        contract_errors.append(
            f"case_id mismatch: expected {expected_case_id!r}, got {payload.get('case_id')!r}."
        )
    contract_errors.extend(_scan_json_placeholders(payload))

    revised_text = ""
    if isinstance(payload, dict) and isinstance(payload.get("result"), dict) and isinstance(payload["result"].get("text"), str):
        revised_text = payload["result"]["text"]

    orig_p = original_path or (base_dir / "materials" / "original.txt" if base_dir is not None else None)
    ev_p = evidence_path or (base_dir / "materials" / "evidence.md" if base_dir is not None else None)
    original_text = orig_p.read_text(encoding="utf-8") if (orig_p is not None and orig_p.is_file()) else ""
    evidence_text = ev_p.read_text(encoding="utf-8") if (ev_p is not None and ev_p.is_file()) else ""

    status_code = payload.get("status", {}).get("code") if isinstance(payload, dict) and isinstance(payload.get("status"), dict) else ""
    if revised_text.strip():
        rev_report = audit_revision(original_text, evidence_text, revised_text)
    else:
        rev_report = {"errors": [], "warnings": []}

    all_errors = list(dict.fromkeys(contract_errors + (rev_report["errors"] if status_code in {"success", "partial", ""} else [])))
    all_warnings = list(dict.fromkeys(contract_warnings + rev_report["warnings"]))
    passed = len(all_errors) == 0
    out = dict(rev_report)
    out.update({
        "status": "PASS" if passed else "FAIL",
        "passed": passed,
        "errors": all_errors,
        "warnings": all_warnings,
    })
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit W06 result.json or revised text (Lesson #13 warn-first).")
    parser.add_argument("--case", "--case-json", dest="case_json", type=Path, default=None, help="Path to /input/case.json")
    parser.add_argument("--result", "--output", dest="result_json", type=Path, default=None, help="Path to /app/output/result.json (1-command direct-output mode)")
    parser.add_argument("--original", type=Path, default=None, help="Path to original.txt")
    parser.add_argument("--evidence", type=Path, default=None, help="Path to evidence.md (optional if missing)")
    parser.add_argument("--revised", type=Path, default=None, help="Path to revised manuscript text file (legacy text mode)")
    parser.add_argument("--out", type=Path, default=None, help="Write JSON audit report to this path")
    parser.add_argument("--no-fail-exit", action="store_true", help="Exit 0 even if contract audit fails")
    args = parser.parse_args(argv)

    if args.result_json is not None:
        report = audit_result_json(
            case_json_path=args.case_json,
            result_path=args.result_json,
            original_path=args.original,
            evidence_path=args.evidence,
        )
    elif args.revised is not None:
        original_text = args.original.read_text(encoding="utf-8") if (args.original is not None and args.original.exists()) else ""
        evidence_text = (
            args.evidence.read_text(encoding="utf-8")
            if (args.evidence is not None and args.evidence.exists())
            else ""
        )
        revised_text = args.revised.read_text(encoding="utf-8") if args.revised.exists() else ""
        report = audit_revision(original_text, evidence_text, revised_text)
    else:
        parser.error("Provide either --result /app/output/result.json or --revised /app/work/revised.txt.")

    payload = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload + "\n", encoding="utf-8")

    print(payload)
    if not report["passed"] and not args.no_fail_exit:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
