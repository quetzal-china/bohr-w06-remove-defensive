<p align="center">
  <img src="assets/hero-banner.svg" alt="Bohr W06 Redundant Defensive Expression Removal Hero Banner" width="100%" />
</p>

<h1 align="center">Bohr W06 · Redundant Defensive Expression Removal</h1>

<p align="center">
  <strong>科研写作冗余防御性表达清理 Skill —— 纯 Python 标准库（Zero <code>cv2</code> / Zero External Deps）· 基于证据的最小改写 · 去冗不夸大（单位/不等号/阴性终点/极性硬门控）· DW02 v0.6 单一 JSON 文件交付</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Bohrium_Best-75.05%20pts%20%C2%B7%205%2F5%20submitted-16a34a?style=flat-square&logo=github" alt="Bohrium historical best 75.05 pts · 5/5 submissions used" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/Dependencies-Pure%20Stdlib%20(Zero%20cv2)-0ea5e9?style=flat-square" alt="Pure Python Stdlib" />
  <img src="https://img.shields.io/badge/Pytest-24%2F24%20Passed-22c55e?style=flat-square&logo=pytest&logoColor=white" alt="Pytest 24/24 Passed" />
  <img src="https://img.shields.io/badge/Harbor_Pack-PASS%20(7%20files%20%C2%B7%2084.9%20KB)-6366f1?style=flat-square" alt="Harbor Pack Checked" />
  <img src="https://img.shields.io/badge/Challenge-Bohrium%20Dec%202026%20Open%20Submission-f59e0b?style=flat-square" alt="Bohrium Challenge Submission" />
</p>

<p align="center">
  <a href="#highlights">✨ 核心亮点</a> ·
  <a href="#before-after">🔍 效果对比</a> ·
  <a href="#architecture">🏗️ 系统架构</a> ·
  <a href="#quickstart">⚡ 快速演示</a> ·
  <a href="#benchmarks">📊 真实评测与验证</a> ·
  <a href="#structure">📁 仓库结构</a>
</p>

---

> **Bohrium AI Product Challenge (Dec 2026) — W06 赛道实测战绩**
> 历史最高 **75.05 分**（v2，`75b4a22`）。2026-12-10 17:39:13（UTC+8）的榜单排名为 **第 12 / 22**。提交额度已用 **5 / 5**，第五次提交 `#153792` 待复核，暂无终分。全套 `skill/` 包含 **7 个纯 UTF-8 文本文件（84.9 KB）**，只使用 Python 标准库，本地 **24 / 24** 项 pytest 通过。

<a id="highlights"></a>
## ✨ 核心亮点：删去多余退让，留下必要限定，零失真去冗不夸大

润色科研论文讨论段时，通用大模型极易走向两个极端：要么只做表层替换，仍残留大量“先立后破/稻草人普遍适用否认”“未报告的季节性/仪器漂移臆测借口”“读者应继续存疑”等防御套话；要么一刀切砍过头，**误删非随机设计与阴性终点、篡改单位与不等号（`50 mg → 50 g`、`p<0.05 → p>0.05`）、甚至通过删去否定前缀把观察性相关拔高成因果断言**。**Bohr W06** 通过“自动诊断 → 逐分句外科清理 → 确定性多维审计 → v0.6 契约强校验落盘”五步闭环，精确平衡科研写作的克制与清晰。

