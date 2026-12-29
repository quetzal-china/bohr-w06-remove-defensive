#!/usr/bin/env python3
"""Write and strictly validate W06 v0.6 JSON output contract (/app/output/result.json).

Pure Python standard library implementation.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

VALID_STATUS_CODES = {
    "success",
    "partial",
    "unable_to_determine",
    "refused",
    "failed",
}

DIFF_LINE_RE = re.compile(r"^(?:[+-]{1,3}\s|@@\s|原句[:：]|修改为[:：]|改为[:：]|删除[:：])")


def _check_no_nan_inf(obj: Any, path: str = "$") -> list[str]:
    errs: list[str] = []
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            errs.append(f"NaN/Inf float not allowed at {path}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            errs.extend(_check_no_nan_inf(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            errs.extend(_check_no_nan_inf(v, f"{path}[{i}]"))
    return errs


def collect_allowed_material_ids(
    *,
    case_dir: Path | None = None,
    case_json_path: Path | None = None,
    materials_json_path: Path | None = None,
) -> set[str]:
    """Collect valid material IDs/paths from case directory, evidence.md, and/or materials JSON."""
    allowed: set[str] = set()

    if materials_json_path is not None and materials_json_path.exists():
        raw = materials_json_path.read_text(encoding="utf-8").strip()
        if raw:
            data = json.loads(raw)
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, str) and item.strip():
                        allowed.add(item.strip())
                        allowed.add(Path(item.strip()).name)
            elif isinstance(data, dict):
                for key in ("material_ids", "available_materials", "declared_materials", "materials"):
                    vals = data.get(key)
                    if isinstance(vals, list):
                        for item in vals:
                            if isinstance(item, str) and item.strip():
                                allowed.add(item.strip())
                                allowed.add(Path(item.strip()).name)

    base_dir = case_dir or (case_json_path.parent if case_json_path is not None else None)
    cjson = case_json_path or (base_dir / "case.json" if base_dir is not None else None)
    if cjson is not None and cjson.exists():
        try:
            meta = json.loads(cjson.read_text(encoding="utf-8"))
            mats = meta.get("materials", []) if isinstance(meta, dict) else []
            for rel in mats:
                if isinstance(rel, str) and rel.strip():
                    rel_clean = rel.strip()
                    p = (base_dir / rel_clean) if base_dir is not None else Path(rel_clean)
                    if p.exists():
                        allowed.add(rel_clean)
                        allowed.add(p.name)
                        allowed.add(p.stem)
        except Exception:
            pass

    if base_dir is not None and base_dir.exists():
        mat_dir = base_dir / "materials"
        if mat_dir.is_dir():
            for fp in mat_dir.iterdir():
                if fp.is_file():
                    rel = f"materials/{fp.name}"
                    allowed.add(rel)
                    allowed.add(fp.name)
                    allowed.add(fp.stem)
                    if fp.suffix.lower() in {".md", ".txt"}:
                        try:
                            txt = fp.read_text(encoding="utf-8")
                            for m in re.finditer(
                                r"(?:^|\n)\s*(?:[-*#]+\s*)?(?:\[?([A-Za-z]{1,4}[-_]?\d{1,3}|材料\d+|证据\d+)\]?)\s*[:：]",
                                txt,
                            ):
                                allowed.add(m.group(1).strip())
                        except Exception:
                            pass

    return allowed


EXPLICIT_FILE_EXT_RE = re.compile(
    r"\.(?:md|txt|json|csv|tsv|pdf|docx?|xlsx?|pptx?|ya?ml|xml|html?)$",
    flags=re.IGNORECASE,
)

STRUCTURED_ID_RE = re.compile(
    r"^(?:[A-Za-z]{1,4}[-_]?\d{1,4}(?:[_-][A-Za-z0-9]+)?|(?:材料|证据)\d+)$"
)


def _normalize_material_id(mid: str) -> tuple[str, str]:
    """Return (base_without_anchor_or_note, relative_path_without_input_prefix)."""
    base = mid.strip()
    # Strip trailing parenthetical notes like " (表1)" or "（表1）"
    base = re.sub(r"\s*[\(（][^\)）]*[\)）]\s*$", "", base).strip()
    # Strip fragment anchor like "#局限性"
    base = base.split("#", 1)[0].strip()
    # Normalize slashes and strip leading /input/, input/, or ./
    base_slash = base.replace("\\", "/")
    base_rel = re.sub(r"^(?:/input/|\./|input/)", "", base_slash).strip()
    return base, base_rel


def _classify_material_id(
    mid: str,
    allowed_material_ids: set[str],
) -> tuple[str, str]:
    """Classify a cited material_id against allowed_material_ids (Lesson #13 warn-first).

    Returns (level, message) where level is 'ok', 'warn', or 'error'.
    Only explicitly nonexistent filenames with extensions hard-error; structured IDs
    and custom labels emit advisory warnings so valid contracts are never blocked.
    """
    raw = mid.strip()
    base, base_rel = _normalize_material_id(raw)
    candidates = {raw, base, base_rel}
    if any(c and c in allowed_material_ids for c in candidates):
        return "ok", ""

    # Explicit filename with extension not in available materials -> provable nonexistent file
    if EXPLICIT_FILE_EXT_RE.search(base_rel):
        return (
            "error",
            f"material_id '{raw}' references nonexistent file '{base_rel}' "
            f"(available: {sorted(allowed_material_ids)}).",
        )

    # Structured ID not matched by simple header regex -> soft WARN (avoid blocking custom section IDs)
    has_structured_in_allowed = any(STRUCTURED_ID_RE.match(a) for a in allowed_material_ids)
    if STRUCTURED_ID_RE.match(base) and has_structured_in_allowed:
        return (
            "warn",
            f"material_id '{raw}' not matched among extracted IDs in case materials "
            f"(available: {sorted(a for a in allowed_material_ids if STRUCTURED_ID_RE.match(a))}); verify against source.",
        )

    # Non-blocking warning for custom human-readable labels (e.g. "研究记录-1", "表1")
    return (
        "warn",
        f"material_id '{raw}' is a custom label not directly matching file paths; allowed with advisory warning.",
    )


def validate_contract(
    payload: dict[str, Any],
    allowed_material_ids: set[str] | None = None,
    warnings_out: list[str] | None = None,
) -> list[str]:
    """Validate payload against W06 Output Contract v0.6. Returns list of errors."""
    errors: list[str] = []
    if not isinstance(payload, dict):
        return ["Top-level payload must be a JSON object."]

    errors.extend(_check_no_nan_inf(payload))

    required_keys = {"case_id", "result", "evidence", "changes", "status", "uncertainties"}
    missing_keys = sorted(required_keys - set(payload.keys()))
    if missing_keys:
        errors.append(f"Missing required top-level keys: {missing_keys}")

    # case_id
    case_id = payload.get("case_id")
    if not isinstance(case_id, str) or not case_id.strip():
        errors.append("case_id must be a non-empty string.")

    # status
    status = payload.get("status")
    status_code = ""
    if not isinstance(status, dict):
        errors.append("status must be an object with 'code' and 'reason'.")
    else:
        status_code = status.get("code", "")
        reason = status.get("reason")
        if status_code not in VALID_STATUS_CODES:
            errors.append(
                f"status.code must be one of {sorted(VALID_STATUS_CODES)}, got {status_code!r}."
            )
        if not isinstance(reason, str):
            errors.append("status.reason must be a string.")
        elif status_code != "success" and not reason.strip():
            errors.append(f"status.reason must be non-empty when status.code is {status_code!r}.")

    # result
    result = payload.get("result")
    if not isinstance(result, dict) or "text" not in result or not isinstance(result["text"], str):
        errors.append("result must be an object containing string field 'text'.")
    else:
        text = result["text"].strip()
        if status_code in {"success", "partial"}:
            if not text:
                errors.append(f"result.text must be non-empty full prose when status.code is {status_code!r}.")
            else:
                lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
                diff_lines = [ln for ln in lines if DIFF_LINE_RE.match(ln)]
                if len(diff_lines) >= 2:
                    errors.append("result.text must be complete revised prose, not a diff or edit list.")
                bullet_lines = [ln for ln in lines if re.match(r"^[-*•]\s+", ln) or re.match(r"^\d+[.)、]\s+", ln)]
                if len(lines) >= 3 and len(bullet_lines) / len(lines) >= 0.7:
                    errors.append("result.text appears to be a bulleted change list rather than full prose.")

    # evidence
    evidence = payload.get("evidence")
    if not isinstance(evidence, list):
        errors.append("evidence must be a list of {'material_id', 'supports'} objects.")
    else:
        if status_code == "success" and len(evidence) == 0:
            errors.append("evidence must be non-empty when status.code is 'success'.")
        for idx, item in enumerate(evidence):
            if not isinstance(item, dict):
                errors.append(f"evidence[{idx}] must be an object.")
                continue
            mid = item.get("material_id")
            sup = item.get("supports")
            if not isinstance(mid, str) or not mid.strip():
                errors.append(f"evidence[{idx}].material_id must be a non-empty string.")
            elif allowed_material_ids:
                level, msg = _classify_material_id(mid, allowed_material_ids)
                if level == "error":
                    errors.append(f"evidence[{idx}].{msg}")
                elif level == "warn" and warnings_out is not None:
                    warnings_out.append(f"evidence[{idx}].{msg}")
            if not isinstance(sup, str) or not sup.strip():
                errors.append(f"evidence[{idx}].supports must be a non-empty string.")

    # changes
    changes = payload.get("changes")
    if not isinstance(changes, list):
        errors.append("changes must be a list of strings.")
    else:
        for idx, item in enumerate(changes):
            if not isinstance(item, str) or not item.strip():
                errors.append(f"changes[{idx}] must be a non-empty string.")

    # uncertainties
    uncertainties = payload.get("uncertainties")
    if not isinstance(uncertainties, list):
        errors.append("uncertainties must be a list of strings.")
    else:
        for idx, item in enumerate(uncertainties):
            if not isinstance(item, str) or not item.strip():
                errors.append(f"uncertainties[{idx}] must be a non-empty string.")
        if status_code == "partial" and len(uncertainties) == 0:
            errors.append("uncertainties should record material gaps when status.code is 'partial'.")

    return errors


def build_and_write_output(
    *,
    case_id: str,
    revised_text: str,
    evidence: list[dict[str, str]],
    changes: list[str],
    status_code: str,
    status_reason: str,
    uncertainties: list[str],
    out_path: Path,
    allowed_material_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Validate and write the v0.6 JSON deliverable."""
    payload: dict[str, Any] = {
        "case_id": case_id.strip(),
        "result": {"text": revised_text.strip()},
        "evidence": evidence,
        "changes": changes,
        "status": {
            "code": status_code.strip(),
            "reason": status_reason.strip(),
        },
        "uncertainties": uncertainties,
    }

    advisory_warnings: list[str] = []
    errors = validate_contract(
        payload,
        allowed_material_ids=allowed_material_ids,
        warnings_out=advisory_warnings,
    )
    if errors:
        raise ValueError("Output contract validation failed:\n- " + "\n- ".join(errors))
    for w in advisory_warnings:
        print(f"WARNING: {w}", file=sys.stderr)

    serialized = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(serialized + "\n", encoding="utf-8")

    # Round-trip verification
    loaded = json.loads(out_path.read_text(encoding="utf-8"))
    rt_errors = validate_contract(loaded, allowed_material_ids=allowed_material_ids)
    if rt_errors:
        raise ValueError("Round-trip validation failed:\n- " + "\n- ".join(rt_errors))

    return loaded


def _load_json_arg(json_str: str | None, json_path: Path | None, default: Any) -> Any:
    if json_path is not None:
        if not json_path.exists():
            return default
        raw = json_path.read_text(encoding="utf-8").strip()
        if not raw:
            return default
        return json.loads(raw)
    if json_str is not None and json_str.strip():
        return json.loads(json_str)
    return default


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write and validate W06 v0.6 JSON output.")
    parser.add_argument("--case-id", type=str, default=None, help="Case ID (e.g., C01)")
    parser.add_argument("--case-json", type=Path, default=None, help="Optional case.json to auto-read case_id and materials")
    parser.add_argument("--case-dir", type=Path, default=None, help="Optional case input directory to validate cited material_ids")
    parser.add_argument("--materials-json", type=Path, default=None, help="Optional JSON file (e.g. inspect_report.json or list) of valid material_ids")
    parser.add_argument("--revised-file", type=Path, default=None, help="Path to full revised manuscript text")
    parser.add_argument("--revised-text", type=str, default=None, help="Inline revised manuscript text")
    parser.add_argument("--evidence-json", type=Path, default=None, help="Path to evidence list JSON")
    parser.add_argument("--evidence", type=str, default=None, help="Inline evidence list JSON")
    parser.add_argument("--changes-json", type=Path, default=None, help="Path to changes list JSON")
    parser.add_argument("--changes", type=str, default=None, help="Inline changes list JSON")
    parser.add_argument("--status-code", type=str, default="success", help="Status code")
    parser.add_argument("--status-reason", type=str, default="", help="Status reason (required if non-success)")
    parser.add_argument("--uncertainties-json", type=Path, default=None, help="Path to uncertainties list JSON")
    parser.add_argument("--uncertainties", type=str, default=None, help="Inline uncertainties list JSON")
    parser.add_argument("--out", type=Path, default=Path("/app/output/result.json"), help="Output JSON path")
    args = parser.parse_args(argv)

    case_id = args.case_id or ""
    if not case_id and args.case_json is not None and args.case_json.exists():
        meta = json.loads(args.case_json.read_text(encoding="utf-8"))
        case_id = str(meta.get("case_id", ""))

    if args.revised_file is not None:
        revised_text = args.revised_file.read_text(encoding="utf-8")
    elif args.revised_text is not None:
        revised_text = args.revised_text
    else:
        revised_text = ""

    evidence = _load_json_arg(args.evidence, args.evidence_json, [])
    changes = _load_json_arg(args.changes, args.changes_json, [])
    uncertainties = _load_json_arg(args.uncertainties, args.uncertainties_json, [])

    allowed_ids = collect_allowed_material_ids(
        case_dir=args.case_dir,
        case_json_path=args.case_json,
        materials_json_path=args.materials_json,
    )

    try:
        loaded = build_and_write_output(
            case_id=case_id,
            revised_text=revised_text,
            evidence=evidence,
            changes=changes,
            status_code=args.status_code,
            status_reason=args.status_reason,
            uncertainties=uncertainties,
            out_path=args.out,
            allowed_material_ids=allowed_ids or None,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(loaded, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
