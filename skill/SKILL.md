---
name: remove-defensive-expressions
description: Polish scientific manuscript discussions by removing redundant defensive hedging while preserving all factual data, citations, negative results, and evidence-backed scientific boundaries, delivering a contract-compliant UTF-8 JSON result.
---

# 科研写作：去除稿件中的冗余防御性表达 (W06)

**核心原则**：删去多余退让，留下必要限定；去冗不夸大，事实与边界零丢失；原稿已准确时保持原样，不为了改动量而强行改写。

本 Skill 使用纯 Python 标准库，工作目录为 `/app/work`。DW02 写入 `/app/output/result.json`，最终回复给出该文件的唯一链接。若 `question_id` 为 DW01，最终回复直接给出完整讨论正文。

---

## Step 0：阅读材料

在修改之前读取原稿、证据及编辑要求：

1. 读取 `/input/case.json`（获取 `case_id`、`task` 及全部 `materials` 路径）。
2. 读取 `/input/materials/evidence.md`、`/input/materials/original.txt` 及 `case.json` 列出的其余材料文件。
3. 若环境存在 `output-contract.md`（如 `/input/output-contract.md` 或 `environment/output-contract.md`），先读取确认交付字段要求。
可运行诊断脚本定位候选表达和事实锚点，未命中也要审查原文：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 /skills/weekly-skill/scripts/inspect_manuscript.py \
  --input-dir /input \
  --out /app/work/inspect_report.json
```

> 若 Skill 安装在其他路径，请用当前 `SKILL.md` 所在目录替代 `/skills/weekly-skill`。

---

## Step 1：逐句判断可删内容

试删可疑分句，检查读者会不会因此误读发现力度、适用范围或阴性终点。若会，保留必要限定。若只去掉设疑、自贬、无据猜测或重复，可删去该分句。混在同一句时，把有据发现与真实边界保留在正文。研究记录没有写到某个发现时，核对原稿及其余材料，再判断它是否属于修辞。

1. **检查材料缺口与冲突**：
   - 若 `material_gaps` 非空（如 `evidence.md` 缺失/为空）或原稿与证据存在关键数据冲突，绝不编造缺失事实；记录至 `uncertainties`，并在 Step 4 将 `status.code` 设为 `partial` 或 `unable_to_determine` 并写明 `status.reason`。
2. **检查原稿是否已经准确简洁**：
   - 核对后若原稿已经准确清楚，可保持原样并用 `changes: []`。
3. **识别 5 类冗余防御性表达（待清理/收紧）**：
   - **重复免责套话 / 先立后破**：先将结论虚构扩大到“所有情况/普遍适用”再郑重否认，或反复劝导“读者应继续存疑”。
   - **叠床架屋情态弱化**：同句堆叠多层弱化词（如“可能在一定程度上或许初步提示”→ 收紧为与证据匹配的单层词“提示”）。
   - **空洞元话语**：删除“需要特别指出的是”“客观而言我们必须承认”“在某种意义上可以说”等冗长前缀。
   - **过度自贬与无据干扰因素**：删除“存在诸多严重不足”“远非完美”“仅供参考”，以及 `evidence.md` 未报告的泛化“各种未知外部因素干扰”。
   - **重复局限声明**：跨段落反复出现的同一局限声明，仅在局限性位置集中、准确保留一次。
4. **锁定必须 100% 保留的要素（严禁误删或反转）**：
   - 证据支持的设计边界、每项阴性或无显著差异的结果、实测局限与适用范围，以及作者提出的后续研究建议。
   - 关键数值及其终点、比较对象、方向、正负号、单位、不等号、区间与引用。
   - 编辑要求中明确锁定或超出授权范围的文本、忠实引文/译文。

---

## Step 2：最小必要改写（去冗不夸大）

按以下红线完成完整修订稿，并保存到 `/app/work/revised.txt`：

- **去冗不夸大**：绝不把“相关/提示/在特定条件下”拔高为“完全证明/直接导致/普遍适用/绝对有效/毫无疑问”。
- **连贯自然**：删去多余防御后顺滑衔接上下文，确保可直接用于期刊投稿，避免生硬拼贴或残留病句。
- **完整正文**：`/app/work/revised.txt` 必须是完整的修订讨论正文，严禁输出 diff、修改对照表或纯要点清单。
- **同步整理依据**：准备 `/app/work/evidence.json`（每项含 `material_id` 与 `supports`，只引用真实存在的材料编号/路径）与 `/app/work/changes.json`（简明列出主要改动及依据）。

---

## Step 3：对照材料核验改稿

逐句核对改过的发现和限定，确认每项结果仍对应原先的对象、方向及证据力度。可用脚本定位需复核的数字、引文、极性和边界：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 /skills/weekly-skill/scripts/audit_dehedge.py \
  --original /input/materials/original.txt \
  --evidence /input/materials/evidence.md \
  --revised /app/work/revised.txt \
  --out /app/work/audit_report.json
```

对照原文修复确认的事实错误。风格命中与重复数字频次用于定位复核，已核实的科学限定或锁定原文可保留。

---

## Step 4：按运行输出契约 v0.6 校验并交付

DW02 使用输出脚本校验并写入 `/app/output/result.json`：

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

确认写入成功后，回复 `[修订稿](/app/output/result.json)`。DW01 直接回复完整修订正文。