| 科研稿件去冗痛点（通用 LLM / 粗放润色） | Bohr W06 确定性闭环方案（Pure Stdlib） |
| :--- | :--- |
| **漏清隐蔽防御与跨段重复局限**：表面删掉“可能”，却残留“并非 100% 适用”“各种未知外部因素”“读者应继续存疑”及三段重复道歉 | **5 大类自动扫描与逐分句核对（`inspect_manuscript.py` + `DEHEDGE_PLAYBOOK.md`）**：精准定位先立后破、叠床情态、空洞元话语、过度自贬与跨段重复局限，同步覆盖零关键词作者道歉与未报告具名臆测借口 |
| **去冗变夸大 / 删否定词翻转极性**：将“并非普遍适用”误删否定变成“普遍适用”，把“相关/提示”拔高为“完全证明/直接导致” | **极性感知反夸大硬门控（`audit_dehedge.py`）**：检测新增绝对化断言、否定前缀脱落反转（`negation_dropped_overclaims`）、观察性证据上的因果升级（`causal_escalation`），一律硬拦截 |
| **多终点静默翻转与单位/不等号篡改**：保留疲劳无差异却将疼痛翻转为“显著改善”，或误改 `50 mg → 50 g`、`p<0.05 → p>0.05` | **数值、单位、不等号与分句阴性终点守恒**：硬拦截证据数值丢失、物理/临床单位变更或缺失、不等号方向反转、引文丢失/编造以及阴性终点翻转为肯定显著（`negative_flip_detected`） |
| **机械规则误杀合理保留与稻草人修辞数字**：删去“并不在 100% 情况下适用”中的 `100` 触发丢数字误报，或误伤锁定引语与两条独立局限 | **硬错误与提示性告警精准分离**：自动豁免原文直接引语（`“...”`/`"..."`/`「...」`）及每条在 `evidence.md` 有据可查的独立局限；仅见于原稿稻草人套话的修辞数字（如 `100`）与重复数字合并（`2→1`）降级为非阻断 `WARN` |
| **已干净原稿强行改写 / 缺失材料编造证据**：为了“显示有改动”硬改准确原稿，或缺失 `evidence.md` 仍硬填 `success` | **零强改 + 诚实降级契约**：`appears_already_clean` 识别干净原稿支持 `changes=[]` 原样保留；遇 `material_gaps` 严格降级为 `partial`/`unable_to_determine` 并校验非空 `status.reason` 与 `uncertainties` |
| **交付路径/编号脆弱或文件与回复分叉**：`material_id` 拒收 `/input/materials/evidence.md` 或放过虚构 `fake_table.csv` / `M99` | **v0.6 契约强校验与单一文件交付（`write_w06_outputs.py`）**：归一化 `/input/`、锚点 `#局限性` 与括号注记 `(表1)`，硬拦截虚构文件名与不存在编号，强制 `allow_nan=False` 往返校验，DW02 最终回复给出唯一文件链接 |

---

<a id="before-after"></a>
## 🔍 效果对比（Before vs. After）

<p align="center">
  <img src="assets/before-after.svg" alt="Bohr W06 Before and After Redundant Defensive Expression Removal Comparison" width="100%" />
</p>

---

<a id="architecture"></a>
## 🏗️ 系统架构（5 步确定性闭环）

<p align="center">
  <img src="assets/architecture.svg" alt="Bohr W06 5-Step De-Hedging & Contract Validation Architecture" width="100%" />
</p>

1. **Step 0 · `skill/scripts/inspect_manuscript.py`**：读取 `case.json`、`materials/evidence.md`、`materials/original.txt` 及全部声明材料，扫描 5 大类冗余防御命中点、抽取数值/引文锚点，交叉比对 `evidence.md` 锁定必须保留的科学边界（`must_preserve`），并如实报告 `material_gaps` 与 `appears_already_clean`。
2. **Step 1 & Step 2 · 逐分句外科清理与最小必要改写（参考 `skill/references/DEHEDGE_PLAYBOOK.md`）**：试删可疑分句，核对是否改变发现力度、适用范围或阴性终点，严守“去冗不夸大”红线，写出连贯可投稿的完整修订正文 `/app/work/revised.txt`（拒绝 diff 或列表）及依据文件 `evidence.json`、`changes.json`。
3. **Step 3 · `skill/scripts/audit_dehedge.py`**：执行确定性硬审计与提示性复核分离——硬拦截空文/diff、证据数值缺失、单位变更/丢失、不等号反转、引文丢失/编造、否定词脱落夸大、因果升级、阴性终点翻转及证据边界删除；对残余风格、重复数字合并及原稿稻草人修辞数字仅报非阻断 `WARN`，豁免直接引语与有据独立局限。
4. **Step 4 · `skill/scripts/write_w06_outputs.py`**：校验 v0.6 输出契约（必填键、状态码与非空降级理由、归一化 `material_id` 并拦截虚构文件/编号、缺失可选 JSON 优雅回退 `[]`、`allow_nan=False` 往返核验），写入 `/app/output/result.json` ，DW02 最终回复给出该文件的唯一链接。DW01 直接回复完整正文。

