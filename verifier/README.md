# RoomKit verifier

独立判分套件，不依赖候选工程自带的测试。它按 TASK.md 的 T1–T5 条款做黑盒 HTTP 验证，
并额外做这些与实现内部命名无关的检查：

1. 绕过视图、用原始 SQL 向 `bookings_booking` 插入/更新重叠的 confirmed 预约，要求数据库层报错（T1-2）。
2. 用两个独立的 PostgreSQL 事务并发写入重叠区间（`psycopg` 直连，`threading.Event` 编排提交顺序），
   要求最多只有一个事务能提交（T1-2）；该用例对缺失数据库层保护的实现是确定性的。
3. 用多线程 HTTP 请求验证同一时段只有一条 201、其余 409，以及“取消 + 直接预约”并发时的不变量（T1-2、T3-10）。
4. 只通过公开 HTTP 行为断言候补状态（不导入候选新增的模型类），所以新增模型/表按 T5-1 自行命名也能通过。
5. 错误响应必须是可解析的 JSON（Content-Type 与解析结果都校验）、未知用户返回 401、
   超长标题按 120 字符截断、`expire_waitlist` 输出精确条数、转正记录 `promoted_at`。

## 运行

需要 PostgreSQL（默认连接参数与候选工程一致，来自环境变量 `BOOKROOM_DB_*`）。
判分数据库用户名需要能建库与安装 `btree_gist` 扩展（推荐用超级用户）。

```text
python verifier/run_verifier.py --candidate workspace
```

也可以直接对某个分支的 workspace 目录运行：

```text
python verifier/run_verifier.py --candidate <path-to-branch>/workspace
```

`run_verifier.py` 会为本次运行创建并销毁 `test_<BOOKROOM_VERIFY_DB_NAME>`（默认 `test_roomkit_verify`），
不会修改候选工程文件。退出码 0 表示全部通过。

## 文件

| 文件 | 用例数 | 覆盖 |
|---|---|---|
| `test_regression.py` | 6 | T5 既有端点、鉴权、列表过滤、基础校验、管理员取消 |
| `test_t1_conflict.py` | 11 | T1 冲突半开区间语义、数据库层约束（raw SQL 插入/更新）、双连接并发事务、8 线程 HTTP 并发创建 |
| `test_t2_rules.py` | 12 | T2 会员 2h/14 天/15 分钟、管理员豁免、时区处理 |
| `test_t2_cancel.py` | 8 | T2 取消 60 分钟边界、非所有者 403、重复取消幂等且不转正 |
| `test_t3_waitlist.py` | 13 | T3 候补加入/去重/取消/列表、`expire_waitlist` 输出与 30 分钟边界、FIFO 转正、`promoted_at`、过期边界、并发取消与直约 |
| `test_t4_report.py` | 7 | T4 报表权限（含未知用户 401）、窗口裁剪、计数口径、利用率 |
| `test_t5_contract.py` | 3 | T5-7 错误 JSON、T5-1/T5-6 未知用户 401 与标题 120 字符截断 |
| `helpers.py` / `conftest.py` | — | 固定时钟（`BOOKROOM_NOW`）、用户/房间夹具、HTTP 辅助函数 |

合计 **60** 用例。

## 时钟

所有涉及“当前时间”的条款都要求候选实现调用 `bookings.clock.now()`；
验证器通过 `BOOKROOM_NOW` 环境变量把时钟固定为 `2027-03-10T08:00:00Z`，
个别用例再用 `set_now` 推进到边界时刻，所以结果不依赖真实时钟。

## 与实现解耦

- 只导入 TASK T5-1 要求保留的既有模型 `User` / `Room` / `Booking`；不导入候选新增模型的类名。
- 候补状态一律通过 `GET /api/waitlist/` 的公开响应断言；数据库层检查使用 T5-1 固定保留的
  `bookings_booking` 表与既有列。
- 时序确定性：数据库并发的核心断言用两个直连事务 + 事件编排，不依赖线程调度运气。
