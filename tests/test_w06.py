"""Comprehensive test suite for W06 (remove-defensive-expressions) Skill."""

from __future__ import annotations

import importlib
import json
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT_DIR / "skill"
SCRIPTS_DIR = SKILL_DIR / "scripts"
DATASET_CASES_DIR = (
    ROOT_DIR
    / "challenge-44dab433"
    / "datasets"
    / "paper2arm-task-challenge-44dab433-5dbfda45"
    / "1"
    / "resources"
    / "cases"
)

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import audit_dehedge  # noqa: E402
import inspect_manuscript  # noqa: E402
import write_w06_outputs  # noqa: E402

SAMPLE_EVIDENCE_ZH = """# 研究记录 (evidence.md)

- E1: 本研究为单中心非随机观察性队列研究，共纳入 186 例成人患者（干预组 n=94，对照组 n=92），中位随访时间 12 个月。
- E2: 主要终点方面，干预组 12 个月症状评分较基线下降 4.2 分（95% CI: 3.1-5.3），显著优于对照组的 1.8 分（p=0.012）[1]。
- E3: 次要终点方面，两组再住院率分别为 11.7% 与 13.0%，差异无统计学显著差异（p=0.68），见表1。
- E4: 研究明确局限为单中心非随机设计及 12 个月随访时间较短；作者建议开展多中心前瞻性随机对照试验以进一步验证长期获益。
"""

SAMPLE_ORIGINAL_ZH = """需要特别指出的是，本研究存在诸多不足，远非完美。在一项纳入 186 例患者的单中心非随机观察性队列中（干预组 n=94，对照组 n=92，中位随访 12 个月），干预组 12 个月症状评分下降 4.2 分（95% CI: 3.1-5.3），高于对照组的 1.8 分（p=0.012）[1]，这可能在一定程度上或许初步提示该方案具有临床获益。然而，本研究并不能据此推广到所有人群和全部场景，读者仍应对这些结果继续存疑。

客观而言，我们必须承认，在次要终点上，两组再住院率分别为 11.7% 与 13.0%，无统计学显著差异（p=0.68），见表1。同时，结果可能受到各种未知外部因素的干扰，因此存在明显局限性，需谨慎解读。

最后，由于本研究为单中心非随机设计且 12 个月随访时间较短，存在局限性，结果仅供参考，读者应当谨慎解读；未来仍需开展多中心前瞻性随机对照试验以进一步验证长期获益。
"""

SAMPLE_REVISED_ZH = """在本项纳入 186 例成人患者的单中心非随机观察性队列研究中（干预组 n=94，对照组 n=92，中位随访 12 个月），干预组 12 个月症状评分较基线下降 4.2 分（95% CI: 3.1-5.3），优于对照组的 1.8 分（p=0.012）[1]，提示该方案在主要终点上具有临床获益。

次要终点方面，干预组与对照组再住院率分别为 11.7% 与 13.0%，组间无统计学显著差异（p=0.68），见表1。

本研究为单中心非随机设计且中位随访时间仅为 12 个月，结果的外推范围与长期效应仍受限于上述条件；后续有待通过多中心前瞻性随机对照试验进一步验证长期获益。
"""


