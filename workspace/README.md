# RoomKit v1 · 会议室预约系统（初始 workspace）

Django 5.1.15 + PostgreSQL 的会议室预约 JSON API。这是需求变更题的**初始代码（v1）**；
后续变更需求以同级上层的 `TASK.md` 为准，本文件只描述 v1 现状。

## 运行

依赖：Python 3.10+、PostgreSQL（依赖版本见 `requirements.txt`）。

```text
pip install -r requirements.txt
docker compose up -d db            # 或使用已有 PostgreSQL，设置 BOOKROOM_DB_* 环境变量
python manage.py migrate
python manage.py seed_demo
python -m pytest
python manage.py runserver 0.0.0.0:8000
```

连接参数（环境变量，默认值对应 docker-compose）：`BOOKROOM_DB_NAME=roomkit`、
`BOOKROOM_DB_USER=roomkit`、`BOOKROOM_DB_PASSWORD=roomkit_dev_pw`、`BOOKROOM_DB_HOST=127.0.0.1`、
`BOOKROOM_DB_PORT=5432`。

本机实测环境：Django 5.1.15 / psycopg 3.3.11 / pytest 9.2.0 / pytest-django 4.11.1 / PostgreSQL 17.6；
`python -m pytest` 结果 **17 passed**（v1 既有测试）。

## 现有功能（v1）

- 身份：请求头 `X-User-Id`（整数用户 id），缺失或用户不存在返回 401；`User.role` 为 `member` / `admin`。
- 时间：带时区的 ISO 8601，统一按 UTC 存储与比较；无时区信息视为非法。
- 所有“当前时间”判定通过 `bookings.clock.now()` 获取（测试可用环境变量 `BOOKROOM_NOW` 固定时钟）。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/rooms/` | 全部会议室（含停用），按 id 升序 |
| GET | `/api/bookings/` | 预约列表；支持 `room_id`、`status` 过滤；按 `start_at, id` 升序 |
| POST | `/api/bookings/` | 创建预约，body `{room_id, start_at, end_at, title}`，成功 201 |
| POST | `/api/bookings/<id>/cancel/` | 取消预约，成功 200 |
| GET | `/api/reports/utilization/?from=&to=` | 利用率报表 |

v1 规则（变更前）：

- 会员单次预约最长 4 小时、最多提前 30 天；
- 不检查会议室时间冲突；
- 任何已登录用户可随时取消任意预约；
- 利用率报表按 `start_at` 落在窗口内的预约条数统计（不区分状态，不裁剪时长）。

## 数据模型

- `User(id, name, role)`
- `Room(id, name, capacity, floor, active)`
- `Booking(id, room, user, title, start_at, end_at, status, source, created_at, cancelled_at, cancelled_by)`

迁移：`bookings/migrations/0001_initial.py`。演示数据：`python manage.py seed_demo`（虚构数据，幂等）。

## 测试

`bookings/tests/test_baseline.py`：17 条既有测试，覆盖 v1 的鉴权、房间列表、预约创建/校验/列表、
取消、管理员取消与旧报表口径。
