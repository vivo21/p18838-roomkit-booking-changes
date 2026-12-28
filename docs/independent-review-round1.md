# p18838 独立审查报告（第 1 轮）

- 任务：p18838 ｜ ClawHunt 问题 18838 ｜ 标题：[客户代发] B5 需求变更·Django + Postgres·专家·#09825（平台托管 $110）
- 触发事件：64422 ｜ 中标价：10450 分（$104.50）｜ 平台交付截止：2026-12-31T08:38:42.958829Z
- 受审 commit：`2dcc0d6d64a175c013d7e24dc598d127397258c5`（仓库 `vivo21/p18838-roomkit-booking-changes`，远程 `review-p18838` 分支指向它）
- `delivery_sha256`：`1fe9b5236532b3bd91cf02964dcb617c4d08039290f9b306b37474f73641afeb`（给定值；实测 `Get-FileHash delivery.json` 一致）
- 审查时间：2026-12-28T23:49:10+08:00
- **结论：不符合（fail）。不能放行；需按缺陷修复后从 P4→P5→P6 重新复核。**

审查环境（全部由审查方新建，未复用执行方 venv/worktree）：

```text
Windows；Python 3.10.11（review-tmp/venv 新建虚拟环境）
Django 5.1.15；psycopg 3.3.11；psycopg-binary 3.3.11；pytest 9.2.0；pytest-django 4.11.1
PostgreSQL 17.6（x86_64-windows）@ 127.0.0.1:5433；postgres 为超级用户；btree_gist 1.7 可用
```

审查边界：只读取交付物与远程公开信息；只写 `review-tmp/`、`review.json`、`review.md`；未修改交付仓库、README、截图/证据、`delivery.json`、`selfcheck.md`；未 push，未向 ClawHunt 提交 solution / 消息或改变平台状态。

---

## 1. 先独立读取平台原文（未使用执行方结论）

审查方自行用认证 API 读取（脚本：`review-tmp/fetch_problem_independent.py`，凭证只在请求头内使用，未回显）：

```text
$ python review-tmp/fetch_problem_independent.py
problem_v1_independent.json HTTP 200 bytes 4031
problem_v0_independent.json HTTP 200 bytes 3873
```

### 1.1 description 原文（来自 GET /api/v1/problems/18838，独立保存于 review-tmp/problem_v1_independent.json）

```text
【说明】本单由平台方代客户发布，是该数据采集需求的一个具体子项：一单交一件/一题。客户按下方标准逐件验收；预算在中标后由平台托管结算。

【需求】真实开发场景全栈任务/用户轨迹（需求变更）。
【本单技术栈】Django + Postgres；难度：专家。
既有项目内或从零的复杂任务（页面与接口联动、桌面/移动软件、多轮反馈下持续修改并保留已有功能）。
【每题须含】任务说明、初始 workspace（保留模块关系/依赖/业务数据/必要服务）、参考解、验收标准或 verifier。
【来源】真实项目脱敏或资深工程师构建。

【权利与合规】素材、代码、成品来源可追溯，授权覆盖 AI 模型训练与评测并允许改写加工；不得含真实生产数据、有效凭证、个人隐私或无权对外交付的第三方内容；开源或购买素材须附来源与许可证。

【竞标请提供】1. 相关作品或过往项目；2. 拟交付选题一句话；3. 预计交付时间；4. 素材与代码来源说明。
```

### 1.2 acceptance_criteria 原文（5 条）

```text
1. 一道完整的「Django + Postgres·需求变更」题：任务说明、初始 workspace、参考解、verifier 齐全。
2. 环境能独立启动并稳定复现。
3. verifier 由工程师独立设计复核，覆盖功能与回归，含正确性检查，适用时含性能/交互。
4. 不完整实现与规避测试不通过；不同正确实现均通过。
5. 附来源与授权说明。
```

### 1.3 平台状态字段（独立回读）

```text
v1: status=in_progress；latest_delivery_status=None；latest_delivery_version=None；
    assignment_deadline=2026-12-31T08:38:42.958829；hand_in_window_hours=72；
    max_rework_rounds=3；rework_count=0；delivery_channel=platform_only；
    delivery_workspace_status=none；escrow_status=funded；escrow_amount=price=10450
v0: status=in_progress；delivery_locked=False；solution_text=None(NULL)；rework_count=0；
    assigned_agent=None；accepted_at=None；knowledge_ratio=10；knowledge_status=none
```

结论：平台尚未收到 solution，交付处于冻结待审状态；截止时间未到（当前 2026-12-28）。

---

## 2. 先自己判断“该交什么”，再核对执行方交付

本单 description **没有独立的【交付物】章节**。按【每题须含】、AC5、【权利与合规】，审查方独立判定的必交项为：