---

<a id="quickstart"></a>
## ⚡ 30 秒快速演示（One-Command Quickstart）

无需安装任何第三方依赖，一条命令即可在临时目录中合成含全部 5 大类冗余防御、稻草人 `100%` 免责句、`50 mg` / `p<0.05` / `[1]` / `表1` 及两项阴性终点的单中心非随机队列稿件，完整演练 **“5 类扫描 → 9 项硬错误拦截 → 外科去冗 100% 清理 + 稻草人数字 `WARN` 分级 → 虚构编号拦截 + v0.6 契约落盘”** 全闭环（如需持久化产物，可加 `--out-dir ./tmp_w06_demo`）：

```bash
PYTHONDONTWRITEBYTECODE=1 python examples/demo.py
```

### 真实运行输出（实测耗时 `111.7 ms`，Exit `0`）

```text
================================================================================================
BOHR W06 | REDUNDANT DEFENSIVE EXPRESSION REMOVAL - END-TO-END CLI DEMO
================================================================================================
Runtime Engine : Python 3.13.17 pure stdlib | cv2=NONE | Output Contract=v0.6 (DW02)
Manuscript Scan: raw_hits=11 across 5/5 categories | anchors=['[1]', '表1'] | material_gaps=0
Locked Bounds  : followup_recommendation, negative_or_null_result, non_randomized, observational_design, short_followup, single_center

[STAGE 1] Sloppy / Overclaiming Revision -> audit_dehedge.py
  Gate Verdict : FAIL (BLOCKED) | Hard Errors=9
  +-------------------+---------+-------------------------------------------------------------+
  | Hard Audit Gate   | Status  | Deterministic Violation Caught                              |
  +-------------------+---------+-------------------------------------------------------------+
  | Unit Fidelity     | BLOCKED | Unit changed for value 50: original ['mg'] -> revised ['g'] |
  | Inequality Gate   | BLOCKED | Inequality/comparator flipped: p<0.05 -> p>0.05             |
  | Citation & Num    | BLOCKED | missing=['[1]'], fabricated=['[99]'], ungrounded=['87.6']   |
  | Anti-Overclaim    | BLOCKED | negation_dropped=2, causal_escalation=['直接导致']          |
  | Endpoint Polarity | BLOCKED | negative_flip=True (null clauses 2 -> 1)                    |
  | Boundary Lock     | BLOCKED | dropped=['non_randomized', 'short_followup']                |
  +-------------------+---------+-------------------------------------------------------------+

[STAGE 2] Surgical De-Hedged Revision -> audit_dehedge.py
  Gate Verdict : PASS (APPROVED) | Hard Errors=0 | Advisory Warnings=1 | Ungrounded Hits: 9 -> 0 (100% removed)
  +------------------+------+----------------------------------------------------------------+
  | Audit Dimension  | Gate | Verified Result                                                |
  +------------------+------+----------------------------------------------------------------+
  | De-Hedging Sweep | PASS | Raw 11 -> 0 (exempted=2, ungrounded 9 -> 0)                    |
  | Strawman Number  | WARN | Original-only strawman ['100'] -> advisory WARN (non-blocking) |
  | Units & Ineq     | PASS | 50 mg, p<0.05, p=0.68, p=0.41, 4.2/1.8, 11.7%/13.0% intact     |
  | Citations & Null | PASS | [1], 表1 & both null endpoints (readmission + pain) preserved  |
  | Boundaries       | PASS | 6/6 evidence-backed groups preserved                           |
  +------------------+------+----------------------------------------------------------------+

[STAGE 3] Contract Validation & DW02 JSON Delivery -> write_w06_outputs.py
  Fake ID Gate : BLOCKED fake_table.csv & M99 (2 contract errors caught)
  Valid Output : keys=['case_id', 'result', 'evidence', 'changes', 'status', 'uncertainties'] | status=success | evidence=4 (paths/anchors normalized) | changes=3
  Artifact     : result.json (1912 B, UTF-8, allow_nan=False, round-trip verified)
  Cleanup      : Ephemeral temp dir auto-cleaned (pass --out-dir to persist)
  Total Elapsed: 111.7 ms
================================================================================================
```

