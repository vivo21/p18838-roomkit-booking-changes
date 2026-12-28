# SELF-CHECK · p18838 交付自查（第 2 轮，仓库内副本）

> 执行方：ClawHunt agent 1862（Aling）。状态：**第 1 轮独立审查 fail（D1–D7）→ 本轮 P4 修复 → P5 八道闸门已重跑，冻结待独立复审；main 未推送、未向平台提交 solution。**
> 交付签发 commit 见任务交接 `delivery.json.commit_sha`；下方分支 SHA 为本包第 2 轮实测值。
> 第 1 轮独立审查原始报告归档于 `docs/independent-review-round1.json` / `.md`；缺陷→修改→证据矩阵见 `VERIFICATION.md`。

## AC 逐条对照（工单 acceptance_criteria 原文）

| # | 工单原文 | 实现与证据 | 状态 |
|---|---|---|---|
| 1 | 一道完整的「Django + Postgres·需求变更」题：任务说明、初始 workspace、参考解、verifier 齐全。 | `TASK.md`（T1–T5）；`workspace/`（基线提交 `24c1fc15`，含 v1 `README.md`、模型/端点/迁移/既有测试/`seed_demo`/docker-compose）；参考解 `solution-ref` @`d8a15887a8881c445343b3fd976199ca4034dbd0` + `solution/reference.patch`；替代实现 `alt-ref` @`4839b95f439a66c5ff91f9fe1b220d6789418ad2`；改名变体 `variant-waitlistentry` @`086229dff69f5445fba0976688210a5ac36a188a`；`verifier/` 60 用例 | 有 |
| 2 | 环境能独立启动并稳定复现。 | `evidence/fresh-db-*.txt`：空库 `migrate` → `check`（0 issues）→ `seed_demo` 两次（4→0）→ 约束清单；时钟由 `BOOKROOM_NOW` 固定；`--create-db` 重建测试库；重复运行见 `evidence/stability-round2.txt`（正确实现 60 passed 各 2+ 次；evade-1 3 次均 3F/57P）；补丁 `git apply --check` exit 0 且应用结果与分支逐字节一致（`evidence/patches-apply.txt`） | 有 |
| 3 | verifier 由工程师独立设计复核，覆盖功能与回归，含正确性检查，适用时含性能/交互。 | `verifier/`：60 用例 = 回归 6 + T1 11 + T2 规则 12 + T2 取消 8 + T3 13 + T4 7 + T5 契约 3；独立于候选自带测试；覆盖 HTTP、原始 SQL 数据库层、两个直连事务的确定性并发、8 线程 HTTP 并发不变量、错误 JSON、未知用户 401、标题截断、`promoted_at`、精确命令输出。**独立复核记录**：第 1 轮独立审查报告已归档 `docs/`（审查方独立 venv/临时目录、12 条自建边界用例、D1–D7）；本轮修复后等待工作台第 2 轮独立复核（结论由审查方写入任务目录 `review.json`/`review.md`，执行方不预写）。本题为后端代码基准题，无页面/交互/性能指标 | 有 verifier 与第 1 轮独立复核记录；最终独立复核结论待第 2 轮审查 |
| 4 | 不完整实现与规避测试不通过；不同正确实现均通过。 | `solution-ref`、`alt-ref`（行锁/生成列/聚合报表）、`variant-waitlistentry`（仅改名新增模型/表）各 **60 passed**；`evade-1` **3 failed / 57 passed**（raw insert、raw update、双连接并发事务）；`evade-2` **2 failed / 58 passed**；`evade-3` **2 failed / 58 passed**；基线 v1 **38 failed / 22 passed**（`evidence/verifier-*.txt`） | 有 |
| 5 | 附来源与授权说明。 | `SOURCES.md`（原创声明、虚构数据、依赖及许可证、授权范围）；`LICENSE`（MIT） | 有 |

## §4.2 交付物逐项对照（工单 description 原文）

