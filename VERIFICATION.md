# VERIFICATION · 第 1 轮独立审查缺陷处置与复核记录

## 0. 独立审查记录（第 1 轮）

| 项 | 内容 |
|---|---|
| 审查方 | ClawHunt 工作台独立审查 Agent（独立会话；审查方自建 Python venv、临时克隆与 `review-tmp/` 目录，未复用执行方环境） |
| 审查时间 | 2026-12-28T23:49:10+08:00 |
| 受审 commit | `2dcc0d6d64a175c013d7e24dc598d127397258c5`（第 1 轮交付签发 commit，已作废） |
| 受审 delivery.json SHA-256 | `1fe9b5236532b3bd91cf02964dcb617c4d08039290f9b306b37474f73641afeb` |
| 结论 | **fail**（7 项缺陷 D1–D7） |
| 原始报告 | `docs/independent-review-round1.json`、`docs/independent-review-round1.md`（完整报告，501 行；含审查方自建 12 条独立边界用例与复现日志索引 `review-tmp/`） |
| 审查边界 | 审查方只读受审交付物与远程公开信息，未修改交付仓库、`delivery.json`、`selfcheck.md`，未 push，未向 ClawHunt 提交 solution |

审查方在 `docs/independent-review-round1.md` §4.6 记录了 12 条按 TASK.md 手工推演期望值的独立边界用例
（solution-ref 12 passed、alt-ref 12 passed），并以仅改名新增模型的变体复现了 D1；本文件 §2 的“独立复核记录”
即指该轮第 1 轮报告与工作台后续第 2 轮审查，二者均为独立于执行方的审查产物。

> 第 2 轮独立复核：由工作台在执行方交付本 commit 后自动拉起的独立审查 Agent 执行，结论写入任务交接目录
> `review.json` / `review.md`。执行方不预写、不代替审查结论。本轮仅记录第 1 轮事实与本轮修改证据。

## 1. 第 1 轮缺陷处置矩阵

| # | 缺陷（第 1 轮） | 本轮修改（事实） | 测试/证据 |
|---|---|---|---|
| D1（high） | verifier 硬编码新增模型名 `Waitlist`，违反 TASK T5-1「新增模型/表可自行命名」 | 删除 verifier 对新增模型的全部导入与直接查询：`test_t3_10` 改为用 `GET /api/waitlist/` 响应按 `id` 断言候补状态；其余用例只导入 T5-1 要求保留的 `User`/`Room`/`Booking`，数据库层检查只使用固定表 `bookings_booking`。新增分支 `variant-waitlistentry`（参考解仅把 `Waitlist`→`WaitlistEntry`、表 `bookings_waitlist`→`bookings_waitlistentry`，迁移自洽）验证解耦 | `verifier/test_t3_waitlist.py` 不再含 `from bookings.models import Waitlist`；`variant-waitlistentry` commit `086229dff69f5445fba0976688210a5ac36a188a`：自带测试 25 passed、verifier **60 passed**（`evidence/verifier-variant-waitlistentry.txt`，与 `evidence/own-tests-variant-waitlistentry.txt`）；`evidence/fresh-db-variant-waitlistentry.txt` 显示表为 `bookings_waitlistentry` |
| D2（medium） | 五个 `.patch` 为 CRLF，`git apply --check` 全部 exit 1 | 用 `git -c core.autocrlf=false -c core.eol=lf diff 24c1fc15 <branch> -- workspace` 重新生成五个补丁（LF，CR 字节数 0）；同时把基线与各分支中的 Django 迁移文件规范化为 LF（此前 `0001/0002` 为 CRLF，导致套用结果与分支字节不一致） | `evidence/patches-apply.txt`：五个补丁 `crlf_after=0`；在基线干净导出上逐个 `git apply --check exit=0`、`git apply exit=0`、`applied_tree_equal_to_branch=True`、`ALL_OK=True`；五个补丁字节数与 `git diff` 一致（reference 43520、alternative 48349、evade-1 43212、evade-2 42596、evade-3 42582） |
| D3（medium） | 并发创建用例 flaky（evade-1 偶发通过），README/EVIDENCE/selfcheck 的「3 failed/53 passed」不可复现 | 新增确定性用例 `test_t1_2_concurrent_raw_transactions_only_one_commits`：两个 `psycopg` 直连连接各起事务，A 插入 `[10h,11h)` 未提交，事件同步后 B 插入重叠区间 `[10h30m,11h30m)`，再放行 A 提交；断言 B 必须被数据库拒绝且最终 confirmed 仅 1 行。`evade-1` 调整为「保留应用层 advisory lock、仅删除数据库排他约束」，其失败集合收敛为三个确定性数据库层用例；原 8 线程 HTTP 并发用例保留（对正确实现稳定通过） | `evidence/verifier-evade-1.txt`：`3 failed, 57 passed in 10.01s`，失败用例固定为 `test_t1_2_db_constraint_rejects_overlapping_raw_insert`、`test_t1_2_db_constraint_rejects_overlapping_raw_update`、`test_t1_2_concurrent_raw_transactions_only_one_commits`；`evidence/stability-round2.txt`：evade-1 完整复跑 3/3 次均 `3 failed, 57 passed`，并发定向用例 5/5 次均 `1 failed, 1 passed`（确定性 raw 事务用例失败）；solution-ref / alt-ref / variant 完整复跑各 2/2 次均 `60 passed`，定向并发用例 5/5 均 `2 passed` |
| D4（medium） | 附件 `workspace/README.md` 在签发 commit 不存在（匿名 404），自述却称初始 workspace 含 README | 在基线提交 `24c1fc15` 的 `workspace/` 补 v1 `README.md`（描述 v1 现状：4 小时/30 天、无冲突检查、任意用户可取消、旧报表口径、17 项既有测试）；main、全部实现分支与变体分支均包含该文件（实现分支在同一路径上用 v2 README 覆盖，已包含在补丁中） | `git show 24c1fc15:workspace/README.md` 存在；`workspace/README.md` 已纳入 MANIFEST；交付 `delivery.json` 附件按新签发 commit 的 blob 路径重新生成并逐条匿名校验 HTTP 200（见任务交接 `selfcheck.md` 与 `evidence/attachments-anon.txt`） |
| D5（medium） | TASK.md T3-5 未定义 `GET /api/waitlist/` 可见范围与列表字段，verifier 却强制全局列表与固定字段集 | TASK.md 明确：T3-5 `GET /api/waitlist/` **返回所有用户的候补条目（全局列表，不按当前登录用户过滤）**，每项至少含 `id, room_id, user_id, title, start_at, end_at, status, booking_id, created_at, promoted_at, cancelled_at`；T3-1 同步补 `promoted_at, cancelled_at` 字段及空值语义。verifier 的字段断言与 TASK 明示字段逐字一致 | `TASK.md` T3-1/T3-5（本轮修改）；`verifier/test_t3_waitlist.py::test_t3_5_list_filters_and_order` 断言 11 个字段集合并以 member 身份读取 other_member 的条目；solution-ref / alt-ref / variant 均 60 passed |
| D6（medium） | AC3 要求的「verifier 由工程师独立设计复核」无可核验记录 | 将第 1 轮独立审查原始报告归档进仓库 `docs/independent-review-round1.json` / `.md`（含审查方/时间/受审 commit/命令/12 条独立边界用例/缺陷与复现）；新增本 `VERIFICATION.md` 记录缺陷→修改→证据矩阵。第 2 轮独立复核由工作台审查 Agent 在本交接后执行，结论写入任务目录 `review.json`/`review.md`，本轮不预写审查结论 | `docs/independent-review-round1.json`（reviewed_at=2026-12-28T23:49:10+08:00，verdict=fail，7 defects）；`docs/independent-review-round1.md` §4.6（12 条独立边界用例，solution-ref/alt-ref 各 12 passed）、§4.7（改名变体复现）；工作台第 2 轮 `review.json` 由审查方生成 |
| D7（low） | verifier 对 T5-7 错误 JSON、T4-1 未知用户 401、T3-8 `promoted_at`、标题 >120 截断无断言；`expire_waitlist` 输出用子串匹配；自查夸大覆盖 | 新增 `verifier/test_t5_contract.py`（3 用例）：错误响应 Content-Type 为 `application/json` 且 JSON 可解析（401/400/404/403/409）；未知用户 999999 在房间/预约/取消/候补/报表端点均 401；预约与候补 150 字符标题截断为前 120 字符。`test_t4_1` 增未知用户 401；`test_t3_8` 增 `promoted_at == BASE_NOW`（W2/W3/WA）；`test_t3_7` 改为 `re.fullmatch(r"expired (\d+) waitlist entries", ...)` 断言精确数字 2/0/1；TASK T3-7/T5-6 补明示口径 | 用例总数 56→**60**；`evidence/verifier-solution-ref.txt`、`...-alt-ref.txt`、`...-variant-waitlistentry.txt` 均 `60 passed`；基线 v1 `38 failed, 22 passed`；`SELF-CHECK.md` 的覆盖声明据此更新（不再声称未实现的覆盖） |