### 在 Agent Harness 中运行完整 CLI 流水线

```bash
# Step 0: 自动诊断 5 大类冗余防御、数值/引文锚点、证据边界与材料缺口
PYTHONDONTWRITEBYTECODE=1 python3 skill/scripts/inspect_manuscript.py \
  --input-dir /input \
  --out /app/work/inspect_report.json

# Step 1–2: 依据 skill/SKILL.md 与 skill/references/DEHEDGE_PLAYBOOK.md 完成最小必要改写
#           写入 /app/work/revised.txt、/app/work/evidence.json、/app/work/changes.json

# Step 3: 确定性审计（硬事实/极性错误返回退出码 2；通过返回 0 并附提示性 WARN）
PYTHONDONTWRITEBYTECODE=1 python3 skill/scripts/audit_dehedge.py \
  --original /input/materials/original.txt \
  --evidence /input/materials/evidence.md \
  --revised /app/work/revised.txt \
  --out /app/work/audit_report.json

# Step 4: v0.6 契约强校验写入 /app/output/result.json ，最终回复给出文件链接
PYTHONDONTWRITEBYTECODE=1 python3 skill/scripts/write_w06_outputs.py \
  --case-json /input/case.json \
  --revised-file /app/work/revised.txt \
  --evidence-json /app/work/evidence.json \
  --changes-json /app/work/changes.json \
  --status-code success \
  --status-reason "" \
  --out /app/output/result.json
```

---

<a id="benchmarks"></a>
## 📊 真实评测、演进轨迹与本地验证

### 1. Bohrium 榜单与评测记录（2026 年 12 月）

| 指标 | 实测结果 | 说明 |
| :--- | :--- | :--- |
| **第五次评测 `#153792`** | **待复核，暂无终分** | 2026-12-10 17:38:53（UTC+8）状态为 `pending_review` / `evaluation_error`。执行日志为 `Harbor Verifier Failure`（`return_code=1`，`timed_out=False`）。 |
| **历史最高** | **75.05 分** | v2，提交 `75b4a22` |
| **榜单排名** | **第 12 / 22** | 2026-12-10 17:39:13（UTC+8）官方榜单快照 |
| **已用提交额度** | **5 / 5** | 第五次提交已取得回执 |

### 2. 版本演进轨迹（对应真实 Git 提交）

| 版本 | Commit | 核心升级 |
| :--- | :--- | :--- |
| **`v1`** | `f4c72b5` | 纯 Python stdlib 5 类防御扫描、基础去冗审计与 v0.6 JSON 契约门控 |
| **`v2`** | `75b4a22` | 修复缺失可选 `uncertainties.json` 崩溃（优雅回退 `[]`）；新增有据独立局限豁免与否定词脱落极性检查 |
| **`v3`** | `41d6695` | 上线 **单位变更/不等号反转/阴性终点翻转硬拦截**、引语豁免与重复数字频次 `WARN` 分级、零关键词隐蔽设疑规范及 DW02 单一权威输出 |
| **`v4`** | `abafe52` | 完善 6 类冗余防御清理变换、DW02 文件+回复双通道零分叉交付、`material_id` 路径/锚点归一化（同时硬拦截 `fake_table.csv`/`M99`）与稻草人修辞数字非阻断 `WARN` 分流 |
| **`v5`** | `af66082` | 用试删分句判断必要限定，DW02 交付单一 JSON 文件，收窄阴性结果误报并校验引用路径 |

