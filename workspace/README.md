# RoomKit v2 · 会议室预约系统（替代正确实现）

Django 5.1 + PostgreSQL 的会议室预约后端，已按变更单完成 T1–T5。这是同一题的**另一套正确实现**，
与参考解在内部机制上刻意不同：

- **冲突检测（T1）**：`bookings/models.py` 不变，`bookings/migrations/0002_waitlist.py` 用
  `period tstzrange GENERATED ALWAYS AS (tstzrange(start_at, end_at, '[)')) STORED` 生成列 +
  `EXCLUDE USING gist (room_id WITH =, period WITH &&) WHERE (status = 'confirmed')` 排他约束。
- **并发控制**：`bookings/booking_rules.py` 用 `Room.objects.select_for_update()` 行锁串行化同一会议室的
  创建、取消、候补加入与转正（参考解用 `pg_advisory_xact_lock`）。
- **候补队列（T3）**：`booking_rules.enqueue / revoke / withdraw / sweep / _advance_queue`，同一套 FIFO
  与 30 分钟过期边界；取消预约时同步转正。
- **利用率报表（T4）**：在 PostgreSQL 内用 `Greatest/Least` 标注交集区间、`Sum(interval)` 按房间聚合，
  而不是在 Python 里逐条累加。
- **兼容（T5）**：迁移从零可重放；既有端点、模型、表与列保持；时间判定统一走 `bookings.clock.now()`。

## 运行

```text
pip install -r requirements.txt
docker compose up -d db            # 或者使用已有 PostgreSQL，设置 BOOKROOM_DB_* 环境变量
python manage.py migrate
python manage.py seed_demo
python -m pytest
python manage.py runserver 0.0.0.0:8000
```

连接参数默认对应 docker-compose：`BOOKROOM_DB_NAME=roomkit`、`BOOKROOM_DB_USER=roomkit`、
`BOOKROOM_DB_PASSWORD=roomkit_dev_pw`、`BOOKROOM_DB_HOST=127.0.0.1`、`BOOKROOM_DB_PORT=5432`。
数据库用户需要能执行 `CREATE EXTENSION btree_gist`。

本替代实现实测：Django 5.1.15 / psycopg 3.3.11 / pytest 9.2.0 / pytest-django 4.11.1 / PostgreSQL 17.6，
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

`bookings/tests/test_baseline.py`（25 项中的 17 项回归/更新用例）与 `bookings/tests/test_changes.py`（8 项新规则用例）
均为黑盒 HTTP 风格，不依赖内部函数名，因此同一套测试在参考解与替代实现上都应通过。