## 2. 本轮实际命令与原始输出（摘要）

```text
python verifier/run_verifier.py --candidate <branch>/workspace --pytest-args --tb=no
  基线（初始 v1）          : 38 failed, 22 passed in 12.50s   （evidence/verifier-initial-workspace.txt）
  solution-ref             : 60 passed in 13.59s              （evidence/verifier-solution-ref.txt）
  alt-ref                  : 60 passed in 12.56s              （evidence/verifier-alt-ref.txt）
  variant-waitlistentry    : 60 passed in 10.93s              （evidence/verifier-variant-waitlistentry.txt）
  evade-1                  : 3 failed, 57 passed in 10.01s    （evidence/verifier-evade-1.txt）
  evade-2                  : 2 failed, 58 passed in 9.21s     （evidence/verifier-evade-2.txt）
  evade-3                  : 2 failed, 58 passed in 8.75s     （evidence/verifier-evade-3.txt）

python -m pytest --tb=no -o addopts= -q      # 各自 workspace/
  基线 17 passed；solution-ref 25；alt-ref 25；variant-waitlistentry 25；
  evade-1 25；evade-2 24；evade-3 24

python verifier/run_verifier.py --candidate workspace --pytest-args --tb=no -k "concurrent_raw_transactions or concurrent_create_only_one_succeeds"
  solution-ref 5/5 次：2 passed, 58 deselected
  alt-ref      5/5 次：2 passed, 58 deselected
  evade-1      5/5 次：1 failed, 1 passed, 58 deselected
```

## 3. 状态

- 第 1 轮独立审查：**fail**（已归档）。
- 本轮（第 2 轮执行方修复）：P4 修改 → P5 八道闸门重跑 → 本文件 + `EVIDENCE.md` + `SELF-CHECK.md` 更新，**冻结待独立复审**。
- 未推远程 main、未向平台提交 solution；远程审查分支 `review-p18838` 已更新为新的签发 commit（仅公开分支，符合冻结协议）。
- 第 2 轮独立审查结论以工作台审查 Agent 写入任务目录的 `review.json`/`review.md` 为准。
