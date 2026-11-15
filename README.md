# LabReserve · 实验室资源预约系统

面向高校实验室的工位、设备与场地预约工具。学生可以查看资源状态、按时间段预约并跟踪审核进度；管理员可以集中审核、维护资源并查看使用统计。

本项目是《现代软件工程》课程项目的交付仓库，问题域为「校园/课程服务工具」，采用 FastAPI + SQLite + 原生前端实现，强调可复现、可测试、可演示。

## 功能一览

**学生**

- 浏览、搜索、按类别筛选实验室资源，查看可预约状态与容纳人数
- 选择时间段提交预约，服务端自动拦截时间冲突、超时长、超额度和不可用资源
- 在「我的预约」查看待审核 / 已通过 / 已拒绝 / 已取消记录
- 开始前取消自己的预约；预约弹窗展示当日已占用时段
- 注册与登录，学生账号不能访问管理接口

**管理员**

- 查看待审核预约，通过或拒绝并填写审核意见
- 新增资源、切换资源状态（可预约 / 维护中 / 已停用）
- 查看待审核数、今日预约、可用资源、审核通过率、累计预约与热门资源
- 查看全部预约并按状态筛选；可取消异常预约

## 技术栈

| 层次 | 选型 |
| --- | --- |
| Web 框架 | FastAPI 0.163 |
| ORM / 数据库 | SQLAlchemy 2.x + SQLite |
| 输入校验 | Pydantic 2 |
| 认证 | PBKDF2-HMAC-SHA256 口令哈希 + HMAC 签名 HttpOnly Cookie |
| 前端 | 原生 HTML / CSS / JavaScript（无构建链、无外部 CDN） |
| 测试 | pytest + FastAPI TestClient + coverage |
| CI | GitHub Actions |

## 快速开始

要求 Python 3.11 及以上（本项目在 Python 3.13 上验证）。

```powershell
cd lab-reserve
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m app.seed
python -m uvicorn app.main:app --reload
```

macOS / Linux 下激活虚拟环境使用 `source .venv/bin/activate`。

浏览器访问 <http://127.0.0.1:8000>。接口文档位于 <http://127.0.0.1:8000/docs>。

> 首次启动前执行 `python -m app.seed` 创建表并写入演示数据；脚本可重复执行，已有数据时会跳过。

### 演示账号

| 角色 | 邮箱 | 密码 |
| --- | --- | --- |
| 学生 | `student@lab.local` | `Student123!` |
| 学生（第二条演示数据） | `student2@lab.local` | `Student123!` |
| 管理员 | `admin@lab.local` | `Admin123!` |

演示账号只用于本地验收，部署到共享环境前请删除或重置密码。

## 测试与质量

```powershell
python -m coverage run -m pytest
python -m coverage report -m
```

当前结果：**33 项测试全部通过，语句覆盖率 98%**（2026-11-15 实测，详见 [05_测试报告.md](05_测试报告.md)）。

覆盖范围包括认证与越权、资源查询与筛选、预约时间校验、冲突检测、额度限制、取消权限、审核流转、统计接口和可用性查询。CI 配置见 [.github/workflows/ci.yml](.github/workflows/ci.yml)。

## 配置

所有配置均可通过环境变量覆盖，模板见 [.env.example](.env.example)。

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `SECRET_KEY` | 本地开发默认值 | 会话签名密钥，**生产环境必须替换** |
| `DATABASE_URL` | `sqlite:///./lab_reserve.db` | 数据库连接串 |
| `SESSION_TTL_SECONDS` | `86400` | 登录有效期（秒） |
| `RESERVATION_MAX_HOURS` | `4` | 单次预约最长小时数 |
| `RESERVATION_MIN_MINUTES` | `30` | 单次预约最短分钟数 |
| `RESERVATION_MAX_ACTIVE` | `3` | 每人同时保留的有效预约上限 |

## 目录结构

```text
lab-reserve/
├─ app/
│  ├─ main.py            # 应用入口、静态资源与异常处理
│  ├─ config.py          # 环境变量配置
│  ├─ db.py              # 引擎、会话、建表
│  ├─ models.py          # User / Resource / Reservation
│  ├─ schemas.py         # 输入输出模型与校验
│  ├─ security.py        # 口令哈希与签名会话
│  ├─ deps.py            # 登录用户与管理员依赖
│  ├─ services.py        # 预约、取消、审核、统计业务规则
│  ├─ seed.py            # 演示数据
│  ├─ routers/           # auth / resources / reservations / admin
│  └─ static/            # 单页前端
├─ tests/                # 集成测试与夹具
├─ docs/                 # 迭代与反馈记录
├─ .github/workflows/    # CI
├─ requirements.txt
├─ pytest.ini
└─ README.md
```