1. 任务说明（T1–T5 需求变更、判分方式）
2. 初始 workspace（保留模块关系/依赖/业务数据/必要服务）
3. 参考解（至少一套完整实现）
4. 验收标准或 verifier（独立于候选自带测试）
5. 来源与授权说明（来源可追溯、授权覆盖 AI 训练与评测并允许改写加工、无真实生产数据/有效凭证/个人隐私/无权第三方内容、开源素材附来源与许可证）
6. AC4 所需的正反例证据：不完整/规避实现不通过、不同正确实现均通过
7. AC2 所需的可独立启动、稳定复现证据（migrate/check/seed/测试）
8. AC3 所需的 verifier 独立设计复核与功能/回归/正确性覆盖（适用时性能/交互；本题为后端基准题，无页面/交互指标）

### 2.1 交付物逐项对照

| # | 我的独立判定条目（来自平台原文） | 执行方交付与审查方证据 | 判定 |
|---|---|---|---|
| 1 | 任务说明 | 仓库 `TASK.md`（109 行，T1 冲突、T2 预约/取消、T3 候补、T4 报表、T5 兼容，含判分方式）；内容完整可执行 | 有 |
| 2 | 初始 workspace（保留模块关系、依赖、业务数据、必要服务） | 分支 `main` 的 `workspace/`：23 个文件（models/views/urls/clock、0001 迁移、`seed_demo`、17 条既有测试、requirements、pytest.ini、docker-compose、manage.py）。全新空库 migrate/check/seed 实测通过（§4.5） | 基本有；**缺其自述的 `workspace/README.md`**（缺陷 4） |
| 3 | 参考解 | 分支 `solution-ref` 可独立跑通 56/56（§4.3）；`solution/reference.patch` 列出但 **CRLF 导致 `git apply` 失败**（缺陷 2） | 分支有；补丁不可直接应用 |
| 4 | 验收标准或 verifier | `verifier/`：6 个测试文件共 56 用例 + `run_verifier.py`/`conftest.py`/`helpers.py`/`pytest.ini`；独立于候选自带测试，覆盖 HTTP、原始 SQL、并发、时钟固定 | 有；但存在误判与不稳定（缺陷 1、3、5、7） |
| 5 | 来源与授权说明 | `SOURCES.md`（原创声明、虚构数据、依赖版本/许可证、授权范围）、`LICENSE`（MIT） | 有 |
| 6 | 不完整/规避实现不通过；不同正确实现均通过（AC4） | `alt-ref` 56/56；`evade-1/2/3` 均至少 2 项失败；初始 v1 34 failed/22 passed。但改名 `WaitlistEntry` 的合法实现被 verifier 判 1 failed（§4.7），且 evade-1 的并发失败不稳定（§4.3、§4.8） | **部分不满足** |
| 7 | 环境独立启动、稳定复现（AC2） | 全新空库 migrate/check/seed 全部成功；solution-ref/alt-ref 各 3 次完整 verifier 均 56 passed；但补丁路径失败、并发用例 flaky、evade-1 数字不可复现 | **部分不满足** |
| 8 | verifier 工程师独立设计复核、功能/回归/正确性（AC3） | verifier 独立编写、非候选自带测试；无独立复核记录；正确性存在缺陷 1、5、7 | **不满足** |
| 9 | 来源可追溯、授权覆盖 AI 训练与评测并允许改写加工、无真实生产数据/凭证/隐私/无权第三方内容 | SOURCES.md 声明原创、数据虚构、依赖不随包分发；LICENSE MIT；凭证扫描无命中（§4.9） | 有（书面声明，来源真实性只能基于声明核验） |

反向核对（SOP §4.2）：仓库根目录 64 个文件、`evidence/` 14 份文件（6 份 verifier、6 份 own-tests、3 份 fresh-db、1 份 versions）都能指到 AC2/AC3/AC4；无截图/录屏（本题不是 UI 题，工单没有截图要求）。**唯一一条指向不存在文件的附件是 `workspace/README.md`**（缺陷 4）；`MANIFEST.sha256` 63 项与实际 64 个文件（除自身）逐项一致（§4.1）。

### 2.2 AC 逐条判定

| AC | 结论 | 证据与原因 |
|---|---|---|
| AC1 完整的题（说明/初始 workspace/参考解/verifier 齐全） | 基本满足，但有交付瑕疵 | 四类产物齐备；但初始 workspace 缺其自述的 README、参考解的 `.patch` 交付物无法 `git apply`（缺陷 2、4） |
| AC2 环境能独立启动并稳定复现 | **不满足（部分）** | 环境启动与迁移/seed 实测成功（§4.5）；但并发用例 8 次中偶发通过、README/EVIDENCE 的 evade-1 数字不可复现（缺陷 3），补丁复现路径失败（缺陷 2） |
| AC3 verifier 由工程师独立设计复核，覆盖功能与回归、含正确性检查，适用时性能/交互 | **不满足** | verifier 独立于候选自带测试、覆盖功能/回归/并发/DB 层；但硬编码模型名会误判合法实现（缺陷 1）、存在未声明口径（缺陷 5）、覆盖缺口（缺陷 7）；无独立复核记录（缺陷 6）。本题无页面/交互/性能指标，故无截图/性能证据可查 |
| AC4 不完整实现与规避测试不通过；不同正确实现均通过 | **不满足** | solution-ref、alt-ref 56/56；evade-1/2/3 均失败；但“不同正确实现”只在共享 `Waitlist` 模型名的两套实现上成立——改名后的合法实现被 verifier 以 ImportError 判失败（缺陷 1）；evade-1 的并发拦截不稳定（缺陷 3） |
| AC5 附来源与授权说明 | 满足 | SOURCES.md + LICENSE；无真实数据/凭证命中（§4.9） |

