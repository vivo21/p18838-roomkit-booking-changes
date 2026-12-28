# RoomKit verifier

独立判分套件，不依赖候选工程自带的测试。它按 TASK.md 的 T1–T5 条款做黑盒 HTTP 验证，
并额外做两件事：

1. 绕过视图、用原始 SQL 向 `bookings_booking` 插入/更新重叠的 confirmed 预约，要求数据库层报错（T1-2）。
2. 用多线程并发请求验证“同一时段只能成功一条预约”与“取消 + 直接预约并发时只能留下一条 confirmed 预约”（T1-2、T3-10）。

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

| 文件 | 覆盖 |
|---|---|
| `test_regression.py` | T5 既有端点与稳定行为 |
| `test_t1_conflict.py` | T1 冲突半开区间语义、数据库层约束（raw SQL）、并发创建 |
| `test_t2_rules.py` | T2 会员 2h/14 天/15 分钟、管理员豁免、时区处理 |
| `test_t2_cancel.py` | T2 取消 60 分钟边界、非所有者 403、重复取消幂等且不转正 |
| `test_t3_waitlist.py` | T3 候补加入/去重/取消/列表、`expire_waitlist`、FIFO 转正、过期边界、并发取消与直约 |
| `test_t4_report.py` | T4 报表权限、窗口裁剪、计数口径、利用率 |
| `helpers.py` / `conftest.py` | 固定时钟（`BOOKROOM_NOW`）、用户/房间夹具、HTTP 辅助函数 |

## 时钟

所有涉及“当前时间”的条款都要求候选实现调用 `bookings.clock.now()`；
验证器通过 `BOOKROOM_NOW` 环境变量把时钟固定为 `2027-03-10T08:00:00Z`，
个别用例再用 `set_now` 推进到边界时刻，所以结果不依赖真实时钟。
