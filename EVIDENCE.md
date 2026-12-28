# EVIDENCE · 可复现证据日志（第 2 轮，2026-12-29）

> 所有数字来自本机实际运行输出，原始全文在 `evidence/` 目录。
> 环境：Windows；Python 3.10.11；Django 5.1.15；psycopg 3.3.11；pytest 9.2.0；pytest-django 4.11.1；PostgreSQL 17.6（127.0.0.1:5433）。
> 测试数据库：`test_roomkit_verify`（每次运行由 pytest-django 创建并销毁）；空库迁移验证用独立空库 `roomkit3_base / roomkit3_ref / roomkit3_alt / roomkit3_variant`。

## 1. 基线与分支 commit SHA

| 分支 | commit | 说明 |
|---|---|---|
| `main` | 交付签发 commit（见任务交接 `delivery.json.commit_sha`） | 基线 + 文档 + 补丁 + 证据；待最终发布推送到远程 main |
| 基线（初始 workspace + verifier） | `24c1fc152b5590716f81e6b5836858894fa5a787` | 六个实现分支的 merge-base；`workspace/` 为 v1（含 `workspace/README.md`），`verifier/` 为 60 用例版 |
| `solution-ref` | `d8a15887a8881c445343b3fd976199ca4034dbd0` | 参考解（排他约束 + advisory lock + Python 报表） |
| `alt-ref` | `4839b95f439a66c5ff91f9fe1b220d6789418ad2` | 替代正确实现（Room 行锁 + 生成列排他约束 + SQL 聚合报表） |
| `variant-waitlistentry` | `086229dff69f5445fba0976688210a5ac36a188a` | 参考解变体：仅把新增模型/表改名为 `WaitlistEntry` / `bookings_waitlistentry` |
| `evade-1` | `85a416aa87ad55b9e0eb2356aa67a617d1977ba2` | 规避 1：有应用层串行化锁，无数据库排他约束 |
| `evade-2` | `897ae42f9ef603b6504cae110d1bd977d97e96e2` | 规避 2：候补转正 LIFO、转正不判 30 分钟过期 |
| `evade-3` | `8032724e8ddd9504e68a6cd1c7883dece5c37ea9` | 规避 3：报表沿用旧口径 |

- 七个分支的 `verifier/` 树哈希完全一致：`e36349caec8e5754792d2bed2ce0c57311919a45`（`git rev-parse <branch>:verifier`）。
- 所有 tracked 文本文件为 LF（含 `bookings/migrations/0001_initial.py`、各实现分支的 `0002_waitlist.py` 与五个补丁）。
- 第 1 轮受审 commit 为 `2dcc0d6d64a175c013d7e24dc598d127397258c5`（已作废，仅保留于独立审查历史记录中）。

## 2. verifier 清单（60 用例）

| 文件 | 用例数 | 条款覆盖 |
|---|---|---|
| `verifier/test_regression.py` | 6 | T5 既有端点、鉴权、列表过滤、基础校验、管理员取消 |
| `verifier/test_t1_conflict.py` | 11 | T1 半开区间重叠/相邻/跨房间、取消后释放、管理员重叠、数据库后端、原始 SQL 插入/更新、8 线程 HTTP 并发创建、两个直连 PostgreSQL 事务并发写入（确定性） |
| `verifier/test_t2_rules.py` | 12 | T2 会员 2h/14d/15min/未来时间边界、管理员豁免、时区归一化/无时区拒绝 |
| `verifier/test_t2_cancel.py` | 8 | T2 60 分钟边界、管理员任意时刻、非所有者 403、幂等且不转正、401/404 |
| `verifier/test_t3_waitlist.py` | 13 | T3 加入/规则/去重/列表（字段集）/取消、`expire_waitlist` 输出精确条数与 30 分钟边界、FIFO 转正与队头不阻塞、`promoted_at`、转正过期、取消候补不转正、并发取消+直约 |
| `verifier/test_t4_report.py` | 7 | T4 仅管理员（含未知用户 401）、参数校验、active 房间与排序、交集裁剪、取消排除、半开窗口计数、0 利用率、偏移时区窗口 |
| `verifier/test_t5_contract.py` | 3 | T5-7 错误响应 JSON（Content-Type + 可解析）、T5-1/T4-1 未知用户 401、T5-6 标题 120 字符截断（预约与候补） |

合计 **60**。时钟由 `verifier/conftest.py` 通过环境变量 `BOOKROOM_NOW=2027-03-10T08:00:00Z` 固定。