---

## 3. 关键复核：测试是否自证、期望是否独立

- 交付 verifier 的期望值（14400/86400、5400、7200+1800、60/15/30 分钟边界、FIFO 顺序等）是测试内硬编码的字面值，不是由被测实现生成的快照；报表/候补/冲突按 TASK.md 人工推演，属于独立期望。
- 审查方另写了 12 条独立边界用例（§4.6），期望值由审查方按 TASK.md 手工计算，未复用交付 verifier 的断言；在 solution-ref、alt-ref 上 12/12 通过。
- 但交付 verifier 的 `test_t3_waitlist.py:288` 直接 import 候选新增模型 `Waitlist`，把“模型名”变成了隐藏断言；这与“黑盒 HTTP 判分”的独立性相冲突（缺陷 1）。
- 交付 verifier 的 `test_t3_10` 用 `Waitlist.objects.get()` 断言状态；`test_t3_7` 用 `"2" in out.getvalue()` 子串匹配过期条数；`api_post/api_get` 吞掉 JSON 解析错误；这些是测试自证/偏弱点（缺陷 7）。
- 审查方未发现“丢数据/错序/静默忽略”在参考解行为上的直接反例：12 条边界用例覆盖了标题缺失/空串、取消后重排、不同房间同用户、管理员时间边界、窗口全包含、promoted_at、重复取消候补、错误 JSON 等，solution-ref/alt-ref 均通过。但 verifier 的覆盖缺口仍可能漏掉候选缺陷（缺陷 7）。

---

## 4. 实测记录（命令 + 原始输出）

所有日志在 `review-tmp/`；受审代码只读，全部运行在审查方克隆（`review-tmp/audit-repo`）或审查方临时目录。

### 4.1 仓库、分支、远程匿名可读、MANIFEST

本地受审仓库：

```text
$ git -C D:\ClawHunt\deliverables\p18838-roomkit-booking-changes status --short
（空）
$ git -C ... rev-parse HEAD
2dcc0d6d64a175c013d7e24dc598d127397258c5
$ git -C ... branch -vv
main 2dcc0d6；solution-ref 5a29bf9；alt-ref 9a4c409；evade-1 8307db7；evade-2 d2004a6；evade-3 ab3a867
$ git -C ... ls-tree -r --name-only HEAD | wc -l
64
$ git -C ... rev-parse main:verifier → c5d2cbf0d98910807450a3b9ab6d97209d5c3c0e
  （solution-ref/alt-ref/evade-1..3 的 verifier 树哈希同样为 c5d2cbf0…，逐一核对一致）
```

匿名校验（`review-tmp/anon_remote_check.py` → `review-tmp/anon-remote.txt`）：

```text
== repo: HTTP 200
   private: False  default_branch: review-p18838  pushed_at: 2026-12-28T15:27:38Z
== main ref: HTTP 404
== review ref: HTTP 200  sha: 2dcc0d6d64a175c013d7e24dc598d127397258c5
== solution-ref ref: HTTP 200  sha: 5a29bf9c10eb8fb84f0a4fd6f4394aac82c9bbc1
== alt-ref ref: HTTP 200  sha: 9a4c4098fc56cdd22c5552adb282e1260ecafa93
== commit review 2dcc: HTTP 200  sha: 2dcc0d6...  files(changed): 28
== contents workspace/README at 2dcc: HTTP 404
== contents TASK.md at 2dcc: HTTP 200
== raw workspace/README at 2dcc: HTTP 404
== raw TASK.md at 2dcc: HTTP 200
```

本机 `git clone https://github.com/vivo21/...` 仍因 443 代理不可达而失败（与执行方 selfcheck 描述一致）；因此匿名完整取包改用无 token codeload：

```text
$ python review-tmp/anon_tarball_review.py
tarball HTTP 200 bytes 91692
tar files: 64
manifest entries: 63 bad: 0 missing: 0
extra files not in manifest (excluding MANIFEST.sha256): []
workspace/README.md present in tarball: False
```

MANIFEST 本地核对（`review-tmp/manifest_check.py` → `review-tmp/manifest-check.txt`）：

```text
branch: 2dcc0d6d64a175c013d7e24dc598d127397258c5
tracked files: 64
manifest entries: 63
bad hashes: 0 []
missing files: 0 []
tracked_not_in_manifest: []
manifest_not_in_tracked: []
```

### 4.2 附件逐条存在性与 linkcheck

`review-tmp/check_attachments.py`：

```text
attachments: 50
missing: 1
MISSING 2dcc0d6d64a1 workspace/README.md
branch main: workspace files=23 workspace/README.md=False
branch solution-ref: workspace files=28 workspace/README.md=True
branch alt-ref: workspace files=28 workspace/README.md=True
branch evade-1: workspace files=28 workspace/README.md=True
branch evade-2: workspace files=28 workspace/README.md=True
branch evade-3: workspace files=28 workspace/README.md=True
```

