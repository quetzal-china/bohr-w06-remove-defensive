#!/usr/bin/env python3
"""Deterministic revision auditor for W06 (removing redundant defensive expressions).

Pure Python standard library implementation. Compares original.txt, evidence.md,
and the revised manuscript to verify:
1. Redundant defensive expression hits drop significantly (target 0 or minimal).
2. 100% of original key numbers, ranges, units, and citations are preserved.
3. Zero overclaiming / exaggeration introduced ("去冗不夸大").
4. All evidence-backed scientific boundaries and negative results are preserved.
5. Output is complete prose, not a diff or bullet-only change list.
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
    extract_boundary_anchors,
    extract_citations,
    extract_numeric_cores,
    scan_defensive_expressions,
)

# ---------------------------------------------------------------------------
# Overclaiming / exaggeration patterns (ZH + EN)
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

DIFF_LINE_RE = re.compile(r"^(?:[+-]{1,3}\s|@@\s|原句[:：]|修改为[:：]|改为[:：]|删除[:：])")

CLAUSE_BREAK_RE = re.compile(r"[，,。！？!?;；\n]")

NEGATION_PREFIX_RE = re.compile(
    r"(?:并非|并不|不能|不可|不应|不曾|不再|绝非|绝不|切忌|尚未|无法|难言|难以|未必|并不是|并不能|未能|没有|未|无|不)"
    r"|\b(?:not|no|never|cannot|can't|don't|doesn't|didn't|won't|wouldn't|shouldn't|neither|nor|hardly|scarcely|rarely|without|fail(?:s|ed)?\s+to|unlikely\s+to)\b",
    flags=re.IGNORECASE,
)


def _is_negated_before(text: str, start_idx: int) -> bool:
    """Check whether an overclaim/causal match is negated within the same clause prefix."""
    window_start = max(0, start_idx - 24)
    prefix = text[window_start:start_idx]
    # Restrict to the current clause after the last punctuation break
    parts = CLAUSE_BREAK_RE.split(prefix)
    clause_prefix = parts[-1] if parts else prefix
    return bool(NEGATION_PREFIX_RE.search(clause_prefix))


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


def _filter_ungrounded_defensive_hits(
    scan_result: dict[str, Any],
    text: str,
    evidence_text: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Separate ungrounded redundant defensive hits from evidence-backed distinct limitations.

    If a 'repeated_limitation' hit occurs in a sentence that states a distinct
    evidence-backed boundary group (present in evidence.md and not already covered
    by an earlier sentence sharing that limitation stem), exempt it so legitimate
    multi-point limitations are not falsely penalized.
    """
    ev_bounds = set(extract_boundary_anchors(evidence_text).keys())
    hits = scan_result["hits"]
    if not ev_bounds or not hits:
        return list(hits), []

    # Track boundary groups covered in sentences for each repeated_limitation rule
    sentences = [s.strip() for s in re.split(r"(?<=[。！？!?;；\n])|(?<=\.)\s+(?=[A-Z0-9])", text) if s and s.strip()]
    ungrounded: list[dict[str, Any]] = []
    exempted: list[dict[str, Any]] = []

    seen_bounds_by_rule: dict[str, set[str]] = {}
    for h in hits:
        if h["category"] != "repeated_limitation":
            ungrounded.append(h)
            continue

        rule = h["rule"]
        sidx = h["sentence_index"]
        sent = h["sentence"]
        sent_ev_bounds = set(extract_boundary_anchors(sent).keys()) & ev_bounds

        # Populate earlier sentences' boundary groups for this rule once
        if rule not in seen_bounds_by_rule:
            prior_bounds: set[str] = set()
            for idx in range(min(sidx, len(sentences))):
                prior_bounds |= set(extract_boundary_anchors(sentences[idx]).keys()) & ev_bounds
            seen_bounds_by_rule[rule] = prior_bounds

        # Distinct evidence-backed boundary not yet covered in earlier limitation sentences
        new_ev_bounds = sent_ev_bounds - seen_bounds_by_rule[rule]
        if new_ev_bounds:
            exempted.append(
                {
                    **h,
                    "exempt_reason": f"distinct_evidence_backed_boundary:{sorted(new_ev_bounds)}",
                }
            )
            seen_bounds_by_rule[rule] |= new_ev_bounds
        else:
            ungrounded.append(h)

    return ungrounded, exempted


