# RoomKit 会议室预约系统 · 需求变更任务（Django + PostgreSQL）

> 难度：专家　｜　形态：既有项目内的需求变更　｜　本题包包含：任务说明（本文件）、初始 workspace（`workspace/`，即 git 分支 `main`）、参考解（分支 `solution-ref`）、另一套正确实现（分支 `alt-ref`）、规避/不完整实现（分支 `evade-1..3` 与 `evasion/*.patch`）、独立 verifier（`verifier/`）。

## 1. 你的工作区

`workspace/` 是 RoomKit v1 的完整可运行工程（Django 5.1 + PostgreSQL）。请**只修改 `workspace/` 下的文件**；`verifier/` 不在你的工作区内，判分使用客户侧的独立副本。

环境：

- Python 3.10+；依赖见 `workspace/requirements.txt`（Django 5.1.15、psycopg 3.3.11、pytest 9.2.0、pytest-django 4.11.1）。
- 数据库必须是 PostgreSQL。可用 `workspace/docker-compose.yml` 起一个本地库（`roomkit / roomkit_dev_pw / roomkit @127.0.0.1:5432`），或把连接参数写进环境变量：
  `BOOKROOM_DB_NAME`、`BOOKROOM_DB_USER`、`BOOKROOM_DB_PASSWORD`、`BOOKROOM_DB_HOST`、`BOOKROOM_DB_PORT`。
- 安装依赖后在 `workspace/` 内执行：迁移 `python manage.py migrate`、写演示数据 `python manage.py seed_demo`、跑既有测试 `python -m pytest`、起服务 `python manage.py runserver 0.0.0.0:8000`。

## 2. 现状（v1，即初始 workspace 的行为）