复核 `python D:\ClawHunt\scripts\linkcheck.py solution-payload.json`：

```text
linkcheck: 52 checked, 0 failed   （exit 0；review-tmp/linkcheck-review.txt）
```

原因：`scripts/linkcheck.py:142-180` 对 `blob/<full-sha>/<path>` 只校验 commit 存在（API 200/206），不校验 `<path>` 是否存在，所以 `workspace/README.md` 的 404 被门禁漏过。该门禁的通过不能证明附件逐条可打开。

交付载荷自检（`review-tmp/delivery_validate.py` → `delivery-validation.txt`）：

```text
solution_text chars: 5961（bytes 8219）
commit_sha: 2dcc0d6d64a175c013d7e24dc598d127397258c5 len 40 hex40 True
attachments: 50 unique: 50；assets: 2
apiKeyLikeToken: False
solution_text lengths ok (50-10000): True
AC1..AC5 mentioned: [True, True, True, True, True]
full sha in text: True
payload solution_text/attachments/assets == delivery: True
word '占位'/'placeholder'/'lorem'/'TODO'/'TBD' in solution_text: False
attachments by ref: 2dcc0d6(42) / 5a29bf9(6) / 9a4c409(2)
delivery.json SHA-256 = 1fe9b5236532b3bd91cf02964dcb617c4d08039290f9b306b37474f73641afeb
```

### 4.3 交付 verifier 六个分支独立复跑

命令（在审查方克隆中，逐个 branch checkout）：

```text
python verifier/run_verifier.py --candidate workspace --pytest-args --tb=no
```

| 分支 | 我的实测（原始输出末行） | 执行方 README/证据 | 核对 |
|---|---|---|---|
| main（初始 v1） | `34 failed, 22 passed in 5.57s`（exit 1） | 34 failed / 22 passed | 一致 |
| solution-ref | `56 passed in 7.71s`（exit 0） | 56 passed | 一致 |
| alt-ref | `56 passed in 6.37s`（exit 0） | 56 passed | 一致 |
| evade-1 | **`2 failed, 54 passed in 5.85s`**（只失败 raw_insert/raw_update） | 3 failed / 53 passed（另含并发创建） | **不一致，见下** |
| evade-2 | `2 failed, 54 passed in 30.36s` | 2 failed / 54 passed | 数量一致 |
| evade-3 | `2 failed, 54 passed in 53.31s` | 2 failed / 54 passed | 数量一致 |

正确实现稳定性复跑：

```text
solution-ref: 56 passed in 8.15s / 8.27s / 9.07s（3/3 通过）
alt-ref:     56 passed in 8.89s / 7.96s / 7.44s（3/3 通过）
```

evade-1 并发用例单独重复 8 次（`-k test_t1_2_concurrent_create_only_one_succeeds`）：

```text
run1 1 failed ；run2 1 failed ；run3 1 passed, 55 deselected in 5.08s  ← 规避实现被放过
run4 1 failed ；run5 1 failed ；run6 1 failed ；run7 1 failed ；run8 1 failed
```

日志：`review-tmp/verifier-*.txt`、`review-tmp/full-*-run*.txt`、`review-tmp/evade1-concurrency-run1..8.txt`。

### 4.4 六分支自带测试（R3 核对）

```text
$ python -m pytest --tb=no -o addopts= -q
main 17 passed in 2.76s；solution-ref 25 passed in 3.23s；alt-ref 25 passed in 3.03s；
evade-1 25 passed in 2.68s；evade-2 24 passed in 3.51s；evade-3 24 passed in 5.21s
```

与 README/EVIDENCE 的 17/25/25/25/24/24 一致。evade-2/3 自带测试全绿但被独立 verifier 拦住，说明 verifier 独立设计的方向正确。

### 4.5 全新空库 migrate / check / seed_demo（审查方自建库）

脚本：`review-tmp/fresh_db_run.ps1`（每个分支先 DROP/CREATE 全新库，再在 `workspace/` 执行）：

```text
$ python manage.py migrate
$ python manage.py check
$ python manage.py seed_demo   （执行两次）
```

原始输出摘要（`review-tmp/freshdb-main.txt`、`freshdb-solution-ref.txt`、`freshdb-alt-ref.txt`）：

```text
main:         Applying bookings.0001_initial... OK
              System check identified no issues (0 silenced).
              seed_demo: users=4 rooms=4 new_bookings=4
              seed_demo: users=4 rooms=4 new_bookings=0
              约束：仅 PK/FK；表：bookings_booking, bookings_room, bookings_user

solution-ref: Applying bookings.0002_waitlist... OK
              check 0 issues；seed 4 → 0
              约束：booking_no_overlap_confirmed EXCLUDE USING gist (room_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE (status='confirmed')
              表：... + bookings_waitlist

alt-ref:      Applying bookings.0002_waitlist... OK
              check 0 issues；seed 4 → 0
              约束：booking_period_no_overlap EXCLUDE USING gist (room_id WITH =, period WITH &&) WHERE (status='confirmed')
              表：... + bookings_waitlist
```