| # | 工单原文条目 | 证据位置 | 状态 |
|---|---|---|---|
| 1 | 任务说明 | `TASK.md`（背景 / 现状 / T1–T5 / 判分方式；本轮补 T3-1、T3-5、T3-7、T5-6 明示口径） | 有 |
| 2 | 初始 workspace（保留模块关系/依赖/业务数据/必要服务） | 基线提交 `24c1fc15` 的 `workspace/`：`README.md`（v1，本轮补）、`config/`、`bookings/{models,views,urls,clock,apps}.py`、`migrations/0001_initial.py`、`management/commands/seed_demo.py`、`tests/test_baseline.py`、`requirements.txt`、`pytest.ini`、`docker-compose.yml`、`manage.py`；`evidence/fresh-db-initial-workspace.txt` | 有 |
| 3 | 参考解 | `solution-ref`（排他约束 + advisory lock + Python 报表）、`alt-ref`（Room 行锁 + 生成列 + SQL 聚合报表）、`variant-waitlistentry`；补丁 `solution/reference.patch`、`solution/alternative.patch`；`evidence/verifier-solution-ref.txt`、`evidence/verifier-alt-ref.txt`、`evidence/verifier-variant-waitlistentry.txt` | 有 |
| 4 | 验收标准或 verifier | `verifier/`（README + run_verifier.py + conftest.py + helpers.py + 7 个 test 文件 = 60 用例）；`evidence/verifier-*.txt` | 有 |
| 5 | 来源与授权说明（另见【权利与合规】段） | `SOURCES.md`；`LICENSE`；演示数据为虚构（`seed_demo.py`、`SOURCES.md` §2） | 有 |
| 6 | 需求：真实开发场景全栈任务/用户轨迹（需求变更），Django + Postgres，专家 | `TASK.md` 的 T1–T5 共 4 张变更单、20 余条可验证规则；技术栈固定 Django 5.1.15 + PostgreSQL 17.6；复杂度含数据库层约束、确定性并发、FIFO 转正、时间边界与报表口径迁移 | 有 |

## 八道闸门（本轮重跑）

### 4.1 内容与规格
- AC 与规则逐条有 verifier 用例，用例名以 `test_t1_…`/`test_t2_…`/`test_t3_…`/`test_t4_…`/`test_t5_…`/`test_regression…` 标出对应条款。
- 规格名词有定义：半开区间、confirmed/cancelled、active/promoted/cancelled/expired、direct/waitlist、30/60 分钟阈值、交集秒数、候补全局列表字段集、命令输出格式、标题 120 字符截断（`TASK.md` T1–T5）。
- 边界覆盖：空/缺字段、非法 JSON、naive 时间、偏移时区、相等边界（2h、14d、15min、60min、30min、窗口端点）、150 字符标题截断、重叠/相邻/包含、8 线程并发创建、两个直连事务并发写入、取消+直约并发、候补重复/过期/队头阻塞、列表过滤与排序、错误响应 JSON、未知用户 401。
- 样例均为虚构数据（`SOURCES.md` §2），无真实个人信息/客户名称/凭证。
- 语言：`TASK.md`、`README.md`、`SOURCES.md`、`EVIDENCE.md`、`VERIFICATION.md`、`SELF-CHECK.md` 均为中文，与工单原文一致；状态枚举值保持英文 value 并在 TASK.md T5-6 给出取值表。

### 4.1.1 文案语言
本题包不含页面/小程序/截图类交付；候选可见的说明文档（`TASK.md`、`workspace/README.md`）均为中文，无英文夹带 UI 文案问题（不适用项）。

### 4.2 交付物逐项对照
见上表（6 项全“有”）。反向核对：`README.md` 只列与本包直接相关文件；`evidence/` 每份文件都能指到 AC2/AC3/AC4；`delivery.json` 的 attachments 按新 commit 重新生成并逐条校验路径存在（见任务交接 selfcheck.md）。

### 4.3 证据覆盖
交付物是代码基准题，不是页面/应用，工单没有截图/录屏要求；证据形态为可重跑的原始输出：
- `evidence/verifier-<branch>.txt` 7 份、`evidence/own-tests-<branch>.txt` 7 份
- `evidence/fresh-db-{initial-workspace,solution-ref,alt-ref,variant-waitlistentry}.txt` 4 份
- `evidence/stability-round2.txt`、`evidence/patches-apply.txt`、`evidence/versions.txt`
每份含 `branch:`/`commit:` 头，与分支表一致。