## API 概览

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| POST | `/api/auth/register` | 公开 | 注册学生账号并自动登录 |
| POST | `/api/auth/login` | 公开 | 登录 |
| POST | `/api/auth/logout` | 公开 | 退出登录 |
| GET | `/api/auth/me` | 登录 | 当前用户 |
| GET | `/api/resources` | 登录 | 资源列表，支持 `status` / `category` / `q` |
| GET | `/api/resources/{id}` | 登录 | 资源详情 |
| GET | `/api/resources/{id}/availability?date=YYYY-MM-DD` | 登录 | 某日已占用时段 |
| GET | `/api/reservations/mine` | 登录 | 我的预约 |
| POST | `/api/reservations` | 登录 | 提交预约 |
| POST | `/api/reservations/{id}/cancel` | 本人/管理员 | 取消预约 |
| GET | `/api/admin/reservations?status=` | 管理员 | 预约列表 |
| POST | `/api/admin/reservations/{id}/approve` | 管理员 | 通过预约 |
| POST | `/api/admin/reservations/{id}/reject` | 管理员 | 拒绝预约 |
| GET | `/api/admin/stats` | 管理员 | 统计指标 |
| POST | `/api/admin/resources` | 管理员 | 新增资源 |
| PATCH | `/api/admin/resources/{id}` | 管理员 | 更新资源 |

## 课程交付物

| 交付物 | 位置 |
| --- | --- |
| 项目简介、环境、启动方式 | 本 README |
| 立项书 PDF | [第X组_实验室资源预约系统_立项书.pdf](第X组_实验室资源预约系统_立项书.pdf) |
| 需求文档（用户故事、验收标准） | [02_需求文档.md](02_需求文档.md) |
| 架构文档 | [03_架构文档.md](03_架构文档.md) |
| Agent 使用日志 | [04_Agent使用日志.md](04_Agent使用日志.md) |
| 测试报告 | [05_测试报告.md](05_测试报告.md) |
| 源代码与测试代码 | `app/`、`tests/` |
| 最终报告 PDF | [第X组_实验室资源预约系统_最终报告.pdf](第X组_实验室资源预约系统_最终报告.pdf) |
| 答辩 PPT | [第X组_实验室资源预约系统_答辩PPT.pptx](第X组_实验室资源预约系统_答辩PPT.pptx) |
| 迭代与反馈记录 | [docs/迭代与反馈记录.md](docs/迭代与反馈记录.md) |

> 组号与成员姓名为占位符，提交前请按「组号_项目名_交付物名」规则统一替换。

## 团队分工（占位，提交前替换）

| 成员 | 角色 | 主要交付物 |
| --- | --- | --- |
| 成员A | 组长 / 后端 | 架构、认证与预约业务规则、审核接口 |
| 成员B | 前端 | 资源列表、预约弹窗、管理后台交互 |
| 成员C | 测试 / 质量 | 自动化测试、覆盖率、CI、测试报告 |
| 成员D | 文档 / 答辩 | 需求与架构文档、立项书、最终报告、PPT |

## Agent 使用声明

本项目在开发过程中使用了 AI 编程助手（TraeCode / DeepSeek-V4.1-Flash）辅助生成代码、测试与文档。所有使用记录、提示摘要和人工修改情况见 [04_Agent使用日志.md](04_Agent使用日志.md)，日志基于真实开发过程记录，未伪造测试结果。

提交前每位成员需要逐行理解自己负责的模块，并完成日志中「审查人 / 结论」列的团队复核。

## 已知限制

- SQLite 适合单机演示，并发写入能力有限；生产部署建议迁移 PostgreSQL。
- 时间按服务器本地时区存储与比较，未引入多时区支持。
- 未实现邮箱验证、找回密码、预约提醒和周期预约。
- 使用 Cookie 会话但未加 CSRF Token；同站部署下风险较低，公网部署前需补充。
- 自动化测试覆盖 API 层，浏览器端到端回归目前由手工验收完成。

## 许可

仅用于课程学习与教学演示。