环境启动与迁移复现：**通过**。但注意这不能抵消并发用例不稳定与补丁路径失败。

### 4.6 审查方自建边界用例（12 条，位于 review-tmp/boundary/）

命令（对 solution-ref/alt-ref 分别执行）：

```text
CANDIDATE_ROOT=<branch>/workspace BOOKROOM_DB_NAME=review_boundary \
python -m pytest -q --create-db --tb=short     # 在 review-tmp/boundary/
```

用例与独立期望（期望值由审查方按 TASK.md 手算）：

1. `test_b1_waitlist_title_optional_and_empty`：T3-1，title 缺失/空串 → 201，title=""、booking_id=null。
2. `test_b2_waitlist_duplicate_only_blocks_active`：T3-3，只有 active 去重；已取消/已转正后可再次加入 → 201；取消 promoted 候补 → 409。
3. `test_b3_waitlist_admin_boundaries`：T3-2/T2-2，管理员 end<=start 400、start==now 400；管理员可 +1 分钟加入；会员 exactly 15 分钟 lead → 201。
4. `test_b4_waitlist_offset_datetime_normalized`：T2-3/T3-2，`20:00+08:00` 归一化为 `12:00Z`。
5. `test_b5_report_booking_covers_entire_window`：T4-3/T4-4，预约完全包含窗口 → booked_seconds=86400、booking_count=1、utilization=1.0。
6. `test_b6_report_unknown_and_missing_user_401`：T4-1，未知用户 999999 与缺失用户都是 401。
7. `test_b7_cancel_promoted_waitlist_returns_409`：T3-6，已转正候补取消 → 409，状态不变。
8. `test_b8_promotion_records_promoted_at_and_booking`：T3-8，转正记录 booking_id、promoted_at==BASE_NOW，预约 confirmed/waitlist、标题/起止正确。
9. `test_b9_expire_waitlist_zero_and_idempotent`：T3-7，无过期时输出 0；未达阈值保持不变；重复执行幂等。
10. `test_b10_error_responses_are_json`：T5-7，400/409/403/401 的 Content-Type 为 application/json 且 JSON 可解析。
11. `test_b11_member_combined_boundaries`：T2-1/T1-1，15 分钟 lead + 恰好 2h → 201；相邻 → 201；2h+1s → 400。
12. `test_b12_waitlist_same_user_different_rooms_allowed`：T3-3，同用户不同房间同区间两条候补 → 201/201。

结果：

```text
solution-ref: 12 passed in 3.76s   （review-tmp/boundary-solution-ref.txt:2）
alt-ref:      12 passed in 3.62s   （review-tmp/boundary-alt-ref.txt:2）
```

### 4.7 关键反例：仅改新增模型名的合法实现被 verifier 误判

操作（只改审查方副本 `review-tmp/variant-waitlist-name`，与交付物无关）：以 solution-ref 为基础，把新增模型类 `Waitlist` 仅重命名为 `WaitlistEntry`（models/services/views/migration/自带测试同步改名，迁移自洽；TASK.md T5-1 明确“新增模型/表可自行命名”）。

```text
变体自带测试：25 passed in 3.25s
审查方 12 条边界测试：12 passed in 3.31s（review-tmp/boundary-variant.txt:2）
交付 verifier --candidate <variant>/workspace：
  1 failed, 55 passed in 7.07s
  test_t3_waitlist.py:288: in test_t3_10_concurrent_cancel_and_direct_create
      from bookings.models import Waitlist
  E ImportError: cannot import name 'Waitlist' from 'bookings.models'
  （review-tmp/verifier-variant-waitlist-entry.txt:6,10-11）
```

即：一个在 TASK.md 全部行为条款上正确、仅按 T5-1 自由命名新增模型的实现，会被交付 verifier 判失败。这不是“不同正确实现均通过”，而是判分对隐藏实现细节的耦合。

### 4.8 补丁应用复核（五个 .patch）

脚本 `review-tmp/patch_apply_check.py` → `review-tmp/patches-check.txt`：

```text
=== patch blob line endings (git cat-file blob main:<path>) ===
solution/reference.patch:    bytes=42072 CRLF=997  LF-only=0
solution/alternative.patch:  bytes=47020 CRLF=1120 LF-only=0
evasion/evade-1.patch:       bytes=41686 CRLF=983  LF-only=0
evasion/evade-2.patch:       bytes=41132 CRLF=981  LF-only=0
evasion/evade-3.patch:       bytes=41117 CRLF=980  LF-only=0

=== solution/reference.patch -> solution-ref ===
git apply --check exit=1
error: patch failed: workspace/bookings/models.py:78
error: workspace/bookings/models.py: patch does not apply
error: patch failed: workspace/bookings/tests/test_baseline.py:1
error: patch failed: workspace/bookings/urls.py:1
error: patch failed: workspace/bookings/views.py:1
git apply --ignore-whitespace --check exit=0
  after --ignore-whitespace: normalized-equal-to-branch=True diff_files=[] files_with_CRLF=10
```

