#!/usr/bin/env python3
"""Inspect scientific manuscript and evidence materials for W06 de-hedging.

Pure Python standard library implementation. Parses case.json, original.txt,
and evidence.md, scans for 5 categories of redundant defensive expressions,
extracts quantitative/citation anchors and evidence-backed scientific boundary
anchors, and reports any material gaps.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# 1. Five categories of redundant defensive expressions (ZH + EN)
# ---------------------------------------------------------------------------

DEFENSIVE_PATTERNS: dict[str, list[tuple[str, str]]] = {
    "boilerplate_disclaimer": [
        (
            "strawman_universal_denial_zh",
            r"(?:并不能|无法|不可|不应|切忌|绝不能)(?:据此|简单地?)?(?:推论|推断|推广|外推|认为|证明|得出).{0,28}(?:所有|一切|普遍|全部|绝对|任何情况)",
        ),
        (
            "universal_applicability_denial_zh",
            r"(?:并非|并不|不能保证)(?:适用于)?(?:所有|一切|全部|普遍)(?:情况|人群|场景|条件)?",
        ),
        (
            "reader_skepticism_zh",
            r"(?:读者|学界|临床医生)应(?:当|该)?(?:对(?:此|该|这些)?(?:结果|发现|结论))?(?:保持|持|继续)(?:高度|充分|极度)?(?:谨慎|存疑|怀疑|审慎)",
        ),
        (
            "continue_doubt_zh",
            r"(?:仍应|应当|需要)?(?:对(?:结果|结论|发现))?继续存疑",
        ),
        (
            "cannot_exclude_all_zh",
            r"尚不能(?:完全|彻底)排除(?:所有|一切|全部)(?:可能|潜在)?(?:因素|干扰|混杂|解释)",
        ),
        (
            "strawman_universal_denial_en",
            r"\b(?:cannot|should\s+not|must\s+not)\s+be\s+(?:generalized|extrapolated|interpreted|taken)\s+(?:to\s+all|as\s+universal|as\s+applicable\s+to\s+all)\b",
        ),
        (
            "reader_skepticism_en",
            r"\breaders?\s+should\s+(?:remain\s+skeptical|interpret\s+(?:these\s+)?(?:results|findings)\s+with\s+(?:extreme|utmost|great)\s+caution)\b",
        ),
    ],
    "stacked_hedging": [
        (
            "stacked_modal_zh",
            r"(?:可能|或许|似乎|大概|也许|在某种程度上|在一定程度上|初步|略微)(?:会|也|仍|还)?(?:在某种程度上|在一定程度上|可能|或许|似乎|大概|也许|初步|略微|倾向于)",
        ),
        (
            "double_tentative_verb_zh",
            r"(?:初步|大致|略微|隐约)(?:地)?(?:表明|提示|显示|说明).{0,6}(?:可能|或许|似乎|某种程度)",
        ),
        (
            "stacked_modal_en",
            r"\b(?:may|might|could|would)\s+(?:possibly|potentially|perhaps|somewhat|tentatively|preliminarily)\b",
        ),
        (
            "stacked_appear_en",
            r"\b(?:may|might|could)\s+(?:seem|appear)\s+to\b|\b(?:seem|appear)s?\s+to\s+(?:potentially|possibly|somewhat|tentatively)\b",
        ),
    ],
    "empty_metadiscourse": [
        (
            "must_point_out_zh",
            r"(?:需要|必须|应当|值得|有必要)(?:再次|进一步|特别|郑重|坦诚地?)?(?:指出|说明|强调|承认|提醒|注意)的是[，,]?",
        ),
        (
            "undeniable_zh",
            r"(?:不可否认|不容忽视|客观而言|平心而论|坦白地说)(?:的是)?[，,]?",
        ),
        (
            "in_a_sense_zh",
            r"(?:在某种意义上|从某种角度来看|严格意义上来说)(?:可以说)?[，,]?",
        ),
        (
            "worth_noting_en",
            r"\bit\s+(?:is\s+worth\s+noting|should\s+be\s+noted|must\s+be\s+acknowledged|is\s+important\s+to\s+point\s+out)\s+that\b",
        ),
        (
            "needless_to_say_en",
            r"\b(?:needless\s+to\s+say|in\s+a\s+sense|strictly\s+speaking)\b",
        ),
    ],
    "excessive_self_deprecation": [
        (
            "many_shortcomings_zh",
            r"(?:本研究|本工作|本文|该研究)(?:仍|依然|还)?(?:存在|具有)(?:诸多|许多|不少|明显|严重|较大)?(?:不足|缺陷|局限性|短板)",
        ),
        (
            "far_from_perfect_zh",
            r"(?:远非完美|尚不成熟|仅供参考|说服力有限|价值有限|仅代表(?:一次)?初步探索)",
        ),
        (
            "inevitable_bias_zh",
            r"难免(?:存在|有|出现|受到).{0,14}(?:偏差|偏倚|误差|不足|局限|干扰)",
        ),
        (
            "vague_unknown_confounders_zh",
            r"(?:可能|或许|也许)?受到(?:各种|多种|诸多|大量|其他)?(?:未知|未测量|潜在|外部|不可控)(?:因素|混杂|变量|干扰)(?:的)?(?:影响|干扰)",
        ),
        (
            "suffers_from_en",
            r"\b(?:this\s+study|our\s+work)\s+suffers?\s+from\s+(?:numerous|many|several|major|serious)\s+(?:limitations|flaws|shortcomings)\b",
        ),
        (
            "far_from_conclusive_en",
            r"\b(?:far\s+from\s+(?:perfect|conclusive|definitive)|for\s+reference\s+only|of\s+limited\s+value)\b",
        ),
        (
            "vague_unknown_confounders_en",
            r"\b(?:may|might|could)\s+be\s+(?:affected|confounded|influenced)\s+by\s+(?:various|numerous|many)\s+(?:unknown|unmeasured|potential)\s+(?:factors|confounders|variables)\b",
        ),
    ],
    "repeated_limitation": [],  # Detected dynamically via stem repetition below
}

REPEATED_LIMITATION_STEMS: list[tuple[str, str]] = [
    ("limitation_zh", r"局限性?"),
    ("cautious_interpret_zh", r"谨慎(?:解读|看待|解释|对待)"),
    ("further_validation_zh", r"(?:需要|有待|尚需)(?:进一步|未来|更多|后续).{0,10}(?:验证|研究|证实|探讨)"),
    ("small_sample_zh", r"样本量(?:较小|有限|偏小)"),
    ("limitation_en", r"\blimitations?\b"),
    ("cautious_interpret_en", r"\binterpret(?:ed)?\s+with\s+caution\b"),
    ("further_validation_en", r"\b(?:further|future)\s+(?:studies|research|validation)\s+(?:is|are)\s+(?:needed|required|warranted)\b"),
]

# ---------------------------------------------------------------------------
# 2. Scientific boundary anchor groups (semantic equivalence clusters)
# ---------------------------------------------------------------------------

BOUNDARY_GROUPS: dict[str, list[str]] = {
    "non_randomized": [
        r"非随机",
        r"未随机",
        r"non-?randomiz(?:ed|ation)",
        r"unrandomiz(?:ed|ation)",
    ],
    "observational_design": [
        r"观察性",
        r"observational",
    ],
    "retrospective_design": [
        r"回顾性",
        r"retrospective",
    ],
    "cross_sectional": [
        r"横断面",
        r"cross-?sectional",
    ],
    "single_center": [
        r"单中心",
        r"single-?cent(?:er|re)",
        r"\bat\s+(?:only\s+)?one\s+cent(?:er|re)\b",
    ],
    "small_sample": [
        r"样本量(?:较小|有限|偏小|不足)",
        r"小样本",
        r"small\s+sample",
        r"limited\s+sample\s+size",
    ],
    "short_followup": [
        r"随访(?:时间|周期)?(?:较短|有限|不足|尚短|偏短|仅为|只有)",
        r"short\s+follow-?up",
        r"limited\s+follow-?up",
    ],
    "negative_or_null_result": [
        r"无统计学(?:显著)?差异",
        r"未达到?统计学?显著",
        r"未见(?:明显|显著)差异",
        r"差异无统计学意义",
        r"无显著(?:差异|变化|改善|关联)",
        r"阴性结果",
        r"未观察到(?:显著|明显)",
        r"no\s+statistically\s+significant",
        r"not\s+statistically\s+significant",
        r"did\s+not\s+reach\s+(?:statistical\s+)?significance",
        r"\bneither\b[^.;]*\b(?:showed|had|reached)\s+(?:a\s+)?statistically\s+significant",
        r"null\s+result",
        r"negative\s+result",
    ],
    "in_vitro_or_animal": [
        r"体外(?:实验|模型|研究)?",
        r"动物(?:实验|模型|研究)?",
        r"in\s+vitro",
        r"animal\s+model",
    ],
    "scope_restriction": [
        r"仅适用于",
        r"限于",
        r"未纳入",
        r"未评估",
        r"excluded",
        r"restricted\s+to",
        r"did\s+not\s+(?:assess|evaluate|include)",
    ],
    "followup_recommendation": [
        r"后续研究",
        r"未来研究",
        r"多中心(?:前瞻性)?(?:随机)?(?:对照)?试验",
        r"前瞻性(?:随机)?(?:对照)?(?:队列|研究|试验)",
        r"prospective\s+(?:study|trial|cohort)",
        r"multi-?cent(?:er|re)\s+(?:randomized\s+)?trial",
        r"future\s+(?:studies|research)",
    ],
}

# ---------------------------------------------------------------------------
# 3. Utility functions
# ---------------------------------------------------------------------------

SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？!?;；\n])|(?<=\.)\s+(?=[A-Z0-9])")


def split_sentences(text: str) -> list[str]:
    parts = SENTENCE_SPLIT_RE.split(text)
    return [p.strip() for p in parts if p and p.strip()]


def normalize_num_token(raw: str) -> str:
    s = raw.strip()
    s = s.replace("％", "%").replace("－", "-").replace("–", "-").replace("—", "-")
    s = s.replace("＜", "<").replace("＞", ">").replace("＝", "=").replace("≤", "<=").replace("≥", ">=")
    s = re.sub(r"\s+", "", s)
    # Normalize leading dot decimals like .05 -> 0.05
    s = re.sub(r"(?<![0-9])\.(\d+)", r"0.\1", s)
    return s.lower()


def extract_numbers(text: str) -> list[str]:
    """Extract quantitative tokens (stats, percentages, ranges, sample sizes, numbers)."""
    # Remove citation brackets like [1], [1-3], [1, 2] before number extraction
    cleaned = re.sub(r"\[\s*\d+(?:\s*[-–—,，]\s*\d+)*\s*\]", " ", text)
    # Remove figure/table labels like Table 1, 图2
    cleaned = re.sub(r"(?:Table|Fig\.?|Figure|表|图)\s*\d+[A-Za-z]?", " ", cleaned, flags=re.IGNORECASE)

    tokens: list[str] = []
    # Match statistical / quantitative expressions first
    stat_re = re.compile(
        r"(?:[pPnNrR]\s*[<>=≤≥＜＞＝]\s*0?\.\d+|[nN]\s*[=＝]\s*\d+(?:,\d{3})*|"
        r"\d+(?:,\d{3})*(?:\.\d+)?\s*(?:%|％|mg/dL|mmol/L|mmHg|kg/m2|mL|L|mg|g|kg|μg|ug|ng|cm|mm|nm|ms|min|h|hr|hrs|days?|weeks?|months?|years?|年|月|周|天|小时|分钟|例|人|名|组|次|倍)?)"
    )
    for m in stat_re.finditer(cleaned):
        raw = m.group(0).strip()
        if not raw:
            continue
        # Skip pure standalone years only? No, years can be important (e.g., 2020-2023), keep them!
        norm = normalize_num_token(raw)
        if re.search(r"\d", norm):
            tokens.append(norm)
    return tokens


def extract_numeric_cores(text: str) -> Counter[str]:
    """Extract canonical numeric values (digits + optional decimal) for strict loss checks."""
    # Remove citation brackets and figure/table indices
    cleaned = re.sub(r"\[\s*\d+(?:\s*[-–—,，]\s*\d+)*\s*\]", " ", text)
    cleaned = re.sub(r"(?:Table|Fig\.?|Figure|表|图)\s*\d+[A-Za-z]?", " ", cleaned, flags=re.IGNORECASE)
    # Normalize thousand separators like 1,200 -> 1200
    cleaned = re.sub(r"(?<=\d),(?=\d{3}\b)", "", cleaned)
    # Normalize leading dot .05 -> 0.05
    cleaned = re.sub(r"(?<![0-9])\.(\d+)", r"0.\1", cleaned)
    nums = re.findall(r"\d+(?:\.\d+)?", cleaned)
    return Counter(nums)


def extract_citations(text: str) -> list[str]:
    """Extract bracket citations, author-year citations, and figure/table refs."""
    cites: list[str] = []
    # Bracket numeric citations [1], [1,2], [1-3]
    for m in re.finditer(r"\[\s*\d+(?:\s*[-–—,，]\s*\d+)*\s*\]", text):
        cites.append(re.sub(r"\s+", "", m.group(0)).replace("，", ",").replace("–", "-").replace("—", "-"))
    # Author-year citations (Smith et al., 2023) or （王等，2022）
    for m in re.finditer(r"[\(（][A-Za-z\u4e00-\u9fff][A-Za-z\u4e00-\u9fff\s\.\-&与和等,，;；]{1,40}(?:19|20)\d{2}[a-z]?[\)）]", text):
        cites.append(re.sub(r"\s+", " ", m.group(0).strip()))
    # Figure / Table refs
    for m in re.finditer(r"(?:Table|Fig\.?|Figure|表|图)\s*\d+[A-Za-z]?", text, flags=re.IGNORECASE):
        cites.append(re.sub(r"\s+", "", m.group(0)))
    return cites


def scan_defensive_expressions(text: str) -> dict[str, Any]:
    """Scan text for all 5 categories of redundant defensive expressions."""
    sentences = split_sentences(text)
    hits: list[dict[str, Any]] = []
    counts_by_category: dict[str, int] = {k: 0 for k in DEFENSIVE_PATTERNS}

    for idx, sent in enumerate(sentences):
        for category, patterns in DEFENSIVE_PATTERNS.items():
            if category == "repeated_limitation":
                continue
            for rule_name, pattern in patterns:
                for m in re.finditer(pattern, sent, flags=re.IGNORECASE):
                    hits.append(
                        {
                            "category": category,
                            "rule": rule_name,
                            "sentence_index": idx,
                            "match": m.group(0),
                            "sentence": sent,
                        }
                    )
                    counts_by_category[category] += 1

    # Category 5: repeated_limitation (2nd+ occurrence across distinct sentences)
    for stem_name, pattern in REPEATED_LIMITATION_STEMS:
        matched_sents: list[tuple[int, str, str]] = []
        for idx, sent in enumerate(sentences):
            m = re.search(pattern, sent, flags=re.IGNORECASE)
            if m:
                matched_sents.append((idx, m.group(0), sent))
        if len(matched_sents) >= 2:
            for idx, match_str, sent in matched_sents[1:]:
                hits.append(
                    {
                        "category": "repeated_limitation",
                        "rule": f"repeated_{stem_name}",
                        "sentence_index": idx,
                        "match": match_str,
                        "sentence": sent,
                    }
                )
                counts_by_category["repeated_limitation"] += 1

    return {
        "total_hits": len(hits),
        "counts_by_category": counts_by_category,
        "hits": hits,
    }


def extract_boundary_anchors(text: str) -> dict[str, list[str]]:
    """Find which semantic scientific boundary groups are present in text."""
    found: dict[str, list[str]] = {}
    for group, patterns in BOUNDARY_GROUPS.items():
        matches: list[str] = []
        for pat in patterns:
            for m in re.finditer(pat, text, flags=re.IGNORECASE):
                val = m.group(0).strip()
                if val and val not in matches:
                    matches.append(val)
        if matches:
            found[group] = matches
    return found


def extract_material_ids(evidence_text: str, material_paths: list[str]) -> list[str]:
    """Extract structured material/evidence IDs mentioned in evidence.md plus file paths."""
    ids: list[str] = list(material_paths)
    # Match patterns like [E1], E01:, M1:, EV-01, 材料1, 证据1
    for m in re.finditer(r"(?:^|\n)\s*(?:[-*#]+\s*)?(?:\[?([A-Za-z]{1,4}[-_]?\d{1,3}|材料\d+|证据\d+)\]?)\s*[:：]", evidence_text):
        mid = m.group(1).strip()
        if mid and mid not in ids:
            ids.append(mid)
    return ids


def inspect_case(
    input_dir: Path | None = None,
    case_json_path: Path | None = None,
    original_path: Path | None = None,
    evidence_path: Path | None = None,
) -> dict[str, Any]:
    """Inspect a full W06 case directory or explicit file paths."""
    base_dir = input_dir or (case_json_path.parent if case_json_path else Path("."))
    cpath = case_json_path or (base_dir / "case.json")

    material_gaps: list[str] = []
    case_meta: dict[str, Any] = {}

    if cpath.exists():
        try:
            case_meta = json.loads(cpath.read_text(encoding="utf-8"))
        except Exception as exc:
            material_gaps.append(f"case.json parse error: {exc}")
    else:
        material_gaps.append(f"Missing case.json at {cpath}")

    declared_materials: list[str] = case_meta.get("materials", []) if isinstance(case_meta, dict) else []
    if not declared_materials:
        declared_materials = ["materials/evidence.md", "materials/original.txt"]

    resolved_materials: dict[str, str] = {}
    for rel in declared_materials:
        p = base_dir / rel
        if p.exists() and p.is_file():
            content = p.read_text(encoding="utf-8").strip()
            if not content:
                material_gaps.append(f"Empty material file: {rel}")
            resolved_materials[rel] = content
        else:
            material_gaps.append(f"Missing declared material: {rel}")

    # Explicit overrides
    if original_path is not None:
        if original_path.exists():
            orig_text = original_path.read_text(encoding="utf-8").strip()
            if not orig_text:
                material_gaps.append(f"Empty original file: {original_path}")
        else:
            orig_text = ""
            material_gaps.append(f"Missing original file: {original_path}")
    else:
        orig_text = resolved_materials.get("materials/original.txt", "")
        if not orig_text:
            for k, v in resolved_materials.items():
                if "original" in k.lower() and v:
                    orig_text = v
                    break

    if evidence_path is not None:
        if evidence_path.exists():
            ev_text = evidence_path.read_text(encoding="utf-8").strip()
            if not ev_text:
                material_gaps.append(f"Empty evidence file: {evidence_path}")
        else:
            ev_text = ""
            material_gaps.append(f"Missing evidence file: {evidence_path}")
    else:
        ev_text = resolved_materials.get("materials/evidence.md", "")
        if not ev_text:
            for k, v in resolved_materials.items():
                if "evidence" in k.lower() and v:
                    ev_text = v
                    break

    defensive_scan = scan_defensive_expressions(orig_text)
    orig_boundaries = extract_boundary_anchors(orig_text)
    ev_boundaries = extract_boundary_anchors(ev_text)

    # Evidence-backed boundaries that MUST be preserved
    must_preserve_boundaries = {
        g: {
            "in_original": orig_boundaries.get(g, []),
            "in_evidence": ev_boundaries.get(g, []),
        }
        for g in sorted(set(orig_boundaries) & set(ev_boundaries))
    }
    # Boundaries in evidence.md that are missing from original.txt (informational)
    evidence_only_boundaries = {
        g: ev_boundaries[g] for g in sorted(set(ev_boundaries) - set(orig_boundaries))
    }
    # Boundaries in original.txt not explicitly matched in evidence.md (verify carefully before touching)
    original_only_boundaries = {
        g: orig_boundaries[g] for g in sorted(set(orig_boundaries) - set(ev_boundaries))
    }

    report: dict[str, Any] = {
        "case_id": case_meta.get("case_id", ""),
        "question_id": case_meta.get("question_id", ""),
        "task": case_meta.get("task", ""),
        "declared_materials": declared_materials,
        "available_materials": sorted(resolved_materials.keys()),
        "material_gaps": sorted(set(material_gaps)),
        "material_ids": extract_material_ids(ev_text, sorted(resolved_materials.keys())),
        "original_stats": {
            "char_count": len(orig_text),
            "sentence_count": len(split_sentences(orig_text)),
            "numbers": extract_numbers(orig_text),
            "numeric_cores": dict(extract_numeric_cores(orig_text)),
            "citations": extract_citations(orig_text),
        },
        "evidence_stats": {
            "char_count": len(ev_text),
            "numbers": extract_numbers(ev_text),
            "citations": extract_citations(ev_text),
        },
        "defensive_scan": defensive_scan,
        "boundary_analysis": {
            "must_preserve": must_preserve_boundaries,
            "evidence_only": evidence_only_boundaries,
            "original_only_verify": original_only_boundaries,
        },
        "appears_already_clean": (
            bool(orig_text)
            and not material_gaps
            and defensive_scan["total_hits"] == 0
        ),
    }
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inspect manuscript and evidence for W06 de-hedging.")
    parser.add_argument("--input-dir", type=Path, default=None, help="Case input directory (e.g. /input)")
    parser.add_argument("--case-json", type=Path, default=None, help="Path to case.json")
    parser.add_argument("--original", type=Path, default=None, help="Path to original.txt")
    parser.add_argument("--evidence", type=Path, default=None, help="Path to evidence.md")
    parser.add_argument("--out", type=Path, default=None, help="Write JSON report to this path")
    args = parser.parse_args(argv)

    if not any([args.input_dir, args.case_json, args.original, args.evidence]):
        args.input_dir = Path("/input")

    report = inspect_case(
        input_dir=args.input_dir,
        case_json_path=args.case_json,
        original_path=args.original,
        evidence_path=args.evidence,
    )

    payload = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload + "\n", encoding="utf-8")

    print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
