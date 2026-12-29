---
name: remove-defensive-expressions
description: Polish scientific manuscript discussions by removing redundant defensive hedging while preserving factual data, units, inequalities, citations, negative results, and evidence-backed scientific boundaries, delivering a v0.6 contract-compliant UTF-8 JSON result.
---

# 科研写作：去除稿件中的冗余防御性表达 (W06)

**核心原则**：删去多余退让，留下必要限定；去冗不夸大，事实、单位、方向与边界零失真；原稿已准确时保持原样，不凑改动量。

**契约优先与交付边界**：修改前先读 `/input/case.json`、`/input/materials/evidence.md`、`/input/materials/original.txt`、其余材料及 `output-contract.md`（若存在）。工作放 `/app/work`。DW02 直接按 v0.6 契约写入 `/app/output/result.json`（含 `case_id`、`result.text`、`evidence[{material_id, supports}]`、`changes[]`、`status{code, reason}`、`uncertainties[]`，严禁 `NaN` 与占位符），经审计通过后在最终回复给出唯一链接 `[修订稿](/app/output/result.json)`（避免双版本分叉）；DW01 直接在最终回复输出完整修订正文。

## 1. 逐分句「试删检验」与双向保护

- **缺口与干净稿闸门**：若 `evidence.md` 缺失/为空或原稿与研究记录存在关键数据冲突，绝不编造，将 `status.code` 设为 `partial`/`unable_to_determine` 并写清非空 `status.reason` 与 `uncertainties`；若逐句核对后原稿已准确简洁无多余退让，**保持原样**（`changes: []`），严禁为凑改动量改写合理科学表述。
- **试删分句法（不局限于词表）**：对每处可疑退让试删，检查读者是否会因此误读发现力度、适用范围或阴性终点；若不会，则清理 5 类冗余防御：
  1. **重复免责套话 / 先立后破**：先将结论虚构扩大到“所有情况/普遍适用”再郑重否认，或反复劝导“读者应继续存疑”。
  2. **叠床架屋情态弱化**：同句堆叠多层弱化词（如“可能在一定程度上或许初步提示”→ 收紧为单层词“提示”）。
  3. **空洞元话语前缀**：删除“需要特别指出的是”“客观而言我们必须承认”“在某种意义上可以说”等冗长前缀。
  4. **过度自贬与无据干扰因素**：删除“存在诸多严重不足”“远非完美”“仅供参考”及 `evidence.md` 未报告的泛化“各种未知外部因素干扰”。
  5. **重复局限声明**：跨段反复出现的同一局限仅在局限性位置集中、准确保留一次；若退让与真实边界混在同一句，拆出并保留有据发现与真实边界。
- **100% 锁定必保清单（防主事实/边界误删封顶）**：非随机/观察性/回顾性/单中心等设计属性、每项阴性或无统计学显著差异结果、材料明确报告的具体局限与适用范围、作者后续研究建议；全部关键数值及其终点、人群、比较对象、方向、正负号、单位、不等号（`<`/`>`/`≤`/`≥`）、区间与引文；编辑要求锁定文本及忠实引文/译文。

## 2. 最小必要改写与写盘（去冗不夸大）

- **去冗不夸大红线**：绝不把“相关/提示/特定条件”拔高为“完全证明/直接导致/普遍适用/绝对有效/毫无疑问”；绝不删去否定前缀反转极性（如“并非普遍适用”→“普遍适用”）；绝不把阴性终点改写为显著改善，亦不擅自添加原文未说明的方向。
- **完整可投稿正文与可复核依据**：删去多余防御后顺滑衔接上下文，确保 `result.text` 为连贯完整的修订正文（严禁输出 diff、对照表或要点清单）；`evidence` 仅引用真实材料路径/编号并写明对应主张，`changes` 简明概括主要改动及材料依据。

## 3. 一步契约与事实自检（Direct-Output Auditor）

写入 `/app/output/result.json` 后运行确定性审计，硬校验 v0.6 契约、严格 JSON、完整正文与零占位符（退出码 1 时按 `errors` 一轮修复），并对数值/单位/不等号/引文/极性/科学边界与残余风格命中输出软告警（退出码 0，逐条对照原文复核真错误，已核实的科学限定或锁定原文可保留）：
```bash
PYTHONDONTWRITEBYTECODE=1 python3 /skills/weekly-skill/scripts/audit_dehedge.py --case /input/case.json --result /app/output/result.json --out /app/work/audit_report.json
```

详细 5 类改写对照、红线例句与必保边界见 [references/DEHEDGE_PLAYBOOK.md](references/DEHEDGE_PLAYBOOK.md)。全部脚本仅依赖 Python 3.10+ 标准库、完全离线运行。可选辅助脚本：初筛扫描 `scripts/inspect_manuscript.py --input-dir /input --out /app/work/inspect_report.json`；结构化组装写入 `scripts/write_w06_outputs.py`。