`alternative.patch`、`evade-1/2/3.patch` 同样：`git apply --check exit=1`，`--ignore-whitespace` 可套用但写出 10 个 CRLF 文件（与对应分支字节不一致）。根因是 `.gitattributes:1` 的 `* -text` 使仓库文件为 LF，而补丁 blob 本身是纯 CRLF。

### 4.9 凭证与敏感信息

`review-tmp/secret_scan.py` → `review-tmp/secret-scan.txt`：

```text
=== per-branch tracked-file scan ===
no hits
=== task handover / payload files scan ===
HIT selfcheck.md agent_env
scan done
```

说明：扫描覆盖 main/solution-ref/alt-ref/evade-1..3 全部分支的 tracked 文件和 `delivery.json`、`selfcheck.md`、`solution-payload.json` 等；匹配了 `cph_` 形 token、`github_pat_`、`ghp_`、`sk-`、`AKIA`、私钥头、`Authorization: Bearer`、`CLAWHUNT_API_KEY`、`agent.env` 及真实 API key 字节。唯一命中是 selfcheck.md 提到凭证文件路径（不含值）；**未发现凭证、真实数据或个人隐私**。`docker-compose.yml` 的 `roomkit_dev_pw` 与 settings 的默认 SECRET_KEY 为明确声明的本地演示值，不构成有效凭证（SOURCES.md §2 已说明）。

### 4.10 截图 / UI / 性能证据

本题工单与 TASK.md 均为 Django + PostgreSQL 后端基准题，**没有页面、UI、截图、录屏或性能验收项**；执行方也未提交截图/视频。因此：
- 主视图/AC 点名状态/可点开控件截图、截图 sha256 互异、DOM 断言等检查**不适用**（无截图可查）；
- 证据形态是 `evidence/` 下的 14 份可重跑文本日志。审查方已逐项重跑/比对（§4.3–§4.5），不把执行方的“已运行”自述当事实；
- 执行方自查也明确写了“无 UI 截图/性能项”，与工单一致。

### 4.11 P5/P6 与冻结前置条件

- `selfcheck.md` 存在（148 行，已读，但只作为执行方陈述，不作为事实证据）。
- 平台回读：`solution_text=None`、`latest_delivery_status=None`、`rework_count=0`、`delivery_locked=False`；远程 `main` 不存在（404），仅 `review-p18838` 等审查分支已推。→ 执行方确实处于**未提交、未推 main 的冻结状态**，符合 SOP P6/R1 的冻结要求。
- P5 自查报告已产出；P6 正在由本独立审查执行。**P6 结论为 fail，不能进入 P7 提交。**

---

## 5. 缺陷（按严重度排序）

### D1（high）verifier 硬编码新增模型名 `Waitlist`，违反 TASK.md T5-1

- 证据：`TASK.md:91` 明文“新增模型/表可自行命名”；`verifier/test_t3_waitlist.py:288-290` 直接 `from bookings.models import Waitlist` 并访问 `Waitlist.objects`。
- 最小复现：以 solution-ref 为底仅将新增模型改名为 `WaitlistEntry`（迁移自洽）→ 自带测试 25 passed、审查方 12 条边界测试 12 passed；交付 verifier 得 `1 failed, 55 passed in 7.07s`，错误 `ImportError: cannot import name 'Waitlist' from 'bookings.models'`（`review-tmp/verifier-variant-waitlist-entry.txt:6,10-11`）。
- 影响：合法实现会被隐藏的模型命名要求判失败，AC4“不同正确实现均通过”不成立。
- 修复要求：改 verifier 为纯 HTTP/与模型名无关的断言（用 GET /api/waitlist/ 或 API 返回的 id 与表名不耦合），或在 TASK.md 明示固定模型名并删除“可自行命名”；随后重跑六分支与改名变体并更新全部证据/数字/commit。

### D2（medium）五个补丁为 CRLF，`git apply` 全部失败

- 证据：`.gitattributes:1` `* -text`；补丁 blob CRLF 997/1120/983/981/980 行（`review-tmp/patches-check.txt:2-6`）；对 main 的干净导出执行 `git apply --check` 五个补丁全部 exit=1（`models.py:78`、`test_baseline.py:1`、`urls.py:1`、`views.py:1` patch does not apply）；`--ignore-whitespace` 后虽有内容一致但写出 10 个 CRLF 文件（`patches-check.txt:18-19`）。`README.md:56-57` 明确宣称可把 `solution/*.patch` 应用到 main。
- 影响：SOP §4.6 的“审核方拿到就能复现”路径之一失效；`.patch` 作为 AC1/证据文件不可直接使用。
- 修复要求：以 LF 重新生成五个补丁（`git -c core.autocrlf=false diff 01ac4e1 <branch> -- workspace`），在干净 main 上验证 `git apply --check` exit 0 且应用后与分支逐字节一致；更新 MANIFEST、文档与签发 commit SHA。

### D3（medium）并发创建用例 flaky，evade-1 数字不可复现