## 3. 运行命令与原始输出摘要

### 3.1 verifier（每个分支检出后运行）

```text
python verifier/run_verifier.py --candidate <branch>/workspace --pytest-args --tb=no
```

| 分支 | 输出摘要（原文） | 证据文件 |
|---|---|---|
| 基线（初始 v1） | `38 failed, 22 passed in 12.50s` | `evidence/verifier-initial-workspace.txt` |
| solution-ref | `60 passed in 13.59s` | `evidence/verifier-solution-ref.txt` |
| alt-ref | `60 passed in 12.56s` | `evidence/verifier-alt-ref.txt` |
| variant-waitlistentry | `60 passed in 10.93s` | `evidence/verifier-variant-waitlistentry.txt` |
| evade-1 | `3 failed, 57 passed in 10.01s` | `evidence/verifier-evade-1.txt` |
| evade-2 | `2 failed, 58 passed in 9.21s` | `evidence/verifier-evade-2.txt` |
| evade-3 | `2 failed, 58 passed in 8.75s` | `evidence/verifier-evade-3.txt` |

### 3.2 各分支自带测试

```text
python -m pytest --tb=no -o addopts= -q     # 在 <branch>/workspace 下
```

| 分支 | 输出摘要（原文） | 证据文件 |
|---|---|---|
| 基线（初始 v1） | `17 passed in 4.54s` | `evidence/own-tests-initial-workspace.txt` |
| solution-ref | `25 passed in 5.88s` | `evidence/own-tests-solution-ref.txt` |
| alt-ref | `25 passed in 6.46s` | `evidence/own-tests-alt-ref.txt` |
| variant-waitlistentry | `25 passed in 5.83s` | `evidence/own-tests-variant-waitlistentry.txt` |
| evade-1 | `25 passed in 3.92s` | `evidence/own-tests-evade-1.txt` |
| evade-2 | `24 passed in 3.75s` | `evidence/own-tests-evade-2.txt` |
| evade-3 | `24 passed in 4.13s` | `evidence/own-tests-evade-3.txt` |

说明：evade-2 移除了自带的 FIFO 转正用例、evade-3 移除了自带的报表交集用例并改写了基线报表期望值（合计 24 项）；自带测试全绿仍不足以证明正确，需要独立 verifier。

### 3.3 规避/不完整实现被 verifier 拦下的具体用例

| 分支 | 失败用例（`FAILED` 行） |
|---|---|
| evade-1 | `test_t1_2_db_constraint_rejects_overlapping_raw_insert`、`test_t1_2_db_constraint_rejects_overlapping_raw_update`、`test_t1_2_concurrent_raw_transactions_only_one_commits` |
| evade-2 | `test_t3_8_head_of_line_does_not_block_later`、`test_t3_8_promotion_expires_entry_at_thirty_minute_boundary` |
| evade-3 | `test_t4_3_booked_seconds_clamped_and_cancelled_excluded`、`test_t4_4_booking_count_overlap_semantics` |

初始 v1 实现失败 **38** 项（覆盖 T1 冲突、T2 规则/取消、T3 候补全部、T4 报表全部、T5 契约），通过 22 项为稳定回归与部分基础断言；完整清单见 `evidence/verifier-initial-workspace.txt`。

### 3.4 稳定性重复（`evidence/stability-round2.txt` 原文摘要）

```text
full solution-ref d8a15887 run1 : 60 passed in 8.08s
full solution-ref d8a15887 run2 : 60 passed in 7.93s
full alt-ref 4839b95f run1 : 60 passed in 8.31s
full alt-ref 4839b95f run2 : 60 passed in 8.50s
full variant-waitlistentry 086229df run1 : 60 passed in 8.96s
full variant-waitlistentry 086229df run2 : 60 passed in 8.04s
full evade-1 85a416aa run1 : 3 failed, 57 passed in 7.93s
full evade-1 85a416aa run2 : 3 failed, 57 passed in 7.81s
full evade-1 85a416aa run3 : 3 failed, 57 passed in 7.44s
full evade-2 897ae42f run1 : 2 failed, 58 passed in 7.65s
full evade-3 8032724e run1 : 2 failed, 58 passed in 7.81s
concurrency solution-ref run1..run5 : 2 passed, 58 deselected（5/5）
concurrency alt-ref      run1..run5 : 2 passed, 58 deselected（5/5）
concurrency evade-1      run1..run5 : 1 failed, 1 passed, 58 deselected（5/5）
```