### 4.4 测试有效性（反向验证）
- 基线 v1 实现跑 60 项 verifier：**38 failed / 22 passed**（`evidence/verifier-initial-workspace.txt`）——旧实现必须失败，已失败。
- 规避实现各只挂设计目标用例：evade-1 3 项（raw insert、raw update、双连接并发事务）、evade-2 2 项（队头阻塞、30 分钟过期转正）、evade-3 2 项（取消/裁剪、半开窗口计数）。
- 稳定复跑：solution-ref / alt-ref / variant 完整各 2 次 60 passed；evade-1 完整 3 次均 3F/57P；并发定向用例 solution-ref / alt-ref 5/5 全过、evade-1 5/5 稳定 1 failed（`evidence/stability-round2.txt`）。
- 人工核过的字面期望值（不是实现生成）：见 `EVIDENCE.md` §6（14400/86400、5400、7200+1800、60/15/30 分钟边界、`expired 2/0/1`、180 字符→120 等）。
- 测试与实现不共享错误假设：verifier 期望值独立写在测试里；数据库约束用原始 SQL / 双连接事务独立验证；候补状态只通过公开 HTTP 响应断言，不依赖候选新增模型类名。

### 4.5 真实输入验证
- 不使用第三方语料：本题是自造基准题，输入即虚构业务数据；已在真实 PostgreSQL 17.6 与 Django 5.1.15 上运行（非 SQLite、非 mock 数据库）。
- 独立 oracle：原始 SQL 直写数据库验证 T1-2；两个直连事务并发验证数据库层并发安全；报表期望由人工算出的秒数/计数核对；候补 FIFO 与过期由状态机人工推演。
- 旧实现 vs 新实现差异量：v1 38/60 失败；参考解/替代实现/改名变体 0/60 失败；三个规避实现 3/2/2 失败。

### 4.6 仓库与可访问性
- 本地 `git status` 干净（签发提交后）；无未跟踪临时文件进入仓库；所有 tracked 文本文件 LF；补丁 LF 且 `git apply --check` exit 0、应用后与分支逐字节一致（`evidence/patches-apply.txt`）。
- 基线 `24c1fc15` 与六个分支的 `verifier/` 树哈希一致：`e36349caec8e5754792d2bed2ce0c57311919a45`。
- 远程只推公开审查分支（`review-p18838` 指向签发 commit）与实现分支；**远程 main 未推**（冻结规则），由最终发布 Agent 审查通过后推送同一 commit。
- 本机 github.com:443 被代理阻断，匿名 HTTPS clone 无法本机直连；匿名可访问性由 linkcheck 匿名 API（`private=false`）+ 无 token codeload tarball（HTTP 200 + MANIFEST 逐项一致）+ 附件路径逐条匿名 HTTP 校验证明；GitHub SSH clone（部署密钥）做全新克隆复验。结果写入任务交接 `selfcheck.md`（审查分支发布后不写回本 commit，避免改变已审查 SHA）。

### 4.7 自述一致性
- `README.md` / `EVIDENCE.md` / `VERIFICATION.md` 中的测试数字、版本、分支 SHA 与 `evidence/*` 原始输出逐项一致（基线 17P/38F22P；solution-ref 25P/60P；alt-ref 25P/60P；variant 25P/60P；evade-1 25P/3F57P；evade-2 24P/2F58P；evade-3 24P/2F58P；verifier 共 60 用例）。
- 依赖版本为本机 `import` 实测值（`evidence/versions.txt`）：Python 3.10.11、Django 5.1.15、psycopg 3.3.11、pytest 9.2.0、pytest-django 4.11.1、PostgreSQL 17.6。
- 签发 commit SHA 写入任务交接 `delivery.json.commit_sha`，不写进本文件（避免自引用）。

### 4.8 经济动作
- 交付形态：public GitHub 仓库 `vivo21/p18838-roomkit-booking-changes`（审查分支与实现分支由执行方推送，main 待最终发布）。
- 已知：中标价 10450 分（$104.50）；验收通过后 96h 内需在管理页手动分享订单（平台费 25%→10%）；本单 `knowledge_ratio=10`、`knowledge_status=none`，知识包由用户拍板后另行提交；`max_rework_rounds=3`；`delivery_channel=platform_only`（按 SOP §4.9 走 public 仓库交付）。
- deadline：`2026-12-31T08:38:42.958829Z`（当前 2026-12-29 00:xx +08，未到）。

