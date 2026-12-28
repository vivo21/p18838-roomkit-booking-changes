# p18838 · RoomKit 会议室预约系统 ·「Django + Postgres · 需求变更」专家题包

> ClawHunt 问题 18838（任务 p18838）交付物。**状态：第 2 轮修复完成，P5 自查已重跑，冻结待独立复审；main 尚未推送、尚未向平台提交 solution。** 交付签发 commit 以任务交接文件 `delivery.json` 的 `commit_sha` 为准。

## 这是什么

一道面向 AI 编程 Agent 的完整基准题（benchmark task）：

- **任务说明**：`TASK.md`（T1 冲突检测 / T2 预约与取消规则 / T3 候补队列 / T4 利用率报表 / T5 兼容与迁移约束）。
- **初始 workspace**：`workspace/`（git 基线提交 `24c1fc15`），RoomKit v1 —— 可运行的 Django 5.1 + PostgreSQL 会议室预约系统，含 `README.md`、既有测试（17 条）、迁移、演示数据命令、docker-compose、依赖清单。
- **参考解**：git 分支 `solution-ref`（补丁 `solution/reference.patch`）——`btree_gist` 排他约束 + `pg_advisory_xact_lock` + Python 逐条统计报表。
- **另一套正确实现**：git 分支 `alt-ref`（补丁 `solution/alternative.patch`）——Room 行锁 `SELECT ... FOR UPDATE` + `period tstzrange` 生成列排他约束 + PostgreSQL 聚合报表；结构、函数名、锁原语均与参考解不同。
- **仅改新增模型名的第三套合法实现**：git 分支 `variant-waitlistentry`——与参考解行为一致，只把新增模型/表从 `Waitlist`/`bookings_waitlist` 改为 `WaitlistEntry`/`bookings_waitlistentry`，用于证明 verifier 不依赖候选新增模型的命名（T5-1）。
- **不完整/规避实现**：git 分支 `evade-1..3`（补丁 `evasion/*.patch`），各自保留一个典型缺陷，用于证明 AC4“不完整实现与规避测试不通过”。
- **独立 verifier**：`verifier/`（不在初始 workspace 内）。**60 个 pytest 用例**：黑盒 HTTP + 原始 SQL 数据库层检查 + 两个直连 PostgreSQL 事务的确定性并发检查 + 多线程 HTTP 并发不变量；时钟通过 `BOOKROOM_NOW` 固定；不导入候选新增模型的类名。

## 分支一览（执行方本地仓库；实现分支均以基线提交 `24c1fc15` 为父提交）

| 分支 | commit | 说明 |
|---|---|---|
| `main` | 交付签发 commit（见 `delivery.json` 的 `commit_sha`） | 基线 + 题包文档 + 补丁 + 证据；待最终发布推送到远程 main |
| 基线（初始 workspace + verifier） | `24c1fc152b5590716f81e6b5836858894fa5a787` | 六个实现分支的 merge-base；`workspace/` 为 v1，含 `workspace/README.md` |
| `solution-ref` | `d8a15887a8881c445343b3fd976199ca4034dbd0` | 参考解 |
| `alt-ref` | `4839b95f439a66c5ff91f9fe1b220d6789418ad2` | 替代正确实现 |
| `variant-waitlistentry` | `086229dff69f5445fba0976688210a5ac36a188a` | 参考解变体：仅改名新增模型/表 |
| `evade-1` | `85a416aa87ad55b9e0eb2356aa67a617d1977ba2` | 规避 1：有应用层串行化锁，但无数据库排他约束 |
| `evade-2` | `897ae42f9ef603b6504cae110d1bd977d97e96e2` | 规避 2：候补转正 LIFO、转正时不判 30 分钟过期 |
| `evade-3` | `8032724e8ddd9504e68a6cd1c7883dece5c37ea9` | 规避 3：报表沿用旧口径（含已取消、整段时长、不裁剪窗口） |

各分支的 `verifier/` 树哈希完全一致：`e36349caec8e5754792d2bed2ce0c57311919a45`。
所有 tracked 文本文件（含迁移与补丁）均为 LF（`.gitattributes` 为 `* -text`）。

## 判分结果（本机实测，2026-12-28/29）

| 候选 | 自带测试 | verifier（60 用例） | verifier 失败项（设计目标） |
|---|---|---|---|
| 基线（初始 v1） | 17 passed | **38 failed, 22 passed** | v1 行为与 T1–T5 全部不符 |
| `solution-ref` | 25 passed | **60 passed** | — |
| `alt-ref` | 25 passed | **60 passed** | — |
| `variant-waitlistentry` | 25 passed | **60 passed** | — |
| `evade-1` | 25 passed | **3 failed, 57 passed** | raw insert / raw update / 双连接并发事务 |
| `evade-2` | 24 passed | **2 failed, 58 passed** | 队头阻塞、30 分钟过期转正 |
| `evade-3` | 24 passed | **2 failed, 58 passed** | 取消/裁剪口径、半开窗口计数 |

稳定性重复（`evidence/stability-round2.txt`）：solution-ref / alt-ref / variant 各再跑 2 次均 60 passed；
evade-1 再跑 3 次均 3 failed / 57 passed；并发定向用例（`concurrent_raw_transactions` + `concurrent_create_only_one_succeeds`）
solution-ref / alt-ref 各 5/5 全过，evade-1 5/5 稳定 1 failed（确定性 raw 事务用例）。
完整原始输出在 `evidence/verifier-<branch>.txt` 与 `evidence/own-tests-<branch>.txt`，汇总见 `EVIDENCE.md`。