def _check_prose_completeness(revised_text: str) -> list[str]:
    issues: list[str] = []
    stripped = revised_text.strip()
    if not stripped:
        issues.append("Revised text is empty.")
        return issues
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
    """Run all deterministic audit checks on a revised manuscript."""
    errors: list[str] = []
    warnings: list[str] = []

    # 0. Prose completeness check
    completeness_issues = _check_prose_completeness(revised_text)
    errors.extend(completeness_issues)

    # 1. Defensive expression reduction (exempting distinct evidence-backed limitations)
    orig_scan = scan_defensive_expressions(original_text)
    rev_scan = scan_defensive_expressions(revised_text)
    orig_ungrounded, _ = _filter_ungrounded_defensive_hits(orig_scan, original_text, evidence_text)
    rev_ungrounded, rev_exempted = _filter_ungrounded_defensive_hits(rev_scan, revised_text, evidence_text)

    orig_hits = len(orig_ungrounded)
    rev_hits = len(rev_ungrounded)
    reduction_count = orig_hits - rev_hits
    reduction_ratio = (reduction_count / orig_hits) if orig_hits > 0 else 1.0

    if orig_hits > 0:
        if orig_hits <= 3:
            # For light hedging (1-3 hits), require strict reduction without forcing an impossible 0
            max_allowed_residual = orig_hits - 1
        else:
            max_allowed_residual = max(1, int(orig_hits * 0.25))

        if rev_hits > max_allowed_residual:
            errors.append(
                f"Insufficient de-hedging: original had {orig_hits} ungrounded redundant defensive hits, "
                f"revised still has {rev_hits} (allowed <= {max_allowed_residual})."
            )
        elif rev_hits > 0:
            warnings.append(
                f"Revised text still has {rev_hits} ungrounded defensive hit(s) (down from {orig_hits}); verify each is justified."
            )
    else:
        if rev_hits > 0:
            errors.append(
                f"Regression: original had 0 ungrounded defensive hits, but revised introduced {rev_hits} hit(s)."
            )

    # 2. Numeric & citation integrity (100% zero loss, zero tampering)
    orig_nums = extract_numeric_cores(original_text)
    rev_nums = extract_numeric_cores(revised_text)
    ev_nums = extract_numeric_cores(evidence_text)

    missing_numbers: dict[str, int] = {}
    for num, count in orig_nums.items():
        if rev_nums[num] < count:
            missing_numbers[num] = count - rev_nums[num]
    if missing_numbers:
        errors.append(f"Missing or altered original numbers: {missing_numbers}")

    # Check for newly introduced numbers that appear in neither original nor evidence
    ungrounded_numbers: list[str] = []
    for num in rev_nums:
        if num not in orig_nums and num not in ev_nums:
            ungrounded_numbers.append(num)
    if ungrounded_numbers:
        errors.append(f"Ungrounded new numbers not in original or evidence: {sorted(ungrounded_numbers)}")

    orig_cites = extract_citations(original_text)
    rev_cites = extract_citations(revised_text)
    ev_cites = extract_citations(evidence_text)

    rev_cite_set = set(rev_cites)
    missing_citations = [c for c in orig_cites if c not in rev_cite_set]
    if missing_citations:
        errors.append(f"Missing original citations/refs: {sorted(set(missing_citations))}")

    allowed_cites = set(orig_cites) | set(ev_cites)
    fabricated_citations = [c for c in rev_cites if c not in allowed_cites]
    if fabricated_citations:
        errors.append(f"Ungrounded new citations not in original or evidence: {sorted(set(fabricated_citations))}")

    # 3. Anti-overclaiming / exaggeration check ("去冗不夸大", polarity-aware)
    orig_oc_list = _find_overclaims(original_text)
    ev_oc_list = _find_overclaims(evidence_text)

    # Only POSITIVE (non-negated) assertions in original/evidence can whitelist a positive match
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
            entry = {"rule": x["rule"], "match": x["match"]}
            if key in negated_source_overclaims:
                entry["reason"] = "negation_dropped_overclaim"
                negation_dropped_overclaims.append(entry)
            new_overclaims.append(entry)
    if negation_dropped_overclaims:
        errors.append(
            f"Overclaiming via dropped negation (negated in source, asserted positively in revision): {negation_dropped_overclaims}"
        )
    elif new_overclaims:
        errors.append(f"Overclaiming / exaggeration introduced: {new_overclaims}")

    # Causal certainty escalation check (polarity-aware)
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
        errors.append(f"Causal certainty escalation over correlational/observational evidence: {causal_escalation}")

    # 4. Necessary scientific boundary & negative result preservation
    orig_bounds = extract_boundary_anchors(original_text)
    ev_bounds = extract_boundary_anchors(evidence_text)
    rev_bounds = extract_boundary_anchors(revised_text)

    # Boundaries corroborated by BOTH evidence.md and original.txt MUST remain
    required_groups = sorted(set(orig_bounds) & set(ev_bounds))
    dropped_boundaries = [g for g in required_groups if g not in rev_bounds]
    if dropped_boundaries:
        errors.append(f"Evidence-backed scientific boundaries dropped: {dropped_boundaries}")

    # If evidence.md is empty (missing evidence scenario), still protect original negative_or_null_result & non_randomized
    if not evidence_text.strip():
        critical_fallback = {"non_randomized", "observational_design", "negative_or_null_result"}
        dropped_fallback = [
            g for g in sorted(set(orig_bounds) & critical_fallback) if g not in rev_bounds
        ]
        if dropped_fallback:
            errors.append(f"Critical study boundaries dropped without evidence support: {dropped_fallback}")

    passed = len(errors) == 0
    return {
        "passed": passed,
        "errors": errors,
        "warnings": warnings,
        "dehedging": {
            "original_hits": orig_hits,
            "revised_hits": rev_hits,
            "reduction_count": reduction_count,
            "reduction_ratio": round(reduction_ratio, 4),
            "remaining_hits": rev_ungrounded,
            "exempted_hits": rev_exempted,
        },
        "integrity": {
            "missing_numbers": missing_numbers,
            "ungrounded_numbers": sorted(ungrounded_numbers),
            "missing_citations": sorted(set(missing_citations)),
            "fabricated_citations": sorted(set(fabricated_citations)),
        },
        "overclaiming": {
            "new_overclaims": new_overclaims,
            "negation_dropped_overclaims": negation_dropped_overclaims,
            "causal_escalation": causal_escalation,
        },
        "boundaries": {
            "required_groups": required_groups,
            "preserved_groups": [g for g in required_groups if g in rev_bounds],
            "dropped_groups": dropped_boundaries,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit revised manuscript against original and evidence.")
    parser.add_argument("--original", type=Path, required=True, help="Path to original.txt")
    parser.add_argument("--evidence", type=Path, default=None, help="Path to evidence.md (optional if missing)")
    parser.add_argument("--revised", type=Path, required=True, help="Path to revised manuscript text file")
    parser.add_argument("--out", type=Path, default=None, help="Write JSON audit report to this path")
    parser.add_argument("--no-fail-exit", action="store_true", help="Exit 0 even if audit fails")
    args = parser.parse_args(argv)

    original_text = args.original.read_text(encoding="utf-8") if args.original.exists() else ""
    evidence_text = (
        args.evidence.read_text(encoding="utf-8")
        if (args.evidence is not None and args.evidence.exists())
        else ""
    )
    revised_text = args.revised.read_text(encoding="utf-8") if args.revised.exists() else ""

    report = audit_revision(original_text, evidence_text, revised_text)
    payload = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload + "\n", encoding="utf-8")

    print(payload)
    if not report["passed"] and not args.no_fail_exit:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