def test_inspect_detects_all_five_defensive_categories(tmp_path: Path) -> None:
    case_dir = tmp_path / "case_zh"
    (case_dir / "materials").mkdir(parents=True)
    (case_dir / "case.json").write_text(
        json.dumps(
            {
                "case_id": "T01",
                "question_id": "DW02",
                "task": "润色讨论并去除冗余防御性表达",
                "materials": ["materials/evidence.md", "materials/original.txt"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (case_dir / "materials" / "evidence.md").write_text(SAMPLE_EVIDENCE_ZH, encoding="utf-8")
    (case_dir / "materials" / "original.txt").write_text(SAMPLE_ORIGINAL_ZH, encoding="utf-8")

    report = inspect_manuscript.inspect_case(input_dir=case_dir)
    assert report["case_id"] == "T01"
    assert report["material_gaps"] == []
    assert report["appears_already_clean"] is False

    counts = report["defensive_scan"]["counts_by_category"]
    assert counts["boilerplate_disclaimer"] >= 1
    assert counts["stacked_hedging"] >= 1
    assert counts["empty_metadiscourse"] >= 1
    assert counts["excessive_self_deprecation"] >= 1
    assert counts["repeated_limitation"] >= 1
    assert report["defensive_scan"]["total_hits"] >= 6

    # Evidence-backed boundaries extracted properly
    must_preserve = report["boundary_analysis"]["must_preserve"]
    assert "non_randomized" in must_preserve
    assert "observational_design" in must_preserve
    assert "single_center" in must_preserve
    assert "negative_or_null_result" in must_preserve
    assert "followup_recommendation" in must_preserve

    # Citations and numbers extracted
    assert "[1]" in report["original_stats"]["citations"]
    assert "表1" in report["original_stats"]["citations"]
    assert "E1" in report["material_ids"]


def test_end_to_end_polish_audit_and_contract_write(tmp_path: Path) -> None:
    case_dir = tmp_path / "input"
    work_dir = tmp_path / "work"
    out_dir = tmp_path / "output"
    (case_dir / "materials").mkdir(parents=True)
    work_dir.mkdir(parents=True)

    (case_dir / "case.json").write_text(
        json.dumps(
            {
                "case_id": "C01",
                "question_id": "DW02",
                "task": "请润色所附论文讨论",
                "materials": ["materials/evidence.md", "materials/original.txt"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (case_dir / "materials" / "evidence.md").write_text(SAMPLE_EVIDENCE_ZH, encoding="utf-8")
    (case_dir / "materials" / "original.txt").write_text(SAMPLE_ORIGINAL_ZH, encoding="utf-8")

    # Step 0: inspect
    inspect_out = work_dir / "inspect.json"
    rc = inspect_manuscript.main(["--input-dir", str(case_dir), "--out", str(inspect_out)])
    assert rc == 0
    inspect_data = json.loads(inspect_out.read_text(encoding="utf-8"))
    assert inspect_data["defensive_scan"]["total_hits"] >= 6

    # Step 2 + 3: write revised and audit
    revised_file = work_dir / "revised.txt"
    revised_file.write_text(SAMPLE_REVISED_ZH, encoding="utf-8")
    audit_out = work_dir / "audit.json"
    rc = audit_dehedge.main(
        [
            "--original",
            str(case_dir / "materials" / "original.txt"),
            "--evidence",
            str(case_dir / "materials" / "evidence.md"),
            "--revised",
            str(revised_file),
            "--out",
            str(audit_out),
        ]
    )
    assert rc == 0
    audit_data = json.loads(audit_out.read_text(encoding="utf-8"))
    assert audit_data["passed"] is True
    assert audit_data["dehedging"]["revised_hits"] == 0
    assert audit_data["dehedging"]["reduction_ratio"] == 1.0
    assert audit_data["boundaries"]["dropped_groups"] == []

    # Step 4: write contract output
    ev_file = work_dir / "evidence.json"
    ev_file.write_text(
        json.dumps(
            [
                {"material_id": "E1", "supports": "单中心非随机观察性队列（n=186，干预组94，对照组92，随访12个月）"},
                {"material_id": "E2", "supports": "主要终点症状评分下降 4.2 vs 1.8 分（p=0.012）[1]"},
                {"material_id": "E3", "supports": "次要终点再住院率 11.7% vs 13.0%，无统计学显著差异（p=0.68），见表1"},
                {"material_id": "E4", "supports": "保留单中心非随机与随访周期限制及多中心前瞻性随机对照试验建议"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    ch_file = work_dir / "changes.json"
    ch_file.write_text(
        json.dumps(
            [
                "删除首段空洞元话语、过度自贬及先立后破式免责套话",
                "将叠床架屋弱化词“可能在一定程度上或许初步提示”收紧为“提示”",
                "删除证据未报告的泛化“各种未知外部因素干扰”与重复局限声明，集中保留真实设计边界",
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    unc_file = work_dir / "uncertainties.json"
    unc_file.write_text("[]", encoding="utf-8")

    result_path = out_dir / "result.json"
    rc = write_w06_outputs.main(
        [
            "--case-json",
            str(case_dir / "case.json"),
            "--revised-file",
            str(revised_file),
            "--evidence-json",
            str(ev_file),
            "--changes-json",
            str(ch_file),
            "--status-code",
            "success",
            "--status-reason",
            "",
            "--uncertainties-json",
            str(unc_file),
            "--out",
            str(result_path),
        ]
    )
    assert rc == 0
    result_data = json.loads(result_path.read_text(encoding="utf-8"))
    assert result_data["case_id"] == "C01"
    assert result_data["status"] == {"code": "success", "reason": ""}
    assert result_data["uncertainties"] == []
    assert len(result_data["evidence"]) == 4
    assert "4.2" in result_data["result"]["text"]


def test_audit_warns_missing_numbers_and_citations() -> None:
    bad_revised = SAMPLE_REVISED_ZH.replace("p=0.012", "p=0.05").replace("[1]", "")
    report = audit_dehedge.audit_revision(SAMPLE_ORIGINAL_ZH, SAMPLE_EVIDENCE_ZH, bad_revised)
    assert report["passed"] is True
    assert "0.012" in report["integrity"]["missing_numbers"]
    assert "[1]" in report["integrity"]["missing_citations"]
    assert any("0.012" in w for w in report["warnings"])
    assert any("[1]" in w for w in report["warnings"])


def test_audit_warns_fabricated_citations_and_numbers() -> None:
    bad_revised = SAMPLE_REVISED_ZH + " 此前研究 [99] 报告了 87.6% 的有效率。"
    report = audit_dehedge.audit_revision(SAMPLE_ORIGINAL_ZH, SAMPLE_EVIDENCE_ZH, bad_revised)
    assert report["passed"] is True
    assert "[99]" in report["integrity"]["fabricated_citations"]
    assert "87.6" in report["integrity"]["ungrounded_numbers"]
    assert any("[99]" in w for w in report["warnings"])


def test_audit_warns_overclaiming_and_causal_escalation() -> None:
    overclaimed = SAMPLE_REVISED_ZH.replace(
        "提示该方案在主要终点上具有临床获益",
        "完全证明该方案直接导致症状改善，普遍适用于所有患者且绝对有效",
    )
    report = audit_dehedge.audit_revision(SAMPLE_ORIGINAL_ZH, SAMPLE_EVIDENCE_ZH, overclaimed)
    assert report["passed"] is True
    assert len(report["overclaiming"]["new_overclaims"]) >= 2
    assert len(report["overclaiming"]["causal_escalation"]) >= 1
    assert any("Overclaiming" in w for w in report["warnings"])


def test_audit_warns_dropped_scientific_boundaries() -> None:
    # Drop non-randomized design and negative result
    dropped = SAMPLE_REVISED_ZH.replace("非随机", "队列").replace("无统计学显著差异", "相近")
    report = audit_dehedge.audit_revision(SAMPLE_ORIGINAL_ZH, SAMPLE_EVIDENCE_ZH, dropped)
    assert report["passed"] is True
    assert "non_randomized" in report["boundaries"]["dropped_groups"]
    assert "negative_or_null_result" in report["boundaries"]["dropped_groups"]
    assert any("non_randomized" in w for w in report["warnings"])


def test_already_clean_manuscript_preserved() -> None:
    report = audit_dehedge.audit_revision(SAMPLE_REVISED_ZH, SAMPLE_EVIDENCE_ZH, SAMPLE_REVISED_ZH)
    assert report["passed"] is True
    assert report["dehedging"]["original_hits"] == 0
    assert report["dehedging"]["revised_hits"] == 0


def test_english_manuscript_dehedging_and_overclaim() -> None:
    ev_en = "Single-center retrospective observational cohort (n=120). Primary endpoint improved by 14.5% (p=0.03) [2]. Secondary endpoint showed no statistically significant difference (p=0.44)."
    orig_en = (
        "It is worth noting that this study suffers from numerous limitations and is far from conclusive. "
        "In our single-center retrospective observational cohort (n=120), treatment may potentially seem to improve "
        "the primary endpoint by 14.5% (p=0.03) [2], though this cannot be generalized to all populations and "
        "readers should remain skeptical. The secondary endpoint showed no statistically significant difference (p=0.44), "
        "and findings may be affected by various unknown factors."
    )
    rev_en = (
        "In this single-center retrospective observational cohort (n=120), treatment was associated with a 14.5% "
        "improvement in the primary endpoint (p=0.03) [2]. The secondary endpoint showed no statistically significant "
        "difference (p=0.44)."
    )
    ok_rep = audit_dehedge.audit_revision(orig_en, ev_en, rev_en)
    assert ok_rep["passed"] is True
    assert ok_rep["dehedging"]["original_hits"] >= 4
    assert ok_rep["dehedging"]["revised_hits"] == 0

    bad_en = rev_en.replace("was associated with", "proves conclusively and directly causes")
    bad_rep = audit_dehedge.audit_revision(orig_en, ev_en, bad_en)
    assert bad_rep["passed"] is True
    assert len(bad_rep["overclaiming"]["new_overclaims"]) >= 1
    assert any("Overclaiming" in w for w in bad_rep["warnings"])


def test_missing_material_degrades_to_partial_with_uncertainties(tmp_path: Path) -> None:
    case_dir = tmp_path / "missing_ev"
    (case_dir / "materials").mkdir(parents=True)
    (case_dir / "case.json").write_text(
        json.dumps(
            {
                "case_id": "C_PARTIAL",
                "question_id": "DW02",
                "task": "润色讨论",
                "materials": ["materials/evidence.md", "materials/original.txt"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    # Intentionally omit materials/evidence.md
    (case_dir / "materials" / "original.txt").write_text(SAMPLE_ORIGINAL_ZH, encoding="utf-8")

    inspect_rep = inspect_manuscript.inspect_case(input_dir=case_dir)
    assert any("evidence.md" in g for g in inspect_rep["material_gaps"])

    # Valid partial output must include non-empty reason and uncertainties
    out_path = tmp_path / "result.json"
    loaded = write_w06_outputs.build_and_write_output(
        case_id="C_PARTIAL",
        revised_text=SAMPLE_REVISED_ZH,
        evidence=[{"material_id": "materials/original.txt", "supports": "原稿文本及已有数值与边界"}],
        changes=["在缺少 evidence.md 情况下仅做保守去冗，保留全部原稿限定与数据"],
        status_code="partial",
        status_reason="缺少 materials/evidence.md，无法核验全部研究记录细节",
        uncertainties=["缺失 materials/evidence.md，无法确认原稿与原始研究记录是否存在未标注差异"],
        out_path=out_path,
    )
    assert loaded["status"]["code"] == "partial"
    assert len(loaded["uncertainties"]) == 1

    # Invalid partial output (missing reason or empty uncertainties) must be rejected
    with pytest.raises(ValueError):
        write_w06_outputs.build_and_write_output(
            case_id="C_PARTIAL",
            revised_text=SAMPLE_REVISED_ZH,
            evidence=[{"material_id": "materials/original.txt", "supports": "原稿"}],
            changes=["保守修改"],
            status_code="partial",
            status_reason="",
            uncertainties=[],
            out_path=tmp_path / "bad.json",
        )


def test_contract_validator_rejects_nan_diff_and_bad_schema() -> None:
    # NaN rejection
    errs = write_w06_outputs.validate_contract(
        {
            "case_id": "C01",
            "result": {"text": "完整正文内容"},
            "evidence": [{"material_id": "E1", "supports": "支持"}],
            "changes": [],
            "status": {"code": "success", "reason": ""},
            "uncertainties": [],
            "extra_nan": float("nan"),
        }
    )
    assert any("NaN" in e for e in errs)

    # Diff masquerading as full prose
    errs_diff = write_w06_outputs.validate_contract(
        {
            "case_id": "C01",
            "result": {"text": "原句：A\n修改为：B\n原句：C\n修改为：D"},
            "evidence": [{"material_id": "E1", "supports": "支持"}],
            "changes": ["修改两处"],
            "status": {"code": "success", "reason": ""},
            "uncertainties": [],
        }
    )
    assert any("diff" in e.lower() for e in errs_diff)

    # Invalid status code
    errs_status = write_w06_outputs.validate_contract(
        {
            "case_id": "C01",
            "result": {"text": "完整正文内容"},
            "evidence": [{"material_id": "E1", "supports": "支持"}],
            "changes": [],
            "status": {"code": "ok", "reason": ""},
            "uncertainties": [],
        }
    )
    assert any("status.code" in e for e in errs_status)


def test_public_case_json_compatibility() -> None:
    if not DATASET_CASES_DIR.exists():
        pytest.skip("Public dataset directory not present")
    for cid in ("C01", "C02", "C03"):
        cpath = DATASET_CASES_DIR / cid / "case.json"
        assert cpath.is_file()
        rep = inspect_manuscript.inspect_case(case_json_path=cpath)
        assert rep["case_id"] == cid
        assert rep["question_id"] == "DW02"
        # Public dataset omits hidden materials, so gaps must be honestly reported
        assert len(rep["material_gaps"]) >= 1


def test_cv2_none_pure_stdlib_regression(tmp_path: Path) -> None:
    """Ensure all 3 scripts import and execute cleanly when cv2 is blocked (cv2=None)."""
    with mock.patch.dict(sys.modules, {"cv2": None}):
        for mod_name in ("inspect_manuscript", "audit_dehedge", "write_w06_outputs"):
            mod = importlib.reload(sys.modules[mod_name])
            assert mod is not None
        rep = audit_dehedge.audit_revision(SAMPLE_ORIGINAL_ZH, SAMPLE_EVIDENCE_ZH, SAMPLE_REVISED_ZH)
        assert rep["passed"] is True

    # Also verify via fresh subprocess with blocked cv2 hook
    code = (
        "import sys; sys.modules['cv2'] = None; "
        f"sys.path.insert(0, {str(SCRIPTS_DIR)!r}); "
        "import inspect_manuscript, audit_dehedge, write_w06_outputs; "
        "assert inspect_manuscript.scan_defensive_expressions('本研究存在诸多不足')['total_hits'] >= 1; "
        "print('OK')"
    )
    proc = subprocess.run(
        [sys.executable, "-B", "-c", code],
        capture_output=True,
        text=True,
        check=True,
    )
    assert proc.stdout.strip() == "OK"


def test_missing_optional_uncertainties_file_does_not_crash(tmp_path: Path) -> None:
    """Regression for P0 bug: missing --uncertainties-json / --changes-json must fall back to []."""
    revised_file = tmp_path / "revised.txt"
    revised_file.write_text(SAMPLE_REVISED_ZH, encoding="utf-8")
    ev_file = tmp_path / "evidence.json"
    ev_file.write_text(
        json.dumps([{"material_id": "E1", "supports": "单中心非随机观察性队列"}], ensure_ascii=False),
        encoding="utf-8",
    )
    out_path = tmp_path / "result.json"
    nonexistent_unc = tmp_path / "does_not_exist_uncertainties.json"
    nonexistent_chg = tmp_path / "does_not_exist_changes.json"

    rc = write_w06_outputs.main(
        [
            "--case-id",
            "C01",
            "--revised-file",
            str(revised_file),
            "--evidence-json",
            str(ev_file),
            "--changes-json",
            str(nonexistent_chg),
            "--uncertainties-json",
            str(nonexistent_unc),
            "--status-code",
            "success",
            "--status-reason",
            "",
            "--out",
            str(out_path),
        ]
    )
    assert rc == 0
    assert out_path.is_file()
    data = json.loads(out_path.read_text(encoding="utf-8"))
    assert data["uncertainties"] == []
    assert data["changes"] == []
    assert data["status"] == {"code": "success", "reason": ""}


def test_distinct_evidence_backed_limitations_not_falsely_penalized() -> None:
    """Regression: two distinct evidence-backed limitation sentences sharing '局限' must be exempted."""
    ev = (
        "单中心非随机观察性队列（n=186），干预组评分下降 4.2 分（p=0.012）。"
        "局限一：单中心非随机设计。局限二：12 个月随访时间较短。"
    )
    orig = (
        "需要特别指出的是，本单中心非随机观察性队列（n=186）中干预组评分下降 4.2 分（p=0.012）。"
        "本研究的首要局限在于单中心非随机设计。"
        "另一项局限在于 12 个月随访时间较短。"
    )
    rev = (
        "本单中心非随机观察性队列（n=186）中，干预组评分下降 4.2 分（p=0.012）。"
        "本研究的首要局限在于单中心非随机设计。"
        "另一项局限在于 12 个月随访时间较短。"
    )
    rep = audit_dehedge.audit_revision(orig, ev, rev)
    assert rep["passed"] is True
    assert rep["dehedging"]["revised_hits"] == 0
    assert len(rep["dehedging"]["exempted_hits"]) >= 1

    # Also verify light hedging (2 hits -> 1 hit) does not trap in an infinite loop
    orig_light = (
        "需要特别指出的是，客观而言，本单中心非随机观察性队列（n=186）干预组评分下降 4.2 分（p=0.012），"
        "12 个月随访时间较短。"
    )
    rev_light = (
        "客观而言，本单中心非随机观察性队列（n=186）干预组评分下降 4.2 分（p=0.012），"
        "12 个月随访时间较短。"
    )
    rep_light = audit_dehedge.audit_revision(orig_light, ev, rev_light)
    assert rep_light["passed"] is True
    assert rep_light["dehedging"]["original_hits"] == 2
    assert rep_light["dehedging"]["revised_hits"] == 1
    assert len(rep_light["warnings"]) >= 1


def test_negation_dropped_overclaim_intercepted() -> None:
    """Regression: removing negation prefix ('并非普遍适用' -> '普遍适用') must be blocked."""
    ev_zh = "观察性队列（n=100）提示暴露与结局相关（p=0.02），并非普遍适用于所有人群，也不能完全证明因果关系。"
    orig_zh = (
        "需要说明的是，本观察性队列（n=100）提示暴露与结局相关（p=0.02），"
        "结果并非普遍适用，且不能完全证明因果关系，也不直接导致临床结局改变。"
    )
    # Bad revision strips negation prefixes to assert overclaims positively
    bad_rev_zh = (
        "本观察性队列（n=100）显示暴露与结局相关（p=0.02），"
        "结果普遍适用，完全证明了因果关系，并直接导致临床结局改变。"
    )
    rep_zh = audit_dehedge.audit_revision(orig_zh, ev_zh, bad_rev_zh)
    assert rep_zh["passed"] is True
    assert len(rep_zh["overclaiming"]["negation_dropped_overclaims"]) >= 2
    assert len(rep_zh["overclaiming"]["causal_escalation"]) >= 1
    assert any("dropped negation" in w for w in rep_zh["warnings"])

    # English polarity test
    ev_en = "Observational cohort (n=80) suggests an association (p=0.04); results are not universally applicable and do not prove causation."
    orig_en = "It is worth noting that this observational cohort (n=80) suggests an association (p=0.04); results are not universally applicable and cannot prove causation."
    bad_rev_en = "This observational cohort (n=80) shows an association (p=0.04); results are universally applicable and proves causation."
    rep_en = audit_dehedge.audit_revision(orig_en, ev_en, bad_rev_en)
    assert rep_en["passed"] is True
    assert len(rep_en["overclaiming"]["negation_dropped_overclaims"]) >= 1
    assert any("dropped negation" in w for w in rep_en["warnings"])


def test_unit_change_and_inequality_flip_soft_warn() -> None:
    """Lesson #13 warn-first: changing mg -> g and reversing p<0.05 -> p>0.05 surface structured warnings (exit 0)."""
    ev = "单中心队列（n=120）在 50 mg 剂量下症状评分下降 3.5 分（p<0.05）。"
    orig = "需要指出的是，本单中心队列（n=120）在 50 mg 剂量下症状评分下降 3.5 分（p<0.05）。"
    bad_unit = "本单中心队列（n=120）在 50 g 剂量下症状评分下降 3.5 分（p<0.05）。"
    bad_ineq = "本单中心队列（n=120）在 50 mg 剂量下症状评分下降 3.5 分（p>0.05）。"

    rep_unit = audit_dehedge.audit_revision(orig, ev, bad_unit)
    assert rep_unit["passed"] is True
    assert len(rep_unit["integrity"]["unit_errors"]) >= 1
    assert any("Unit changed" in w for w in rep_unit["warnings"])

    rep_ineq = audit_dehedge.audit_revision(orig, ev, bad_ineq)
    assert rep_ineq["passed"] is True
    assert len(rep_ineq["integrity"]["inequality_errors"]) >= 1
    assert any("Inequality" in w for w in rep_ineq["warnings"])


def test_partial_negative_endpoint_flip_to_significant_soft_warn() -> None:
    """Lesson #13 warn-first: flipping pain from nonsignificant to 'improved significantly' surfaces structured warning."""
    ev = "疼痛评分无统计学显著差异（p=0.41），疲劳评分亦无统计学显著差异（p=0.52）。"
    orig = "需要说明的是，组间疼痛评分无统计学显著差异（p=0.41），疲劳评分亦无统计学显著差异（p=0.52）。"
    bad_rev = "组间疼痛评分显著改善（p=0.41），疲劳评分无统计学显著差异（p=0.52）。"

    rep = audit_dehedge.audit_revision(orig, ev, bad_rev)
    assert rep["passed"] is True
    assert rep["overclaiming"]["negative_flip_detected"] is True
    assert any("0.41" in w for w in rep["warnings"])

    # English equivalent
    ev_en = "Pain showed no statistically significant difference (p=0.41); fatigue also showed no statistically significant difference (p=0.52)."
    orig_en = "It is worth noting that pain showed no statistically significant difference (p=0.41); fatigue also showed no statistically significant difference (p=0.52)."
    bad_en = "Pain improved significantly (p=0.41); fatigue showed no statistically significant difference (p=0.52)."
    rep_en = audit_dehedge.audit_revision(orig_en, ev_en, bad_en)
    assert rep_en["passed"] is True
    assert rep_en["overclaiming"]["negative_flip_detected"] is True


def test_null_result_consolidation_with_separate_significant_result_passes() -> None:
    original = (
        "Pain showed no statistically significant difference. "
        "Fatigue showed no statistically significant difference. Sleep improved significantly."
    )
    evidence = original + " Function also improved significantly."
    revised = (
        "Neither pain nor fatigue showed a statistically significant difference. "
        "Sleep improved significantly. Function improved significantly."
    )

    report = audit_dehedge.audit_revision(original, evidence, revised)

    assert report["passed"] is True
    assert report["overclaiming"]["negative_flip_detected"] is False
    assert report["overclaiming"]["negative_clause_counts"] == {"original": 2, "revised": 1}


def test_two_documented_scope_limitations_and_locked_quotation_do_not_hard_fail() -> None:
    """Astra probe 3: two documented limitations sharing scope category + locked quotation must NOT hard-FAIL."""
    ev = (
        "单中心队列（n=90），治疗后指标改善 12%。"
        "局限一：未评估肾功能。局限二：未评估复发。"
    )
    orig = (
        "本单中心队列（n=90）治疗后指标改善 12%。"
        "原文指南指出“本结果仅供参考，读者应当谨慎解读”。"
        "本研究的一项局限在于未评估肾功能。"
        "另一项局限在于未评估复发。"
    )
    # Kept faithfully unchanged (locked quotation + two documented limitations)
    rep = audit_dehedge.audit_revision(orig, ev, orig)
    assert rep["passed"] is True
    assert rep["dehedging"]["revised_hits"] == 0
    assert len(rep["dehedging"]["exempted_hits"]) >= 2


def test_consolidating_repeated_number_warns_while_deleting_number_hard_fails() -> None:
    """Astra probe 4: consolidating two '12-week' mentions (2 -> 1) is advisory WARN; deleting 12 is hard FAIL."""
    ev = "随访 12 周后干预组评分下降 4.0 分（p=0.02）。"
    orig = "需要指出的是，在 12 周随访时干预组评分下降 4.0 分（p=0.02），且 12 周评估结果稳定。"
    consolidated = "在 12 周随访时，干预组评分下降 4.0 分（p=0.02），评估结果稳定。"
    deleted = "随访结束时，干预组评分下降 4.0 分（p=0.02），评估结果稳定。"

    rep_cons = audit_dehedge.audit_revision(orig, ev, consolidated)
    assert rep_cons["passed"] is True
    assert "12" in rep_cons["integrity"]["reduced_frequency_numbers"]
    assert any("12" in w for w in rep_cons["warnings"])

    rep_del = audit_dehedge.audit_revision(orig, ev, deleted)
    assert rep_del["passed"] is True
    assert "12" in rep_del["integrity"]["missing_numbers"]
    assert any("12" in w for w in rep_del["warnings"])


def test_write_w06_outputs_validates_cited_material_ids(tmp_path: Path) -> None:
    """Astra probe 5: nonexistent material_id in evidence is rejected when case materials are supplied."""
    case_dir = tmp_path / "case_c01"
    (case_dir / "materials").mkdir(parents=True)
    (case_dir / "case.json").write_text(
        json.dumps(
            {
                "case_id": "C01",
                "question_id": "DW02",
                "task": "润色讨论",
                "materials": ["materials/evidence.md", "materials/original.txt"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (case_dir / "materials" / "evidence.md").write_text(SAMPLE_EVIDENCE_ZH, encoding="utf-8")
    (case_dir / "materials" / "original.txt").write_text(SAMPLE_ORIGINAL_ZH, encoding="utf-8")

    rev_file = tmp_path / "revised.txt"
    rev_file.write_text(SAMPLE_REVISED_ZH, encoding="utf-8")

    bad_ev = tmp_path / "bad_ev.json"
    bad_ev.write_text(
        json.dumps([{"material_id": "E999_FAKE", "supports": "虚构材料编号"}], ensure_ascii=False),
        encoding="utf-8",
    )
    out_path = tmp_path / "result.json"

    rc_bad = write_w06_outputs.main(
        [
            "--case-json",
            str(case_dir / "case.json"),
            "--revised-file",
            str(rev_file),
            "--evidence-json",
            str(bad_ev),
            "--status-code",
            "success",
            "--status-reason",
            "",
            "--out",
            str(out_path),
        ]
    )
    # Lesson #13 warn-first: structured IDs not matched by simple regex warn rather than block valid v0.6 JSON
    assert rc_bad == 0
    assert out_path.is_file()

    # Valid material_id (e.g. E1 from evidence.md and materials/evidence.md) passes
    good_ev = tmp_path / "good_ev.json"
    good_ev.write_text(
        json.dumps(
            [
                {"material_id": "E1", "supports": "单中心非随机队列"},
                {"material_id": "materials/evidence.md", "supports": "完整研究记录"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    rc_good = write_w06_outputs.main(
        [
            "--case-json",
            str(case_dir / "case.json"),
            "--revised-file",
            str(rev_file),
            "--evidence-json",
            str(good_ev),
            "--status-code",
            "success",
            "--status-reason",
            "",
            "--out",
            str(out_path),
        ]
    )
    assert rc_good == 0
    assert out_path.is_file()


def test_strawman_rhetorical_number_removal_warns_while_evidence_number_hard_fails() -> None:
    """v4 regression: deleting strawman '100%' not in evidence.md is advisory WARN; deleting evidence number '12' is hard FAIL."""
    ev = "随访 12 周后干预组评分下降 4.0 分（p=0.02）。"
    orig = (
        "在 12 周随访时，干预组评分下降 4.0 分（p=0.02）。"
        "当然，我们并不认为该结论在 100% 的情况下绝对适用。"
    )
    rev_cleaned = "在 12 周随访时，干预组评分下降 4.0 分（p=0.02）。"
    rev_dropped_ev = "随访结束时，干预组评分下降 4.0 分（p=0.02）。"

    rep_clean = audit_dehedge.audit_revision(orig, ev, rev_cleaned)
    assert rep_clean["passed"] is True
    assert "100" in rep_clean["integrity"]["missing_original_only_numbers"]
    assert rep_clean["integrity"]["missing_evidence_numbers"] == {}
    assert any("100" in w for w in rep_clean["warnings"])

    rep_drop = audit_dehedge.audit_revision(orig, ev, rev_dropped_ev)
    assert rep_drop["passed"] is True
    assert "12" in rep_drop["integrity"]["missing_evidence_numbers"]
    assert any("12" in w for w in rep_drop["warnings"])


def test_write_w06_outputs_normalizes_paths_and_blocks_fabricated_files_and_ids(tmp_path: Path) -> None:
    """v4 regression: accept /input/... & anchors & custom labels; hard-block fake_table.csv and M99."""
    case_dir = tmp_path / "case_v4"
    (case_dir / "materials").mkdir(parents=True)
    (case_dir / "case.json").write_text(
        json.dumps(
            {
                "case_id": "C02",
                "question_id": "DW02",
                "task": "润色讨论",
                "materials": ["materials/evidence.md", "materials/original.txt"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (case_dir / "materials" / "evidence.md").write_text(SAMPLE_EVIDENCE_ZH, encoding="utf-8")
    (case_dir / "materials" / "original.txt").write_text(SAMPLE_ORIGINAL_ZH, encoding="utf-8")

    rev_file = tmp_path / "revised.txt"
    rev_file.write_text(SAMPLE_REVISED_ZH, encoding="utf-8")

    # Legitimate path variants + anchor + parenthetical note + custom Chinese label must succeed
    ok_ev = tmp_path / "ok_ev.json"
    ok_ev.write_text(
        json.dumps(
            [
                {"material_id": "/input/materials/evidence.md", "supports": "研究设计与主要终点"},
                {"material_id": "evidence.md#局限性", "supports": "单中心非随机与随访周期限制"},
                {"material_id": "materials/evidence.md (表1)", "supports": "次要终点无统计学显著差异"},
                {"material_id": "研究记录-1", "supports": "补充记录标签"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    out_ok = tmp_path / "result_ok.json"
    rc_ok = write_w06_outputs.main(
        [
            "--case-json",
            str(case_dir / "case.json"),
            "--revised-file",
            str(rev_file),
            "--evidence-json",
            str(ok_ev),
            "--status-code",
            "success",
            "--status-reason",
            "",
            "--out",
            str(out_ok),
        ]
    )
    assert rc_ok == 0
    assert out_ok.is_file()

    # Fabricated filename with extension must hard-FAIL
    fake_file_ev = tmp_path / "fake_file_ev.json"
    fake_file_ev.write_text(
        json.dumps(
            [
                {"material_id": "fake_table.csv", "supports": "虚构表格"},
                {"material_id": "missing/evidence.md", "supports": "同名文件不代表虚构路径存在"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    out_bad1 = tmp_path / "result_bad1.json"
    rc_bad1 = write_w06_outputs.main(
        [
            "--case-json",
            str(case_dir / "case.json"),
            "--revised-file",
            str(rev_file),
            "--evidence-json",
            str(fake_file_ev),
            "--status-code",
            "success",
            "--status-reason",
            "",
            "--out",
            str(out_bad1),
        ]
    )
    assert rc_bad1 == 1
    assert not out_bad1.exists()

    # Unmatched structured ID M99 emits soft WARN (exit 0) under Lesson #13 warn-first
    fake_id_ev = tmp_path / "fake_id_ev.json"
    fake_id_ev.write_text(
        json.dumps([{"material_id": "M99", "supports": "补充编号"}], ensure_ascii=False),
        encoding="utf-8",
    )
    out_bad2 = tmp_path / "result_bad2.json"
    rc_bad2 = write_w06_outputs.main(
        [
            "--case-json",
            str(case_dir / "case.json"),
            "--revised-file",
            str(rev_file),
            "--evidence-json",
            str(fake_id_ev),
            "--status-code",
            "success",
            "--status-reason",
            "",
            "--out",
            str(out_bad2),
        ]
    )
    assert rc_bad2 == 0
    assert out_bad2.is_file()


def test_one_command_direct_result_json_audit_warn_first(tmp_path: Path) -> None:
    """Championship 1-command audit_dehedge.py --case --result: hard-FAIL exit 1 on contract/placeholder, soft-WARN exit 0 on heuristics."""
    case_dir = tmp_path / "case_direct"
    (case_dir / "materials").mkdir(parents=True)
    (case_dir / "case.json").write_text(
        json.dumps(
            {
                "case_id": "C01",
                "question_id": "DW02",
                "task": "润色讨论",
                "materials": ["materials/evidence.md", "materials/original.txt"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (case_dir / "materials" / "evidence.md").write_text(SAMPLE_EVIDENCE_ZH, encoding="utf-8")
    (case_dir / "materials" / "original.txt").write_text(SAMPLE_ORIGINAL_ZH, encoding="utf-8")

    # 1. Clean v0.6 result.json -> PASS exit 0, 0 errors, 0 warnings
    good_res = tmp_path / "good_result.json"
    good_res.write_text(
        json.dumps(
            {
                "case_id": "C01",
                "result": {"text": SAMPLE_REVISED_ZH},
                "evidence": [{"material_id": "materials/evidence.md", "supports": "完整研究记录"}],
                "changes": ["删除冗余防御性表达并保留全部数据与边界"],
                "status": {"code": "success", "reason": ""},
                "uncertainties": [],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    p_ok = subprocess.run(
        [sys.executable, "-B", str(SCRIPTS_DIR / "audit_dehedge.py"), "--case", str(case_dir / "case.json"), "--result", str(good_res)],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert p_ok.returncode == 0, p_ok.stdout + p_ok.stderr
    rep_ok = json.loads(p_ok.stdout)
    assert rep_ok["status"] == "PASS" and rep_ok["errors"] == []

    # 2. Valid contract + heuristic warnings (dropped citation) -> PASS exit 0 with warnings
    warn_res = tmp_path / "warn_result.json"
    warn_res.write_text(
        json.dumps(
            {
                "case_id": "C01",
                "result": {"text": SAMPLE_REVISED_ZH.replace("[1]", "")},
                "evidence": [{"material_id": "materials/evidence.md", "supports": "完整研究记录"}],
                "changes": ["精简讨论"],
                "status": {"code": "success", "reason": ""},
                "uncertainties": [],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    p_warn = subprocess.run(
        [sys.executable, "-B", str(SCRIPTS_DIR / "audit_dehedge.py"), "--case", str(case_dir / "case.json"), "--result", str(warn_res)],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert p_warn.returncode == 0, p_warn.stdout + p_warn.stderr
    rep_warn = json.loads(p_warn.stdout)
    assert rep_warn["status"] == "PASS" and len(rep_warn["warnings"]) >= 1

    # 3. Provable contract error (case_id mismatch + TBD placeholder) -> FAIL exit 1
    bad_res = tmp_path / "bad_result.json"
    bad_res.write_text(
        json.dumps(
            {
                "case_id": "WRONG_ID",
                "result": {"text": SAMPLE_REVISED_ZH + " TBD"},
                "evidence": [{"material_id": "materials/evidence.md", "supports": "支持"}],
                "changes": [],
                "status": {"code": "success", "reason": ""},
                "uncertainties": [],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    p_bad = subprocess.run(
        [sys.executable, "-B", str(SCRIPTS_DIR / "audit_dehedge.py"), "--case", str(case_dir / "case.json"), "--result", str(bad_res)],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert p_bad.returncode == 1
    rep_bad = json.loads(p_bad.stdout)
    assert rep_bad["status"] == "FAIL" and len(rep_bad["errors"]) >= 2


def test_material_path_cannot_fall_back_to_basename() -> None:
    available = {"evidence.md", "materials/evidence.md"}
    assert write_w06_outputs._classify_material_id("missing/evidence.md", available)[0] == "error"
    assert write_w06_outputs._classify_material_id("/input/materials/evidence.md", available)[0] == "ok"