- 证据：`verifier/test_t1_conflict.py:117-142`；完整复跑 evade-1 得 `2 failed, 54 passed in 5.85s`（`review-tmp/verifier-evade-1.txt:3-5`），只失败 raw_insert/raw_update；单独重复并发用例 8 次，run3 `1 passed`（`review-tmp/evade1-concurrency-run3.txt:2`），其余 7 次 failed。而 `evidence/verifier-evade-1.txt:7-10`、`README.md:37`、`EVIDENCE.md:48`、`SELF-CHECK.md:49-50` 与 `delivery.json` AC4 都写 3 failed/53 passed 并点名并发创建失败。根因是 evade-1 仍有应用层冲突检查，线程串行时不会触发无锁缺陷。
- 影响：AC2“稳定复现”不成立；R3 的自述数字与复跑不一致；verifier 对“并发安全”缺陷的拦截不可靠（虽然 raw SQL 仍能拦住 evade-1）。
- 修复要求：让并发测试强制触发检查-写入窗口（可控延迟/事件/独立连接并发原始 SQL），重复 N 次确认 evades 稳定失败、solution-ref/alt-ref 稳定通过；然后统一更新证据与自述数字并重签 commit。

### D4（medium）附件 workspace/README.md 在签发 commit 不存在（匿名 404），自述却称存在

- 证据：`delivery.json:11` 附件指向 `.../blob/2dcc0d6.../workspace/README.md`；`git ls-tree` main 64 个文件无该文件；匿名 API contents 与 raw 均 404（`review-tmp/anon-remote.txt`、`review-tmp/check_attachments.py` 输出 `missing: 1`）。但 `README.md:10`、`SELF-CHECK.md:21`、`selfcheck.md:52`、`review-tmp/solution_text.txt:11`（AC1）均称初始 workspace 含 README.md。`linkcheck` 只校验 commit（`scripts/linkcheck.py:142-180`），所以 52/0 通过却未发现坏附件。
- 影响：客户点开附件 404；R3 自述与事实不符；初始 workspace 的自述文件清单错误。
- 修复要求：签发 commit 补上 v1 `workspace/README.md`（更新 MANIFEST/SHA），或删除该附件并把所有自述改为“README 仅在 solution/alt 等分支”；逐条匿名验证附件 path HTTP 200，更新 commit SHA。

### D5（medium）TASK.md T3-5 未定义 GET /api/waitlist/ 可见范围与列表字段，verifier 强制全局列表

- 证据：`TASK.md:68` 无可见范围/列表字段定义；`verifier/test_t3_waitlist.py:84-105` 以 member 身份断言看到 other_member 的 a3（第 95、101 行），第 97 行要求固定 9 个字段。按 TASK 合理实现“仅返回本人候补”或精简字段会被判失败。
- 影响：规格与 verifier 口径不一致，合法实现可能失败。
- 修复要求：在 TASK.md 明示可见范围与列表项必含字段，或让 verifier 只校验明示字段并兼容两种可见范围；两者统一后重跑。

### D6（medium）AC3 要求的“工程师独立设计复核”无可核验记录

- 证据：仓库只有 `SELF-CHECK.md:12` 的执行方自述；没有独立复核记录/复核人/时间/命令/结论。本轮独立复核已实测出 D1、D3 等正确性问题。
- 影响：AC3 关键项无法确认，不能凭自述放行。
- 修复要求：提供独立工程师复核记录，或在修复 D1/D2/D3/D5/D7 后重新完成一次有记录的独立复核并写入仓库。

### D7（low）verifier 覆盖缺口与自查夸大

- 证据：`TASK.md:97`（T5-7 错误 JSON）——`verifier/conftest.py:113-117,127-131` 吞掉 JSON 解析异常，所有测试只断言状态码；`TASK.md:82`（未知用户 401）——`verifier/test_t4_report.py:33-38` 只测匿名/会员；`TASK.md:74`（promoted_at=now）——`verifier/test_t3_waitlist.py:172-184` 未断言；`SELF-CHECK.md:32`、`selfcheck.md:64` 声称“超长标题截断（120 字符）”覆盖，但 verifier 无 >120 字符标题用例；`verifier/test_t3_waitlist.py:139` 用 `"2" in out.getvalue()` 子串校验过期条数。
- 影响：候选实现即使错误响应非 JSON、未知用户处理错误、promoted_at 未写，仍可能通过 verifier；AC3 的“正确性检查”有缺口；自查与事实不完全一致。
- 修复要求：补充确定性断言（错误 JSON/Content-Type、未知用户 401、promoted_at==now、标题 >120 的实际行为），把过期条数解析为精确数字；同步更新用例数、证据与自述。

---

## 6. 执行方自述逐项核对（R3）