`concurrency` 定向筛选的是 `test_t1_2_concurrent_raw_transactions_only_one_commits` 与 `test_t1_2_concurrent_create_only_one_succeeds`：
正确实现 5/5 全过；evade-1 5/5 稳定只有确定性 raw 事务用例失败（HTTP 并发用例因保留了应用层串行化锁而通过）。

## 4. 数据库层、并发与时钟

- **数据库层约束**（T1-2）：`test_t1_conflict.py` 用 `django.db.connection` 绕过 ORM/视图直接 `INSERT` / `UPDATE` `bookings_booking`，断言重叠写入抛出 `DatabaseError`。参考解为 `booking_no_overlap_confirmed EXCLUDE USING gist (room_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE (status='confirmed')`；替代实现为生成列 `period tstzrange` 上的 `booking_period_no_overlap`。
- **确定性并发事务**（T1-2）：两个 `psycopg.connect(...)` 直连测试库、各自 `BEGIN`；事务 A 先插入 `[10h,11h)` 未提交，事件同步后事务 B 插入重叠的 `[10h30m,11h30m)`；0.5s 后放行 A 提交。有数据库约束时 B 的 INSERT 阻塞并最终抛错、只有 A 提交；无约束时两事务都提交成功——测试断言行数恰为 1、B 必须报错，因此该用例对 evade-1 是确定的失败、对正确实现是确定的通过。
- **HTTP 并发**（T1-2、T3-10）：8 线程 `Barrier` 同起 POST 同一时段，断言 `201×1 + 409×7` 且库中 confirmed 仅 1 条；3 轮“管理员取消 + 其他会员直接预约”并发，断言任意时刻该时段 confirmed 仅 1 条，且候补状态与直接预约结果一致（201 → 候补 active；409 → 候补 promoted），候补状态只用 `GET /api/waitlist/` 响应断言。
- **时钟**（T5-5）：`bookings/clock.py` 读取 `BOOKROOM_NOW`；验证器默认固定为 `2027-03-10T08:00:00Z`，并推进到 60 分钟取消、15 分钟提前量、30 分钟过期等边界。

## 5. 全新空库迁移证据

`evidence/fresh-db-*.txt`：先 `CREATE DATABASE` 空库，再在对应分支工作树执行 `python manage.py migrate`、`check`、`seed_demo` 两次（幂等）并列出表与 `bookings_booking` 约束。

| 分支 | migrate | check | seed_demo 第一次 / 第二次 | 表与约束 |
|---|---|---|---|---|
| 基线（初始 v1） | `0001_initial OK` | `System check identified no issues (0 silenced).` | `users=4 rooms=4 new_bookings=4` / `new_bookings=0` | 表 `bookings_booking, bookings_room, bookings_user`；仅 PK/FK，无排他约束（v1 故意） |
| solution-ref | `0001_initial`、`0002_waitlist OK` | 同上 | 同上 | 表新增 `bookings_waitlist`；约束 `booking_no_overlap_confirmed ... WHERE status='confirmed'` |
| alt-ref | `0001_initial`、`0002_waitlist OK` | 同上 | 同上 | 表新增 `bookings_waitlist`；约束 `booking_period_no_overlap`（`period` 生成列） |
| variant-waitlistentry | `0001_initial`、`0002_waitlist OK` | 同上 | 同上 | 表新增 `bookings_waitlistentry`；约束 `booking_no_overlap_confirmed` |

## 6. 反向验证与独立期望值

