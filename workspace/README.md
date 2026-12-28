# RoomKit v2 · 会议室预约系统（参考解变体：新增模型改名为 WaitlistEntry）

> 本分支与 `solution-ref` 行为完全相同，仅把新增模型/表从 `Waitlist`/`bookings_waitlist` 改名为
> `WaitlistEntry`/`bookings_waitlistentry`，用于验证 verifier 不依赖候选新增模型的命名（TASK T5-1）。

Django 5.1 + PostgreSQL 的会议室预约后端，已按变更单完成 T1–T5：

- **冲突检测（T1）**：同一会议室 `confirmed` 预约半开区间不重叠；数据库层用 `btree_gist` 排他约束兜底；同一会议室的写操作以 `pg_advisory_xact_lock` 串行化。
- **规则收紧（T2）**：会员 2 小时 / 14 天 / 15 分钟边界，管理员豁免；取消 60 分钟边界、非所有者 403、管理员可强制取消、重复取消幂等且不转正。
- **候补队列（T3）**：加入/去重/取消/列表、`expire_waitlist` 管理命令（30 分钟边界）、取消预约时同步 FIFO 转正（队头不阻塞后面、过期跳过、转正预约 `source=waitlist`）。
- **利用率报表（T4）**：仅管理员可读；仅 active 房间；按 `confirmed` 与 `[from,to)` 的交集秒数、条数统计。
- **兼容（T5）**：迁移 `0001_initial` + `0002_waitlist`（含排他约束）；既有端点与 `User/Room/Booking` 表和列保持不变；所有时间判定走 `bookings.clock.now()`。

相对 v1 的修改文件：

- `bookings/models.py`（新增 `WaitlistEntry`）
- `bookings/services.py`（新增业务规则与并发控制）
- `bookings/views.py`、`bookings/urls.py`（新增候补端点、报表口径/权限）
- `bookings/migrations/0002_waitlist.py`（新增 `WaitlistEntry` + `booking_no_overlap_confirmed` 排他约束）
- `bookings/management/commands/expire_waitlist.py`（新增命令）
- `bookings/tests/test_baseline.py`（旧规则用例更新为新期望）、`bookings/tests/test_changes.py`（新增）

## 运行

依赖：Python 3.10+、PostgreSQL（需要 `btree_gist` 扩展，迁移会自动 `CREATE EXTENSION`），依赖版本见 `requirements.txt`。

```text
pip install -r requirements.txt
docker compose up -d db            # 或者使用已有 PostgreSQL，设置 BOOKROOM_DB_* 环境变量
python manage.py migrate
python manage.py seed_demo
python -m pytest
python manage.py runserver 0.0.0.0:8000
```

连接参数（环境变量，默认值对应 docker-compose）：`BOOKROOM_DB_NAME=roomkit`、`BOOKROOM_DB_USER=roomkit`、`BOOKROOM_DB_PASSWORD=roomkit_dev_pw`、`BOOKROOM_DB_HOST=127.0.0.1`、`BOOKROOM_DB_PORT=5432`。

本参考解在本机实测：Django 5.1.15 / psycopg 3.3.11 / pytest 9.2.0 / pytest-django 4.11.1 / PostgreSQL 17.6，
`python -m pytest` 结果 **25 passed**。

## API

身份用请求头 `X-User-Id`。时间均为带时区的 ISO 8601。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/rooms/` | 全部会议室，按 id 升序 |
| GET | `/api/bookings/` | 预约列表，`room_id` / `status` 过滤 |
| POST | `/api/bookings/` | 创建预约（T1/T2 规则） |
| POST | `/api/bookings/<id>/cancel/` | 取消（T2-5..T2-8） |
| GET | `/api/waitlist/` | 候补列表，`room_id` / `status` 过滤，按 `created_at, id` 升序 |
| POST | `/api/waitlist/` | 加入候补（T3-1..T3-4） |
| POST | `/api/waitlist/<id>/cancel/` | 取消候补（T3-6） |
| GET | `/api/reports/utilization/?from=&to=` | 利用率报表（仅管理员，T4） |

## 测试

- `bookings/tests/test_baseline.py`：原 v1 回归用例（与旧规则绑定的 5 个用例已按最终口径更新）。
- `bookings/tests/test_changes.py`：新增规则的针对性用例（2 小时边界、管理员豁免、冲突/相邻、60 分钟取消边界、候补去重/取消、FIFO 转正、过期命令、报表权限与交集秒数）。