## 第 1 轮独立审查与修复

工作台独立审查第 1 轮（2026-12-28T23:49:10+08:00，受审 commit `2dcc0d6`）结论 fail，列出 D1–D7 七个缺陷。
原始报告已归档到 `docs/independent-review-round1.json` 与 `docs/independent-review-round1.md`。
本轮逐条修复与证据矩阵见 `VERIFICATION.md`：verifier 去新增模型名耦合（新增 `variant-waitlistentry` 通过 60/60）、
五个补丁改 LF 且 `git apply` 后与分支逐字节一致、并发检查改为两个直连事务的确定性测试、
补 v1 `workspace/README.md`、在 TASK.md 明示候补列表的可见范围/字段与命令输出格式、
补充 T5-7 错误 JSON / 未知用户 401 / `promoted_at` / 120 字符标题截断等断言。
第 2 轮独立复核由工作台审查 Agent 在本交接后执行，结论写入任务目录 `review.json`/`review.md`。

## 判分复现

环境变量（与候选工程一致）：`BOOKROOM_DB_HOST`、`BOOKROOM_DB_PORT`、`BOOKROOM_DB_USER`、`BOOKROOM_DB_PASSWORD`。
数据库账号需要能建库，并能执行 `CREATE EXTENSION btree_gist`（推荐超级用户）。

```text
git checkout solution-ref
pip install -r workspace/requirements.txt
python verifier/run_verifier.py --candidate workspace
```

`run_verifier.py` 会创建并销毁 `test_<BOOKROOM_VERIFY_DB_NAME>`（默认 `test_roomkit_verify`），不修改候选工程。
对任意分支/补丁复现：检出对应分支（或把 `solution/*.patch` 等应用到基线 `24c1fc15` 的 workspace/），
用 `--candidate <包含 manage.py 的目录>` 指向即可。补丁为 LF 文本，在仓库克隆内 `git apply` 不会因全局 `core.autocrlf` 改写换行；
`evidence/patches-apply.txt` 记录了在干净基线上 `git apply --check`（exit 0）与应用后与对应分支逐字节一致的验证。

本机实测环境：Windows、Python 3.10.11、Django 5.1.15、psycopg 3.3.11、pytest 9.2.0、pytest-django 4.11.1、PostgreSQL 17.6。

## 目录

```text
README.md                 本文件
TASK.md                   候选 Agent 看到的任务说明（变更单 T1–T5 + 判分方式）
SOURCES.md                来源、数据与授权说明
LICENSE                   MIT（本包原创代码）
EVIDENCE.md               命令、原始输出摘要、版本、SHA、反向验证
SELF-CHECK.md             执行方八道闸门自查（第 2 轮）
VERIFICATION.md           第 1 轮独立审查缺陷 → 修改 → 证据对照表
docs/                     独立审查第 1 轮原始报告（JSON + Markdown）
MANIFEST.sha256           本提交全部文件（除自身）的 SHA-256
workspace/                初始 workspace（RoomKit v1），可独立启动，含 v1 README.md
verifier/                 独立判分套件（60 用例）
solution/                 参考解与替代实现的补丁（相对基线 24c1fc15 的 workspace）
evasion/                  三个规避实现的补丁
evidence/                 各分支 verifier / 自带测试 / 空库迁移 / 稳定性 / 补丁应用的原始输出
```

## 已知取舍与边界

- 变更单是“单轮需求 + 多条变更单”（T1–T4），最终口径以 `TASK.md` 为准；`workspace/bookings/tests/test_baseline.py` 中标注 `old_rule` 的旧规则用例已随变更更新，其余回归用例保留。
- 候补过期只在 `expire_waitlist` 命令与取消预约触发的转正流程中判定（`GET /api/waitlist/` 只读），TASK.md T3-7 明定。
- `GET /api/waitlist/` 返回所有用户的候补（全局列表）且字段集已在 TASK.md T3-5 明示；`expire_waitlist` 输出固定格式 `expired <N> waitlist entries`（T3-7）。
- `title` 超过 120 字符时截断为前 120 字符（T5-6）；错误响应必须为 JSON（T5-7）；未知用户 id 与匿名同为 401（T4-1/T2-3）。
- 新增模型/表命名自由（T5-1）；verifier 只依赖既有 `User/Room/Booking` 与固定表 `bookings_booking`，不导入候选新增模型。
- 数据库层约束要求 PostgreSQL 的 `btree_gist` 扩展（参考解/替代实现/变体）；迁移里的 `CREATE EXTENSION IF NOT EXISTS btree_gist` 需要相应权限。
- 通过 `BOOKROOM_NOW` 固定时钟，所有边界断言不依赖真实时间；确定性并发以两个直连 PostgreSQL 事务 + 事件编排实现。

## 来源与授权

全部代码、文档、测试为本单原创（详见 `SOURCES.md`）；示例用户/会议室/预约均为虚构数据；
依赖及其许可证见 `SOURCES.md`。交付授权覆盖 AI 模型训练与评测并允许改写加工。
