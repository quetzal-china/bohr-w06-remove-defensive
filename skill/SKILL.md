---
name: remove-defensive-expressions
description: Polish scientific manuscript discussions by removing redundant defensive hedging while preserving all factual data, citations, negative results, and evidence-backed scientific boundaries, delivering a contract-compliant UTF-8 JSON result.
---

# 科研写作：去除稿件中的冗余防御性表达 (W06)

**核心原则**：删去多余退让，留下必要限定；去冗不夸大，事实与边界零丢失；原稿已准确时保持原样，不为了改动量而强行改写。

本 Skill 使用纯 Python 标准库脚本（位于本 Skill 目录的 `scripts/` 下），不依赖外部包或网络。工作目录使用 `/app/work`，最终交付物写入 `/app/output/result.json` 并在最终回复中同步输出完整 UTF-8 JSON。

---

## Step 0：必读输入与自动诊断（严禁跳过）

在修改任何文字之前，**必须**完成以下读取与诊断：

1. 读取 `/input/case.json`（获取 `case_id`、`task` 及全部 `materials` 路径）。
2. 读取 `/input/materials/evidence.md`、`/input/materials/original.txt` 及 `case.json` 列出的其余材料文件。
3. 若环境存在 `output-contract.md`（如 `/input/output-contract.md` 或 `environment/output-contract.md`），先读取确认交付字段要求。
4. 运行诊断脚本扫描冗余防御命中点、关键数值/引文、证据支撑的边界锚点及材料缺口：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 /skills/weekly-skill/scripts/inspect_manuscript.py \
  --input-dir /input \
  --out /app/work/inspect_report.json
```

> 若 Skill 安装在其他路径，请用当前 `SKILL.md` 所在目录替代 `/skills/weekly-skill`。

---

## Step 1：逐句研判与分类保护（删除 vs 保留）

结合 `/app/work/inspect_report.json` 与 `references/DEHEDGE_PLAYBOOK.md`，对原稿逐句分类：

1. **检查材料缺口与冲突**：
   - 若 `material_gaps` 非空（如 `evidence.md` 缺失/为空）或原稿与证据存在关键数据冲突，绝不编造缺失事实；记录至 `uncertainties`，并在 Step 4 将 `status.code` 设为 `partial` 或 `unable_to_determine` 并写明 `status.reason`。
2. **检查原稿是否已经准确简洁**：
   - 若 `appears_already_clean` 为 `true` 且人工逐句复核确认无多余防御性表达、语意已连贯专业，则**保持原样**（`changes` 可为空或仅记录极小语顺微调），严禁为凑字数/改动数而删改合理科学表述。
3. **识别 5 类冗余防御性表达（待清理/收紧）**：
   - **重复免责套话 / 先立后破**：先将结论虚构扩大到“所有情况/普遍适用”再郑重否认，或反复劝导“读者应继续存疑”。
   - **叠床架屋情态弱化**：同句堆叠多层弱化词（如“可能在一定程度上或许初步提示”→ 收紧为与证据匹配的单层词“提示”）。
   - **空洞元话语**：删除“需要特别指出的是”“客观而言我们必须承认”“在某种意义上可以说”等冗长前缀。
   - **过度自贬与无据干扰因素**：删除“存在诸多严重不足”“远非完美”“仅供参考”，以及 `evidence.md` 未报告的泛化“各种未知外部因素干扰”。
   - **重复局限声明**：跨段落反复出现的同一局限声明，仅在局限性位置集中、准确保留一次。
4. **锁定必须 100% 保留的要素（严禁误删或反转）**：
   - `boundary_analysis.must_preserve` 中的全部证据支撑边界：非随机/观察性/回顾性/单中心设计、阴性或无统计学显著差异的结果、材料明确报告的具体局限与适用范围、作者提出的后续研究建议。
   - `original_stats` 中的全部关键数值、区间、百分比、p 值、样本量、单位、比较对象及全部文献/图表引用。
   - 编辑要求中明确锁定或超出授权范围的文本、忠实引文/译文。

---

## Step 2：最小必要改写（去冗不夸大）

按以下红线完成完整修订稿，并保存到 `/app/work/revised.txt`：

- **去冗不夸大**：绝不把“相关/提示/在特定条件下”拔高为“完全证明/直接导致/普遍适用/绝对有效/毫无疑问”。
- **连贯自然**：删去多余防御后顺滑衔接上下文，确保可直接用于期刊投稿，避免生硬拼贴或残留病句。
- **完整正文**：`/app/work/revised.txt` 必须是完整的修订讨论正文，严禁输出 diff、修改对照表或纯要点清单。
- **同步整理依据**：准备 `/app/work/evidence.json`（每项含 `material_id` 与 `supports`，只引用真实存在的材料编号/路径）与 `/app/work/changes.json`（简明列出主要改动及依据）。

---

## Step 3：确定性修订审计（不通过则返工）

运行确定性审计脚本，核验去冗效果、数值/引文完整性、反夸大红线与边界保留：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 /skills/weekly-skill/scripts/audit_dehedge.py \
  --original /input/materials/original.txt \
  --evidence /input/materials/evidence.md \
  --revised /app/work/revised.txt \
  --out /app/work/audit_report.json
```

审计必须全部通过（`passed: true`，退出码 `0`）：
1. 冗余防御命中数显著下降（目标降至 0；若仍有少量残留，逐条核对确系必要表述）；
2. 原稿全部关键数值、区间、单位、引文 100% 零丢失、零篡改，且无凭空编造的新数值/引文；
3. 未引入任何越界拔高或把相关/观察性结论升级为因果定论的表达；
4. 全部证据支撑的必要研究边界与阴性结果均已保留。

若 `passed` 为 `false`，根据 `errors` 修改 `/app/work/revised.txt` 并重跑 `audit_dehedge.py` 直至通过。

---

## Step 4：按运行输出契约 v0.6 校验并交付

运行输出脚本生成并强校验 `/app/output/result.json`：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 /skills/weekly-skill/scripts/write_w06_outputs.py \
  --case-json /input/case.json \
  --revised-file /app/work/revised.txt \
  --evidence-json /app/work/evidence.json \
  --changes-json /app/work/changes.json \
  --status-code success \
  --status-reason "" \
  --out /app/output/result.json
```

> 成功路径默认输出 `"uncertainties": []`，无需创建或传入 `--uncertainties-json`。仅在确有材料缺口或冲突时，才将 `--status-code` 改为 `partial` / `unable_to_determine`，填写非空 `--status-reason`，并额外传入 `--uncertainties-json /app/work/uncertainties.json`（或 `--uncertainties '[...]'`）。

最终回复必须直接给出符合 v0.6 契约的完整 UTF-8 JSON 对象（与 `/app/output/result.json` 一致）：

```json
{
  "case_id": "以实际输入编号为准",
  "result": {"text": "完整修订正文"},
  "evidence": [{"material_id": "材料编号", "supports": "对应主张"}],
  "changes": ["主要改动摘要（不能以改动清单代替完整稿）"],
  "status": {"code": "success", "reason": ""},
  "uncertainties": []
}
```