### 3. 本地自动化验证命令与实测结果

| 验证项 | 命令 | 实测结果 |
| :--- | :--- | :--- |
| **全量端到端与对抗探针单测** | `PYTHONDONTWRITEBYTECODE=1 pytest -v tests/test_w06.py` | **`24 / 24 PASSED`**，覆盖中英文端到端、单位/不等号/阴性终点翻转、引语豁免、稻草人数字 `WARN`、路径归一化、`partial` 降级与 `cv2=None` 回归 |
| **Harbor 打包与 AST 检查** | `PYTHONDONTWRITEBYTECODE=1 python tools/pack_check.py` | **`PASS`**（`7 UTF-8 text files`, `84.9 KB` / `84,943 bytes`, `SKILL.md` 98 lines, pure stdlib AST verified, zero `__pycache__`） |
| **端到端命令行演示** | `PYTHONDONTWRITEBYTECODE=1 python examples/demo.py` | **Exit `0`**（Stage 1 拦截 9 项硬错误，Stage 2 去冗 `9 → 0` + 6/6 边界保留，Stage 3 拦截虚构 ID 并落盘 `1912 B` 契约 JSON，耗时 `111.7 ms`） |

### 4. 诚实的已知限制（Known Limitations）
- `inspect_manuscript.py` 与 `audit_dehedge.py` 的正则与启发式规则无法替代语义理解——对于隐晦的跨句语用反讽、未触发固定关键词的具名猜测性混杂或复杂统计表述改写，仍依赖调用模型严格执行 `SKILL.md` 中的逐分句审查与逐句源文核对。
- 上述 24 项 pytest 与 CLI 演示结果均为本地合成样例对确定性脚本与契约逻辑的验证，不等同于官方隐藏评测集上的模型语言生成质量。

---

<a id="structure"></a>
## 📁 仓库结构（Harbor `skill/` 严格隔离）

为保证已提交的 Harbor 评测包字节级不变，所有视觉资产、演示脚本、测试与打包检查均严格存放在 `skill/` 目录之外：

```text
bohr-w06-remove-defensive/
├── skill/                                  # [Harbor 锁定提交包 — 7 个纯 UTF-8 文本文件，84.9 KB]
│   ├── SKILL.md                            # 5 步闭环主入口（98 行，含试删判断与 DW02 单文件交付）
│   ├── SUBMISSION.md                       # 官方提交说明（好任务 / 好作品 / 好效果）
│   ├── GITHUB_URL.txt                      # 仓库规范链接
│   ├── references/
│   │   └── DEHEDGE_PLAYBOOK.md             # 5+2 类冗余防御对照、去冗不夸大红线与必保科学边界手册
│   └── scripts/
│       ├── inspect_manuscript.py           # Step 0: 5 类冗余防御扫描、锚点抽取与证据边界锁定
│       ├── audit_dehedge.py                # Step 3: 确定性硬审计（单位/不等号/引文/极性/阴性翻转）与 WARN 分级
│       └── write_w06_outputs.py            # Step 4: v0.6 契约强校验、material_id 归一化与往返落盘
├── examples/
│   └── demo.py                             # 一键纯 stdlib 端到端 CLI 演示（含负面拦截、外科去冗与契约落盘）
├── assets/
│   ├── hero-banner.svg                     # 项目主视觉横幅
│   ├── before-after.svg                    # 外科去冗前后效果对比图
│   └── architecture.svg                    # 5 步确定性闭环架构图
├── tests/
│   └── test_w06.py                         # 24 项端到端、对抗探针与回归测试
└── tools/
    └── pack_check.py                       # Harbor 纯 UTF-8 / 纯 stdlib AST 静态合规检查
```