已上线功能：

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/rooms/` | 列出全部会议室（含停用），按 id 升序 |
| GET | `/api/bookings/` | 列出预约；支持 `room_id`、`status` 过滤；按 `start_at, id` 升序 |
| POST | `/api/bookings/` | 创建预约，body `{room_id, start_at, end_at, title}`，成功 201 |
| POST | `/api/bookings/<id>/cancel/` | 取消预约，成功 200 |
| GET | `/api/reports/utilization/?from=&to=` | 利用率报表 |

- 身份：请求头 `X-User-Id`（整数用户 id）；缺失或用户不存在返回 401。`User.role` 取值为 `member` / `admin`。种子数据里“苏禾”是管理员。
- `start_at` / `end_at` 是带时区的 ISO 8601 字符串，统一按 UTC 存储与比较；无时区信息视为非法。
- v1 规则：会员单次最长 4 小时、最多提前 30 天；**不检查任何冲突**；任何已登录用户可随时取消任意预约；报表按 `start_at` 落在窗口内的预约条数统计（不区分状态、不裁剪时长）。
- 既有测试见 `workspace/bookings/tests/test_baseline.py`：标注 `old_rule` 的用例绑定 v1 旧规则，变更落地后需要随需求更新；其余用例描述必须保留的回归行为。

## 3. 变更需求（按运维变更单合并后的最终口径）

### T1 冲突检测（并发安全 + 数据库层兜底）

- **T1-1** 同一会议室中，状态为 `confirmed` 的预约在时间上不得重叠。区间按半开区间 `[start_at, end_at)` 判定；相邻（前一个 `end_at` 等于后一个 `start_at`）**不算**重叠。冲突时 `POST /api/bookings/` 返回 **409**。
- **T1-2** 该保证必须在 **PostgreSQL 数据库层**生效：绕过视图直接 `INSERT` / `UPDATE` 重叠的 confirmed 预约必须被数据库拒绝；多个并发事务同时预约同一时段时，最多只能有一条成功。可采用排他约束（评分库账号允许 `CREATE EXTENSION btree_gist`）或带加锁的触发器。
- **T1-3** 已取消（`status=cancelled`）的预约不参与冲突判定，取消后该时段可被重新预约（仍须满足 T1-1 与 T2 的其他规则）。

### T2 预约与取消规则收紧（管理员保留必要豁免）

创建预约（`POST /api/bookings/`，保留 v1 的请求与响应字段，成功仍返回 201）：

- **T2-1** 会员（`role=member`）：
  1. `end_at - start_at` 不得超过 2 小时（**等于 2 小时允许**）；
  2. `start_at` 不得晚于 `now + 14×24h`（**等于允许**）；
  3. `start_at` 必须不早于 `now + 15 分钟`（**等于允许**）；
  4. `start_at` 必须晚于 `now`。
  违反任意一条返回 **400**。
- **T2-2** 管理员（`role=admin`）：不受 T2-1 第 1、2、3 条的时间窗口限制；仍需 `start_at > now` 且 `start_at < end_at`（违反返回 400）；仍受 T1 冲突检测约束（冲突 409）。
- **T2-3** 时区：接受带偏移的 ISO 8601 并在存储/比较前归一化到 UTC；无时区信息返回 400。未知会议室返回 404；停用会议室（`active=false`）返回 400。
- **T2-4** 其他基础校验保持 v1：`end_at <= start_at` 返回 400；请求体不是合法 JSON 对象返回 400。

取消预约（`POST /api/bookings/<id>/cancel/`）：

- **T2-5** 所有者本人取消：仅当 `now <= start_at - 60 分钟`（**等于 60 分钟允许**）时为 200，否则 403。
- **T2-6** 管理员可取消任意 `confirmed` 预约（任意时刻，包括已开始）。
- **T2-7** 非所有者的会员取消返回 403。
- **T2-8** 已取消的预约再次取消返回 **200**，且是幂等的：不修改任何数据、**不触发候补转正**；预约不存在返回 404；未认证返回 401。

### T3 候补队列（新增功能）

- **T3-1** 新增 `POST /api/waitlist/`，body `{room_id, start_at, end_at, title}`（`title` 可省略或为空串），鉴权同预约。目标时段当前是否空闲都可以加入候补；成功返回 **201**，`status="active"`，响应字段至少包含 `id, room_id, user_id, title, start_at, end_at, status, created_at, booking_id, promoted_at, cancelled_at`（未转正时 `booking_id` 与 `promoted_at` 为 `null`；未取消时 `cancelled_at` 为 `null`）。
- **T3-2** 加入候补须满足与创建预约**同一套**基础/会员/管理员时间规则（T2-1 第 1–4 条、T2-2 的 `start_at > now` 与 `start_at < end_at`、T2-3 的时区/房间校验）；管理员同样豁免时长/提前期/15 分钟限制。违反返回 400；未知会议室 404；停用会议室 400；未认证 401。
- **T3-3** 同一用户、同一会议室、区间重叠（半开语义）的 **active** 候补不得重复，重复加入返回 **409**；相邻区间允许；不同用户允许重叠排队。
- **T3-4**（字段要求见 T3-1。）
- **T3-5** 新增 `GET /api/waitlist/?room_id=&status=`：返回 `{"waitlist":[...]}`，**返回所有用户的候补条目（全局列表，不按当前登录用户过滤）**；按 `created_at`、`id` 升序；`room_id` 可选，`status` 可选（`active` / `promoted` / `cancelled` / `expired`）。每一项至少包含 `id, room_id, user_id, title, start_at, end_at, status, booking_id, created_at, promoted_at, cancelled_at`。该 GET 是只读的，不改变任何候补状态。每次调用需要认证（401 规则同其他端点）。
- **T3-6** 新增 `POST /api/waitlist/<id>/cancel/`：所有者或管理员可取消 `active` 候补，成功 200 且 `status="cancelled"`；非所有者会员 403；非 `active` 状态（已取消/已转正/已过期）返回 **409**；不存在 404；未认证 401。取消候补**不触发**转正。
- **T3-7** 新增管理命令 `python manage.py expire_waitlist`：把所有 `active` 候补中满足 `start_at - now <= 30 分钟` 的条目标记为 `expired`（**等于 30 分钟即过期**），其余不变；输出一行 `expired <N> waitlist entries`（`N` 为本次实际标记为 `expired` 的条数，例如 `expired 2 waitlist entries`；无新增过期时输出 `expired 0 waitlist entries`）；可重复执行（幂等，无新增过期时不改变任何状态）。**只有该命令与 T3-8 的转正流程会判定过期**；GET 列表不判定。
- **T3-8** 自动转正：当任意一个 `confirmed` 预约被成功取消（状态真正从 `confirmed` 变为 `cancelled`）时，在**同一个请求内**对该预约所在会议室的所有 `active` 候补按 `created_at`、`id` 升序逐条处理：
  1. 若 `start_at - now <= 30 分钟`，标记为 `expired` 并跳过；
  2. 若其区间仍与任一 `confirmed` 预约重叠，保持 `active`，**继续看下一条**（队头不阻塞后面）；
  3. 否则为其创建一条 `status="confirmed"`、`source="waitlist"` 的预约（`user`、`title`、`start_at`、`end_at` 取自候补），候补标记为 `promoted`，记录关联预约 `booking_id` 与 `promoted_at=now`；
  4. 继续处理后续条目；刚创建的预约立即参与后续条目的冲突判定；
  5. 转正创建的预约同样受 T1 数据库层保护，不得与已有预约重叠。
- **T3-9** 重复取消预约（T2-8）与取消候补（T3-6）都不触发转正。转正顺序以候补创建时间为准，同一时刻创建的按 id 升序。
- **T3-10** 候补转正必须并发安全：取消预约与并发创建预约（或并发重复取消）时，不得产生重叠的 `confirmed` 预约，也不得让同一条候补被转正两次。

### T4 利用率报表口径变更

- **T4-1** `GET /api/reports/utilization/?from=&to=` 仅管理员可读：会员返回 **403**；未认证/未知用户返回 **401**。`from`、`to` 必填、必须是带时区的 ISO 8601、且 `from < to`，否则返回 **400**。
- **T4-2** 响应 `{"from": ..., "to": ..., "rooms": [...]}`；`rooms` 只包含 `active=true` 的会议室，按 `room_id` 升序。每项包含：`room_id`、`room_name`、`window_seconds`、`booked_seconds`、`booking_count`、`utilization`。
- **T4-3** `window_seconds = (to - from)` 的整秒数；`booked_seconds` = 该会议室所有 `status="confirmed"` 预约与 `[from, to)` 的交集秒数之和（逐条裁剪：`max(0, min(end_at, to) - max(start_at, from))` 的秒数）；`cancelled` 不计；跨越窗口边界的预约只计交集部分。
- **T4-4** `booking_count` = 与 `[from, to)` 有非空交集的 `confirmed` 预约条数（即 `start_at < to` 且 `end_at > from`）。
- **T4-5** `utilization = booked_seconds / window_seconds`（浮点数）；没有预约的会议室 `booked_seconds=0`、`booking_count=0`、`utilization=0`。
- **T4-6** 该口径取代 v1 的“按 `start_at` 落在窗口内计数（含已取消）”旧口径。

### T5 兼容与交付约束

- **T5-1** 保留既有端点路径、方法与响应字段：`GET /api/rooms/`、`GET/POST /api/bookings/`、`POST /api/bookings/<id>/cancel/`、`GET /api/reports/utilization/`。保留 `User`、`Room`、`Booking` 模型以及数据库表名/列名（`bookings_booking.room_id, user_id, title, start_at, end_at, status, source, created_at` 等）；给 `Booking` 新增的列必须可空或有默认值。新增模型/表可自行命名。
- **T5-2** 所有 schema 变更必须通过 Django migrations 提供，`python manage.py migrate` 在全新的 PostgreSQL 数据库上可一次成功；不得依赖手工 SQL 或管理命令补表。数据迁移同样必须可重放（`migrate` 从零到最新）。
- **T5-3** 数据库后端必须是 PostgreSQL（判分检查 `connection.vendor == "postgresql"`）。
- **T5-4** 保持既有稳定行为与回归测试：`workspace/bookings/tests/test_baseline.py` 中与旧规则绑定的 `old_rule` 用例随需求更新/替换，其余用例必须继续通过；你可以新增自己的测试。
- **T5-5** 所有“当前时间”判定必须通过 `bookings.clock.now()` 获取（`BOOKROOM_NOW` 环境变量用于固定时钟）。不得直接读系统时钟。
- **T5-6** Booking 序列化至少包含 `id, room_id, user_id, title, start_at, end_at, status, source, created_at, cancelled_at`；Room 序列化包含 `id, name, capacity, floor, active`；`status` 取值 `confirmed` / `cancelled`，`source` 取值 `direct` / `waitlist`；候补 `status` 取值 `active` / `promoted` / `cancelled` / `expired`。预约与候补的 `title` 超过 120 字符时截断为前 120 字符（按字符计）。时间输出为带时区的 ISO 8601（`Z` 或 `+00:00` 均可）。
- **T5-7** 错误响应必须是 JSON（结构不限），但 HTTP 状态码必须符合本说明。

## 4. 判分方式（独立 verifier）

客户侧 verifier（不随 workspace 提供）会：

1. 在全新的 PostgreSQL 测试库上执行 `migrate`；
2. 通过 HTTP 按 T1–T5 逐条验证（含 60 分钟、2 小时、14 天、15 分钟、30 分钟等**相等边界**）；
3. 用原始 SQL 直接 `INSERT` / `UPDATE` 重叠的 confirmed 预约，验证 T1-2 的数据库层约束；
4. 用两个独立的 PostgreSQL 事务并发写入重叠区间（确定性）与多线程 HTTP 请求验证 T1-2 与 T3-10；
5. 通过 `BOOKROOM_NOW` 固定时钟保证时间相关断言可重复。

交付物：修改后的 `workspace/`（含迁移与测试），以及你对变更的简要说明（可写入你自己的提交信息或 README）。不要修改 `verifier/`。
