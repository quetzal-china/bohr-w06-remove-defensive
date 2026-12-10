---
name: remove-defensive-expressions
description: Polish scientific manuscript discussions by removing redundant defensive hedging while preserving all factual data, units, inequalities, citations, negative results, and evidence-backed scientific boundaries, delivering a contract-compliant UTF-8 JSON result.
---

# 科研写作：去除稿件中的冗余防御性表达 (W06)

**核心原则**：删去多余退让，留下必要限定；去冗不夸大，事实、单位、方向与边界零失真；原稿已准确时保持原样，不为了改动量而强行改写。

本 Skill 使用纯 Python 标准库脚本（位于本 Skill 目录 `scripts/` 下），无外部依赖、无网络需求。工作目录用 `/app/work`，最终权威产物写入 `/app/output/result.json`。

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

## Step 1：逐分句研判与分类保护（删除 vs 保留）

结合 `/app/work/inspect_report.json` 与 `references/DEHEDGE_PLAYBOOK.md`，逐分句审查原稿（**不可仅依赖关键词命中**）：

1. **检查材料缺口与冲突**：
   - 若 `material_gaps` 非空（如 `evidence.md` 缺失/为空）或原稿与证据存在关键数据冲突，绝不编造缺失事实；记录至 `uncertainties`，并在 Step 4 将 `status.code` 设为 `partial` 或 `unable_to_determine` 并写明非空 `status.reason`。
2. **检查原稿是否已经准确简洁**：
   - 若 `appears_already_clean` 为 `true` 且逐分句语义复核确认无多余防御性表达，则**保持原样**（`changes` 可为空数组 `[]`），严禁为凑改动量强行改写。
3. **清理两层冗余防御性表达**：
   - **5 类显性冗余模式**：重复免责套话/先立后破、叠床架屋情态弱化、空洞元话语、过度自贬与泛化未知混杂、跨段重复局限声明。
   - **零关键词命中的隐蔽防御（逐分句必查）**：扫描讨论与局限段落中的每一分句，识别并清理：(a) 作者道歉式自贬；(b) 面向读者的防御性设疑（如“读者可能会质疑……”）；(c) 虚构极端反例再否认的稻草人免责；(d) `evidence.md` 未支撑的具名猜测性混杂借口（如未测量的季节性波动、仪器漂移、批次差异等）。**仅删除无据防御/猜测分句，保留紧邻的真实实测局限与作者有据建议。**
4. **锁定必须保留的要素（严禁误删、反转或篡改）**：
   - `evidence.md` 支撑的全部研究设计边界（非随机/观察性/回顾性/单中心等）、每一项阴性或无统计学显著差异的终点、具体局限与适用范围、作者后续研究建议；
   - 全部关键数值、正负号、单位、不等号（`<`/`>`/`≤`/`≥`）、区间/CI、比较对象及文献/图表引用；
   - 锁定段落、原文直接引语与忠实译文。

---

## Step 2：最小必要改写（去冗不夸大）

按以下红线完成完整修订稿，保存到 `/app/work/revised.txt`：

- **去冗不夸大**：绝不把“相关/提示/特定条件下”拔高为“完全证明/直接导致/普遍适用/绝对有效”；绝不通过删除否定词（如把“并非普遍适用”改为“普遍适用”）制造夸大；绝不擅自添加原文未说明的方向（如把“相关”改成“正相关”）。
- **完整正文**：`/app/work/revised.txt` 必须是连贯可投稿的完整修订正文，严禁输出 diff、对照表或纯要点清单。
- **同步整理依据**：写入 `/app/work/evidence.json`（每项含 `material_id` 与 `supports`，只引用真实存在的材料编号/路径）与 `/app/work/changes.json`（简明概括主要改动及依据）。

---

## Step 3：确定性审计与逐句核对

运行审计脚本检查硬性事实失真与提示性风格项：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 /skills/weekly-skill/scripts/audit_dehedge.py \
  --original /input/materials/original.txt \
  --evidence /input/materials/evidence.md \
  --revised /app/work/revised.txt \
  --out /app/work/audit_report.json
```

定稿前完成一轮清晰的证据复核：
1. **逐句对照核验**：将每一句修改过的发现句与原稿源句逐项比对——**终点（endpoint）、人群（population）、比较对象（comparator）、方向（direction）、带符号数值、单位、不等号（`<`/`>`/`≤`/`≥`）、不确定度/CI 及引用**——确保零失真。
2. **区分硬性错误与提示性告警**：
   - 必须修复全部硬性 `errors`（原稿数值彻底丢失、单位变更/丢失、不等号反转、引文丢失或凭空编造、过夸/删否定词反转/阴性终点翻转为显著改善、证据支撑边界被删）。
   - 将提示性 `warnings`（如残余风格命中、合并重复时间点导致的数字出现次数减少）作为定向复核提示：核对原稿与 `evidence.md`，允许有据可查的忠实保留例外（如锁定引语、多条独立实测局限、合理合并重复表述），避免无意义死循环返工。

---

## Step 4：校验并交付唯一权威 DW02 结果

运行输出脚本校验契约及 `evidence` 中引用的 `material_id`（自动对照 `/input/case.json` 与 `/input/materials/`），写入 `/app/output/result.json`：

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

**唯一权威交付规则**：DW02 契约接受已校验的 `/app/output/result.json` 文件并给出唯一链接。`/app/output/result.json` 写入并校验通过后，在最终回复中直接给出该文件的唯一链接与简短状态说明即可，**不要在回复正文重复粘贴一整份 JSON 副本**（防止双份拷贝截断或内容分叉）。确保 `result.text` 为完整修订正文、`changes` 概括主要改动、`evidence` 仅引用已验证的真实材料编号。
