---
name: remove-defensive-expressions
description: Polish scientific manuscript discussions by removing redundant defensive hedging while preserving all factual data, units, inequalities, citations, negative results, and evidence-backed scientific boundaries, delivering a contract-compliant UTF-8 JSON result.
---

# 科研写作：去除稿件中的冗余防御性表达 (W06)

**核心原则**：删去多余退让，留下必要限定；去冗不夸大，事实、单位、方向与边界零失真；原稿已准确时保持原样，不为了改动量而强行改写。

本 Skill 使用纯 Python 标准库脚本（位于本 Skill 目录 `scripts/` 下），无外部依赖、无网络需求。工作目录用 `/app/work`，最终产物写入 `/app/output/result.json` 并在最终回复中同步输出完全一致的已校验 UTF-8 JSON。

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

## Step 1：逐分句清理 6 类冗余防御 + 锁定必保边界

结合 `/app/work/inspect_report.json` 与 `references/DEHEDGE_PLAYBOOK.md`，逐分句审查原稿（**不可仅依赖关键词命中**）：

1. **检查材料缺口与干净原稿**：
   - 若 `material_gaps` 非空或原稿与证据存在核心数据冲突，绝不编造缺失事实，记录至 `uncertainties` 并在 Step 4 将 `status.code` 设为 `partial` / `unable_to_determine` 且写明非空 `status.reason`。
   - 若原稿经逐分句核对已准确简洁、无多余防御，则**保持原样**（`changes` 可为 `[]`），严禁强行改写。
2. **彻底清理以下 6 类冗余防御性表达**：
   1. **先立后破 / 稻草人强主张再否认**（如“当然，我们并不声称该结论在所有人群/所有条件/100%情况下都适用”）→ 整句或整个稻草人从句彻底删除；
   2. **材料未报告的臆测性干扰因素**（如 `evidence.md` 未记录的季节波动、仪器漂移、个体差异、未知环境因素）→ 全部删除，只保留 `evidence.md` 明确记录的真实混杂与设计边界；
   3. **面向读者的防御性劝疑与过度自贬**（如“读者在解读时应保持高度审慎/切勿过度外推”、“本研究存在诸多不足/远非完美/仅供参考”）→ 彻底删除，直接陈述事实与已知边界；
   4. **叠床架屋情态弱化与空洞元话语**（如“可能在一定程度上或许初步提示”→ 收紧为“提示”；删去“需要特别指出的是/客观而言我们必须承认/值得注意的是”等空泛前缀）；
   5. **跨段落反复重复同一局限** → 仅在局限性位置集中、准确表述一次，删除其余段落重复削弱发现的退让句；
   6. **让步句压制核心发现**（如“尽管存在X局限，结果仍显示……”反复打压已有结果）→ 改为主干直陈有据发现，再客观陈述真实边界，保持期刊级连贯行文。
3. **锁定必须保留的要素（严禁误删、反转或篡改）**：
   - `evidence.md` 支撑的全部研究设计边界（非随机/观察性/回顾性/单中心等）、每一项阴性或无统计学显著差异终点、实测局限、作者后续研究建议；
   - 全部有据数值、正负号、单位、不等号（`<`/`>`/`≤`/`≥`）、区间/CI、比较对象及文献/图表引用；
   - 锁定段落、原文直接引语与忠实译文。

---

## Step 2：最小必要改写（去冗不夸大）

按以下红线完成完整修订稿，保存到 `/app/work/revised.txt`：

- **去冗不夸大**：绝不把“相关/提示/特定条件下”拔高为“完全证明/直接导致/普遍适用/绝对有效”；绝不删去否定词（如把“并非普遍适用”改为“普遍适用”）制造夸大；绝不擅自添加原文未说明的方向（如把“相关”改成“正相关”）。
- **完整正文**：`/app/work/revised.txt` 必须是连贯可投稿的完整修订正文，严禁输出 diff、对照表或纯要点清单。
- **同步整理依据**：写入 `/app/work/evidence.json`（每项含 `material_id` 与 `supports`，优先引用真实材料路径如 `materials/evidence.md` 或证据编号）与 `/app/work/changes.json`（简明概括主要改动及依据）。

---

## Step 3：确定性审计与逐句源文核对

运行审计脚本检查硬性事实失真与提示性复核项：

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
   - 必须修复全部硬性 `errors`（证据支撑数值彻底丢失、单位变更/丢失、不等号反转、引文丢失或凭空编造、过夸/删否定词反转/阴性终点翻转为显著改善、证据支撑边界被删）。
   - 将提示性 `warnings`（如残余风格命中、合并重复时间点导致的频次下降、仅见于原稿稻草人套话中的修辞数字）作为定向复核提示，允许有据可查的忠实保留例外（如锁定引语、多条独立实测局限、合理删去稻草人修辞数字），避免死循环返工。

---

## Step 4：契约校验与双通道一致交付 (DW02)

运行输出脚本校验契约并写入 `/app/output/result.json`：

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

**双通道零分叉交付**：`write_w06_outputs.py` 成功写入 `/app/output/result.json` 后会在标准输出打印已校验的完整 UTF-8 JSON。请在最终回复中**原样输出该完整 JSON 对象**（与 `/app/output/result.json` 逐字一致，严禁手工改写或截断），确保同时满足基于文件与基于回复正文的 DW02 评测通道。