- **旧实现必须失败**：基线 v1 跑 60 项 verifier 得 `38 failed / 22 passed`（§3.1）；其自带 17 项 v1 测试仍全过。
- **规避实现必须失败**：evade-1/2/3 分别 `3 failed / 57 passed`、`2 failed / 58 passed`、`2 failed / 58 passed`，且重复运行稳定（§3.4）。
- **不同正确实现均通过**：solution-ref、alt-ref（行锁/生成列/聚合报表）、variant-waitlistentry（仅改名新增模型/表）均为 `60 passed`，重复运行稳定。
- **人工核过的字面期望值**（未由实现生成）：
  - T1 相邻：`[4h,5h)` 与 `[3h,4h)`、`[5h,6h)` 均允许；
  - T2 边界：2h 允许、2h+1s 拒绝；14d 允许、14d+1min 拒绝；15min 允许、14min59s 拒绝；60min 允许、59min59s 拒绝；
  - T3 边界：`start-now == 30min` 过期、31min 保留；FIFO 场景 W2 `[2h,2h30m)` 转正而 W1 `[2h,4h)` 因 B2 冲突保持 active；`promoted_at == BASE_NOW`；`expire_waitlist` 输出精确为 `expired 2 waitlist entries` / `expired 0 waitlist entries` / `expired 1 waitlist entries`；
  - T4 算例：窗口 86400 秒，三条预约交集 5400 + 3600 + 5400 = 14400，`utilization = 14400/86400`；计数算例：`start == from` 与 `start == to` 分别计入/不计入，尾部相交 1800 秒只计交集；
  - T5：150 字符标题截断为前 120 字符；400/401/403/404/409 的 Content-Type 为 `application/json` 且可解析；未知用户 999999 各端点均 401。

## 7. 补丁（LF）与应用验证

`evidence/patches-apply.txt` 原文摘要：

```text
solution/reference.patch: bytes=43520 crlf_after=0
solution/alternative.patch: bytes=48349 crlf_after=0
evasion/evade-1.patch: bytes=43212 crlf_after=0
evasion/evade-2.patch: bytes=42596 crlf_after=0
evasion/evade-3.patch: bytes=42582 crlf_after=0
solution/reference.patch -> solution-ref: git apply --check exit=0; apply exit=0; applied_tree_equal_to_branch=True
solution/alternative.patch -> alt-ref: ... True
evasion/evade-1..3.patch -> evade-1..3: ... True
ALL_OK=True
```

补丁相对基线 `24c1fc15` 的 `workspace/` 生成；在由 `git archive <基线>` 导出的干净目录中验证
（`git -c core.autocrlf=false -c core.eol=lf apply --check` exit 0，应用后 `workspace/` 与对应分支树逐字节一致）。
五个补丁自身 CR 字节数为 0；迁移文件与补丁均为 LF。

## 8. 第 1 轮独立审查记录（原始报告归档于 `docs/`）

- 独立审查方：ClawHunt 工作台独立审查 Agent（独立会话、独立 Python venv 与临时目录，未复用执行方环境）。
- 时间：2026-12-28T23:49:10+08:00；受审 commit：`2dcc0d6d64a175c013d7e24dc598d127397258c5`；结论：**fail**。
- 原始报告：`docs/independent-review-round1.json`（机器可读）与 `docs/independent-review-round1.md`（完整 501 行报告，含 12 条独立边界用例与复现日志）。
- 缺陷 D1–D7 与本轮修改/证据的逐条对照见 `VERIFICATION.md`。
- 第 2 轮独立复核由工作台在本交接后执行，结论写入任务交接目录 `review.json`/`review.md`；执行方不代写审查结论。

## 9. 已知取舍

1. 候补过期只在 `expire_waitlist` 命令与取消预约触发的转正流程中判定；`GET /api/waitlist/` 只读（TASK T3-7）。
2. T3-10 的“并发取消 + 直接预约”允许两种合法结果（候补转正或直接预约成功），验证器检查不变量而非固定赢家。
3. 排他约束依赖 `btree_gist` 扩展；若数据库账号无 `CREATE EXTENSION` 权限，迁移会失败（TASK/SOURCES 已写明）。
4. 报表 `from/to` 为带时区 ISO 8601，窗口半开 `[from,to)`，跨窗口预约只计交集整数秒（T4-3/T4-4）。
5. 本包不含 UI 截图/性能面板：交付物是后端代码基准题，工单与 TASK.md 均无页面/交互/性能验收项。
6. 独立审查第 2 轮结论在本轮交接时尚未产生；AC3 的最终满足以工作台独立复审结论为准（不在仓库内预写）。

## 10. 证据文件索引

- `evidence/verifier-{initial-workspace,solution-ref,alt-ref,variant-waitlistentry,evade-1,evade-2,evade-3}.txt`
- `evidence/own-tests-{同七项}.txt`
- `evidence/fresh-db-{initial-workspace,solution-ref,alt-ref,variant-waitlistentry}.txt`
- `evidence/stability-round2.txt`、`evidence/patches-apply.txt`、`evidence/versions.txt`
- `solution/reference.patch`、`solution/alternative.patch`、`evasion/evade-{1,2,3}.patch`
- `docs/independent-review-round1.json`、`docs/independent-review-round1.md`