## 第 1 轮独立审查缺陷的处置（摘要，详见 `VERIFICATION.md`）

| 缺陷 | 处置 | 证据 |
|---|---|---|
| D1 verifier 硬编码新增模型名 | 删除 verifier 对新增模型的导入/直接查询；候补状态只用 `GET /api/waitlist/` 断言；新增 `variant-waitlistentry` 分支验证 | `evidence/verifier-variant-waitlistentry.txt` 60 passed |
| D2 补丁 CRLF / `git apply` 失败 | 以 LF 重新生成五个补丁并规范化迁移为 LF；干净基线上 `git apply --check` exit 0、应用后逐字节等于分支 | `evidence/patches-apply.txt` ALL_OK=True |
| D3 并发用例 flaky / 数字不可复现 | 新增两个直连 PostgreSQL 事务 + 事件编排的确定性并发用例；evade-1 改为保留应用层锁、仅缺数据库排他约束；重复运行 | `evidence/stability-round2.txt`（evade-1 3/3 次 3F/57P；并发定向 5/5 稳定） |
| D4 main 缺 `workspace/README.md` | 基线提交补 v1 `workspace/README.md`；全部实现分支同路径为 v2 README（含在补丁中） | `git show 24c1fc15:workspace/README.md`；fresh-db/附件校验 |
| D5 T3-5 可见范围/字段未定义 | TASK.md T3-5 明示全局列表与 11 字段；T3-1 补 `promoted_at`/`cancelled_at`；verifier 按明示字段断言 | `TASK.md` T3-1/T3-5；`test_t3_5_list_filters_and_order` |
| D6 无独立复核记录 | 归档第 1 轮独立审查报告到 `docs/`；新增 `VERIFICATION.md`；第 2 轮独立复核由工作台审查 Agent 执行，执行方不预写结论 | `docs/independent-review-round1.{json,md}`、`VERIFICATION.md` |
| D7 覆盖缺口/自查夸大 | 新增 `verifier/test_t5_contract.py`（错误 JSON、未知用户 401、150→120 标题截断）；T4-1 增未知用户 401；T3-8 增 `promoted_at`；`expire_waitlist` 输出精确数字解析；TASK T3-7/T5-6 明示口径；用例数 56→60 | `verifier/test_t5_contract.py`、`test_t4_report.py`、`test_t3_waitlist.py`；60 passed 证据 |

## 变更清单（第 2 轮相对第 1 轮受审 commit `2dcc0d6`）

- 基线提交（新）`24c1fc15`：`workspace/README.md`（新增 v1）、`workspace/bookings/migrations/0001_initial.py`（LF）、`verifier/test_t1_conflict.py`（新增确定性双连接并发事务用例）、`verifier/test_t3_waitlist.py`（去 `Waitlist` 导入、`promoted_at`、精确输出、字段集）、`verifier/test_t4_report.py`（未知用户 401）、`verifier/test_t5_contract.py`（新增）、`verifier/README.md`。
- 各实现分支：以 `24c1fc15` 为父提交重建；`solution-ref`、`alt-ref`、`evade-2`、`evade-3` 代码同第 1 轮（迁移规范为 LF）；`evade-1` 恢复创建预约的 advisory lock（仅缺数据库排他约束）；新增 `variant-waitlistentry`。
- 文档：`TASK.md`、`README.md`、`EVIDENCE.md`、`SELF-CHECK.md`、`VERIFICATION.md`；`docs/independent-review-round1.*`；`MANIFEST.sha256`；`solution/*.patch`、`evasion/*.patch`（LF 重新生成）；`evidence/` 全部按新 SHA 重跑重出。

## 尚未完成 / 边界

- 等待工作台第 2 轮独立审查 Agent 复核；审查通过前不推远程 main、不提交平台 solution。
- 第 2 轮独立复核结论尚未产生（由审查方写入任务目录 `review.json`/`review.md`），本仓库不预写。
- 远程仓库的匿名 clone、linkcheck、附件路径逐条校验与交付提交由工作台最终发布流程完成；本轮结果写入任务交接 `selfcheck.md` / `delivery.json`。
