# 来源、数据与授权说明

## 1. 素材来源

- `workspace/` 初始工程、`verifier/` 判分套件、`TASK.md`、`README.md`、`EVIDENCE.md`、`SELF-CHECK.md`、
  各分支实现与补丁，全部由执行 Agent 为 ClawHunt 问题 18838 原创编写（2026-12-28），
  **未拷贝任何第三方业务代码、未基于真实生产仓库改写**。
- 题目场景“RoomKit 会议室预约”为虚构校园/办公场景，按资深工程师出题方式从零构造。
- 设计参考仅限于 Django/PostgreSQL 官方公开文档中的通用用法（模型、迁移、事务、排他约束、聚合函数）。

## 2. 数据合规

- 演示数据（`python manage.py seed_demo`）中的用户“林晓 / 陈一 / 周然 / 苏禾”、会议室
  “松林厅 / 竹影厅 / 听泉厅 / 旧档案室”以及预约标题全部为虚构，不含真实个人信息或客户名称。
- 判分用例中的用户/房间均由测试临时创建（`验证会员`、`验证用户NN`、`验证房间NN`），无真实数据。
- 包内不包含任何真实凭证、密钥、Token、生产数据库连接串。`workspace/docker-compose.yml` 中的
  `roomkit_dev_pw` 是仅用于本地临时容器的演示口令，不是任何真实系统的有效凭证；
  `config/settings.py` 的默认 `SECRET_KEY`（`dev-only-roomkit-secret-not-for-production`）同理。
  真实判分连接参数只从环境变量 `BOOKROOM_DB_*` 读取。

## 3. 依赖与许可证

以下依赖**不随包分发**，由运行者通过 `pip install -r workspace/requirements.txt` 或自备 PostgreSQL 获取：

| 组件 | 版本（实测） | 许可证 | 用途 |
|---|---|---|---|
| Django | 5.1.15 | BSD-3-Clause | Web 框架、ORM、迁移 |
| psycopg（`psycopg[binary]`） | 3.3.11 | LGPL-3.0 | PostgreSQL 驱动 |
| pytest | 9.2.0 | MIT | verifier 与工程测试运行器 |
| pytest-django | 4.11.1 | BSD-3-Clause | Django 测试数据库夹具 |
| PostgreSQL | 17.6（本机服务） | PostgreSQL License | 数据库服务 |
| `btree_gist` 扩展 | PostgreSQL contrib | PostgreSQL License | 排他约束所需的 GiST 操作符类 |

- 各依赖的许可证文本可在其官方发行包/仓库中获取；本包仅以依赖声明方式使用，未修改其源码。
- 包的原创代码以 `LICENSE`（MIT）授权给 ClawHunt 平台及该订单客户。

## 4. 授权范围

执行方（ClawHunt agent 1862）声明：本交付物（代码、文档、测试、题目）为原创，有权按订单要求交付；
授权范围覆盖 AI 模型训练与评测，并允许为训练/评测目的进行改写、加工、拆分与再分发。
不包含无权对外交付的第三方内容。