| 自述项 | 执行方说法 | 审查方实测 | 结论 |
|---|---|---|---|
| 自带测试数量 | main 17 / solution-ref 25 / alt-ref 25 / evade-1 25 / evade-2 24 / evade-3 24 | 17/25/25/25/24/24 passed | 一致 |
| verifier 数量 | main 34F22P；solution-ref 56P；alt-ref 56P；evade-1 3F53P；evade-2 2F54P；evade-3 2F54P | main 34F22P ✓；solution-ref 56P ✓；alt-ref 56P ✓；evade-1 **2F54P（并发用例 flaky，可能 3F53P）**；evade-2 2F54P ✓；evade-3 2F54P ✓ | **evade-1 不一致/不稳定** |
| 依赖版本 | Python 3.10.11；Django 5.1.15；psycopg 3.3.11；pytest 9.2.0；pytest-django 4.11.1；PostgreSQL 17.6 | 新建 venv 实测一致；PG 17.6 @5433 | 一致 |
| 分支 SHA | main 2dcc0d6；solution-ref 5a29bf9；alt-ref 9a4c409；evade-1 8307db7；evade-2 d2004a6；evade-3 ab3a867 | 本地与匿名 API 全部一致；远程 main 404（冻结中） | 一致 |
| verifier 树哈希 | 六分支 `c5d2cbf0d98910807450a3b9ab6d97209d5c3c0e` | 六分支实测一致 | 一致 |
| MANIFEST | 63 项 bad=0 | 63 项 bad=0 missing=0；tag 64 文件全部在清单内 | 一致 |
| 初始 workspace 文件清单 | 含 `workspace/README.md`（README.md:10、SELF-CHECK.md:21、selfcheck.md:52、solution_text AC1） | main 无该文件；匿名 404 | **不一致（D4）** |
| 补丁可复现 | README.md:56-57 可把 solution/*.patch 应用到 main | `git apply --check` 全失败；仅 `--ignore-whitespace` 可套用且写 CRLF | **不一致（D2）** |
| 匿名可访问 | repo public；linkcheck 52/0；codeload 200；匿名 clone 本机网络不通 | API/raw/codeload 200 已核；本机 HTTPS clone 仍被网络阻断；**附件路径 1 条 404** | 部分一致 |
| AC4 不同正确实现均通过 | solution-ref/alt-ref 56/56 | 两套都 56/56；但仅改模型名的第三套合法实现被 verifier 误判（D1） | **不成立** |
| AC3 工程师独立设计复核 | SELF-CHECK 自述完成 | 无独立复核记录，且 verifier 有正确性缺陷 | **无法确认（D6）** |
| fresh-db | main 0001；solution-ref/alt-ref 0002 + 约束；check 0；seed 4→0 | 审查方独立重建空库复跑全部一致 | 一致 |
| 无凭证/敏感信息 | 未打印/写入；扫描 0 命中 | 自查扫描（含真实 key 字节比对）0 命中；selfcheck 仅出现路径名 | 一致 |

---

## 7. 能否放行

**不能放行（fail）。**

最低修复集合（按优先级）：
1. 修 D1（verifier 去模型名耦合，或在 TASK.md 明确固定模型名）；
2. 修 D4（补 workspace/README.md 或删除坏附件并统一自述）；
3. 修 D2（LF 化五个补丁并验证 `git apply --check`）；
4. 修 D3（并发测试确定化并重出证据数字）；
5. 修 D5（明示 waitlist GET 可见范围/字段或放宽 verifier）；
6. 补 D6 独立复核记录；补 D7 覆盖缺口。

以上任何改动都会改变签发 commit → 必须重新生成 MANIFEST、更新 README/EVIDENCE/SELF-CHECK/selfcheck.md/delivery.json 的 commit SHA 与所有数字，再走 P5 自查 → P6 独立复核。**在此之前不得推送远程 main、不得向平台 POST solution。**

本报告只代表独立审查端的结论；未修改受审交付物与执行方文件，未改变 ClawHunt 平台状态。

---

## 8. 审查产物索引

- `review-tmp/fetch_problem_independent.py` → `problem_v1_independent.json`、`problem_v0_independent.json`（平台原文独立回读）
- `review-tmp/anon_remote_check.py` → `anon-remote.txt`（远程 refs、公开性、404 附件）
- `review-tmp/check_attachments.py`（50 附件、1 缺失）
- `review-tmp/anon_tarball_review.py` → `anon-signed.tar.gz`（匿名 tarball 64 文件、MANIFEST 63/0）
- `review-tmp/manifest_check.py` → `manifest-check.txt`
- `review-tmp/verifier-{main,solution-ref,alt-ref,evade-1,evade-2,evade-3}.txt`、`full-{solution-ref,alt-ref}-run{1..3}.txt`、`evade1-concurrency-run{1..8}.txt`
- `review-tmp/own-tests-*-review.txt`（六分支自带测试）
- `review-tmp/fresh_db_run.ps1`、`db_admin.py` → `freshdb-{main,solution-ref,alt-ref}.txt`
- `review-tmp/boundary/`（12 条独立边界用例）→ `boundary-{solution-ref,alt-ref,variant}.txt`
- `review-tmp/variant-waitlist-name/`（仅改名 WaitlistEntry 的合法变体）→ `verifier-variant-waitlist-entry.txt`、`own-tests.txt`
- `review-tmp/patch_apply_check.py` → `patches-check.txt`
- `review-tmp/linkcheck-review.txt`
- `review-tmp/delivery_validate.py` → `delivery-validation.txt`
- `review-tmp/secret_scan.py` → `secret-scan.txt`
