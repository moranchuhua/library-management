# 知阅图书管理系统

知阅是一个基于 **FastAPI、Vue 3 和 MySQL 8** 的前后端分离图书管理系统，面向图书管理员和读者，提供馆藏维护、账号管理、借阅申请、审批借出、归还及数据统计功能。

系统按书目管理多册库存，通过角色权限和数据库事务维护借阅流程，可用于毕业设计展示、学习与本地演示。

## 文档导航

| 文档 | 内容 |
| --- | --- |
| [系统设计说明书](docs/系统设计说明书.md) | 总体架构、模块、权限、接口、业务流程和部署设计 |
| [数据库设计说明书](docs/数据库设计说明书.md) | ER 图、字段字典、约束、索引、事务和数据维护 |
| [用户操作手册](docs/用户操作手册.md) | 管理员与读者的页面操作、借还步骤和常见问题 |
| [验收记录](docs/验收记录.md) | 已有自动化测试、构建及页面验证记录 |
| [前端说明](frontend/README.md) | 前端安装、开发与构建入口 |

文档中的图片使用相对路径引用，复制文档时请一并保留 `docs/assets/` 和 `docs/screenshots/`。系统设计说明书中的流程图使用 Mermaid，需要支持 Mermaid 的 Markdown 阅读器渲染。

## 目录

- [功能说明](#功能说明)
- [页面预览](#页面预览)
- [技术栈](#技术栈)
- [项目结构](#项目结构)
- [快速开始](#快速开始)
- [配置说明](#配置说明)
- [业务规则](#业务规则)
- [接口说明](#接口说明)
- [测试与构建](#测试与构建)
- [部署与数据维护](#部署与数据维护)
- [开发约定](#开发约定)
- [常见问题](#常见问题)

## 功能说明

| 模块 | 管理员 | 读者 |
| --- | --- | --- |
| 首页概览 | 查看全馆统计、借出趋势、馆藏分类和归还提醒 | 查看个人借阅统计、阅读分类和归还提醒 |
| 图书浏览 | 搜索、新增、编辑、上下架、删除书目与上传封面 | 搜索上架图书、筛选分类、查看详情、申请借阅 |
| 分类管理 | 新增、编辑和删除未被使用的分类 | 在图书页面按分类筛选 |
| 读者管理 | 创建、编辑、启停账号和重置密码 | 无管理入口 |
| 借阅记录 | 查看全馆记录、审批借出、驳回、确认归还和导出 Excel | 查看本人记录、取消本人的待审批申请和导出本人记录 |
| 个人中心 | 修改本人资料和密码 | 修改本人资料和密码 |

读者账号由管理员创建，系统不开放自主注册。当前未实现预约、续借、罚金、公告、单册条码或独立消息推送。

在借阅记录页面点击“导出 Excel”，可将当前关键词、状态、申请日期范围及逾期筛选下的全部记录导出为 `.xlsx`，不受分页限制。开始和结束日期均可单独填写，结束日期包含当天，清空日期则取消相应限制。读者仅能导出本人记录；无匹配结果时导出表头。

## 页面预览

![管理员首页](docs/screenshots/home.png)

更多页面：[图书馆藏](docs/screenshots/books.png)、[平板布局](docs/screenshots/tablet.png)。截图为已有演示画面，数量和日期不代表实时数据。

## 技术栈

| 部分 | 技术 |
| --- | --- |
| 后端接口与运行 | FastAPI、Uvicorn、Pydantic |
| 数据访问与数据库 | SQLAlchemy、PyMySQL、MySQL 8、InnoDB |
| 登录认证与配置 | PyJWT、pydantic-settings |
| 图片接收与处理 | python-multipart、Pillow |
| 前端页面与状态 | Vue 3、Vue Router、Pinia |
| 界面、图表与请求 | Element Plus、ECharts、Axios |
| 构建与测试 | Vite、pytest、HTTPX |

依赖声明见 [backend/requirements.txt](backend/requirements.txt) 和 [frontend/package.json](frontend/package.json)，前端锁定版本见 [package-lock.json](frontend/package-lock.json)。

## 项目结构

```text
library-management/
├── backend/
│   ├── app/
│   │   ├── auth.py           # JWT、身份与角色检查
│   │   ├── config.py         # 环境配置与资源路径
│   │   ├── database.py       # 数据库引擎与请求会话
│   │   ├── models.py         # 四张业务表的 ORM 模型
│   │   ├── schemas.py        # 请求结构与输入校验
│   │   ├── routes.py         # 业务接口
│   │   ├── services.py       # 借阅状态与库存事务
│   │   └── statistics.py     # 首页统计聚合
│   ├── scripts/
│   │   ├── init_db.py        # 数据库初始化入口
│   │   ├── generate_seed.py  # 种子 SQL 生成工具
│   │   └── book_catalog.json # 初始书目及版本来源
│   ├── sql/
│   │   ├── schema.sql        # 建库建表、约束与索引
│   │   └── seed.sql          # 初始演示数据
│   ├── tests/               # MySQL 集成及并发测试
│   ├── .env.example         # 环境变量示例
│   ├── requirements.txt
│   ├── test_main.http       # 手动接口调试示例
│   └── main.py              # FastAPI 入口
├── frontend/
│   ├── src/
│   │   ├── components/      # 公共展示组件
│   │   ├── stores/          # 登录状态管理
│   │   ├── views/           # 业务页面
│   │   ├── api.js           # Axios 封装
│   │   ├── router.js        # 页面路由与入口守卫
│   │   ├── App.vue          # 主布局与角色菜单
│   │   └── style.css        # 全局及响应式样式
│   ├── package.json
│   └── vite.config.js
├── uploads/
│   └── book-covers/         # 随项目交付的初始书目封面
├── docs/                   # 设计说明、操作手册、图片与验收记录
└── README.md
```

## 快速开始

### 1. 准备环境

| 环境 | 要求 |
| --- | --- |
| Python | 3.10 或以上，项目已记录使用 Python 3.12 验证 |
| Node.js | 22.12 或以上，项目已记录使用 Node.js 24 验证 |
| npm | 随 Node.js 安装，用于安装锁定依赖与构建 |
| MySQL | MySQL 8，客户端可访问，初始化账号具备建库、建表及读写权限 |

以下命令使用 Windows PowerShell。先进入项目根目录 `library-management`；后续步骤会注明需要另开终端或切换目录的位置。Linux、macOS 应将虚拟环境中的 `Scripts/python.exe` 替换为 `bin/python`，并使用对应的文件复制命令。

### 2. 安装后端依赖

在项目根目录执行：

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
if (-not (Test-Path backend/.env)) {
    Copy-Item backend/.env.example backend/.env
}
```

已存在的 `backend/.env` 会保留。无需激活虚拟环境，本文通过虚拟环境中的 Python 路径执行命令。

### 3. 配置数据库

编辑 `backend/.env`，按实际环境修改数据库地址、账号和密码。随项目提供的数据库配置示例为：

```dotenv
MYSQL_HOST=10.80.31.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=
MYSQL_DATABASE=library_management
```

`10.80.31.1` 是项目提供的环境地址，不保证在其他网络可访问。使用本机 MySQL 时，将 `MYSQL_HOST` 改为 `127.0.0.1`。`MYSQL_PASSWORD=` 表示空密码，需要密码时在等号后填写实际值。

当前初始化脚本要求 `MYSQL_DATABASE=library_management`。其他认证与跨域配置见[配置说明](#配置说明)。

### 4. 首次初始化

在项目根目录执行：

```powershell
backend/.venv/Scripts/python.exe backend/scripts/init_db.py
```

初始化先创建数据库和缺失的表，随后仅在 `users`、`categories`、`books`、`loans` 四张表均为空时导入演示数据。任一表已有记录就停止导入，不覆盖现有业务数据。

`CREATE TABLE IF NOT EXISTS` 不会升级已有表结构；初始化脚本不是迁移工具。数据库已正常初始化时，后续直接启动服务即可，后端启动不会自动建表或导入数据。

初始资料包括：

- 1 个管理员和 10 个读者。
- 8 个分类、30 种真实版本书目，每种总计 5 册。
- 36 条借阅记录，包含五种状态和逾期场景。
- `uploads/book-covers/` 中的书目封面，可借库存根据在借记录计算。

也可在 MySQL 客户端依次执行 [schema.sql](backend/sql/schema.sql) 和 [seed.sql](backend/sql/seed.sql)。直接执行 `seed.sql` 不具备初始化脚本的空表保护，不能重复导入已有业务库。

### 5. 启动后端

在项目根目录打开一个终端并执行：

```powershell
backend/.venv/Scripts/python.exe -m uvicorn main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

`--reload` 用于本地开发。保持该终端运行，再启动前端。

### 6. 启动前端

另开终端，从项目根目录执行：

```powershell
Set-Location frontend
npm ci --cache .npm-cache
npm run dev
```

保持终端运行，访问[本地系统](http://127.0.0.1:5173)。Vite 将 `/api` 与 `/uploads` 代理到 `http://127.0.0.1:8000`。

| 地址 | 用途 |
| --- | --- |
| [前端页面](http://127.0.0.1:5173) | 登录、馆藏与借阅操作 |
| [Swagger UI](http://127.0.0.1:8000/docs) | 交互式接口文档与调试 |
| [OpenAPI JSON](http://127.0.0.1:8000/openapi.json) | 机器可读的接口定义 |
| [健康检查](http://127.0.0.1:8000/api/health) | 检查数据库连接与用户表可查询性 |

健康检查正常返回 `{"status":"ok","database":"connected"}`。它不逐一验证其他业务表、图片和全部业务规则。

### 7. 使用演示账号

| 角色 | 账号 | 初始密码 |
| --- | --- | --- |
| 管理员 | `admin` | `123456` |
| 读者 | `reader01` 至 `reader10` | `123456` |

这些密码适用于已导入初始数据且尚未修改密码的环境。管理员创建读者或重置读者密码时，密码也设为 `123456`。

可按以下顺序演示借还闭环：读者登录并在“发现图书”申请借阅 → 退出并切换管理员 → 在“借阅管理”确认借出 → 核对库存和应还日期 → 管理员确认归还 → 核对记录与库存恢复。演示会产生并保留真实业务记录。

## 配置说明

配置由 [config.py](backend/app/config.py) 读取，`backend/.env` 为本地配置文件，同名进程环境变量优先。

| 环境变量 | 默认值或示例 | 说明 |
| --- | --- | --- |
| `MYSQL_HOST` | `10.80.31.1` | 按实际 MySQL 地址修改 |
| `MYSQL_PORT` | `3306` | 数据库端口 |
| `MYSQL_USER` | `root` | 数据库账号 |
| `MYSQL_PASSWORD` | 空字符串 | 数据库密码 |
| `MYSQL_DATABASE` | `library_management` | 初始化脚本限定此库名 |
| `JWT_SECRET` | 见 [环境变量示例](backend/.env.example) | JWT 签名密钥 |
| `JWT_EXPIRE_HOURS` | `8` | 令牌有效小时数 |
| `CORS_ORIGINS` | 本地 5173 端口的两个来源 | 允许的跨域来源，使用 JSON 数组 |

跨域配置示例：

```dotenv
CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
```

JWT 使用 HS256，前端把令牌保存到浏览器本地存储。后端每次请求读取当前账号及角色，停用账号会被拒绝。退出只清除客户端凭证；当前没有服务端令牌撤销或刷新机制，修改密码也不会主动撤销所有旧令牌。

当前演示实现使用明文密码。正式使用前需完善密码哈希、替换默认凭据和签名密钥，并配置适合实际环境的数据库权限与 HTTPS；生产化限制详见[系统设计说明书](docs/系统设计说明书.md)。

## 业务规则

### 借阅状态与名额

| 当前状态 | 动作 | 操作者 | 目标状态 | 库存变化 |
| --- | --- | --- | --- | --- |
| 无记录 | 提交申请 | 读者本人 | `pending`（待审批） | 不变 |
| `pending` | `approve` | 管理员 | `borrowed`（借阅中） | 可借减 1 |
| `pending` | `reject`，必须填写原因 | 管理员 | `rejected`（已驳回） | 不变 |
| `pending` | `cancel` | 申请人 | `cancelled`（已取消） | 不变 |
| `borrowed` | `return` | 管理员 | `returned`（已归还） | 可借加 1 |

- 每位读者最多同时占用 5 个名额，待审批和借阅中合并计算。
- 同一读者不能对同一书目同时保留多条待审批或在借记录。
- 申请时要求有可借库存，但不预留库存；审批时再次检查库存、上架和账号状态。
- 借期从管理员确认借出时起算 30 天。逾期动态计算，仅提醒，不收罚金，也不额外禁止申请。
- 重复审批或归还会因原状态变化被拒绝，不重复改变库存。
- 已归还、已驳回和已取消记录保留为历史；满足条件时可重新申请同一书目。

### 库存与历史保留

总册数不能小于当前在借册数，可借册数由系统计算，不能由前端直接提交。借阅服务使用 `READ COMMITTED` 隔离级别，按读者、图书、借阅记录顺序加行锁，在事务中维护状态和库存。

有任意借阅记录的书目执行删除时改为下架；没有记录才物理删除。已有书目引用的分类不能删除，包括只被下架书目引用的情况。停用账号和下架书目不妨碍管理员办理已有借阅归还。

### 图书封面

支持 JPEG、PNG、WebP，单文件最大 5 MB、图像总像素不超过 2000 万。后端校验实际内容并重新编码；没有封面时使用默认装帧样式。

用户上传封面使用 `/uploads/<随机文件名>`，初始封面使用 `/uploads/book-covers/<ISBN>.jpg`。数据库保存路径，文件保存于项目根目录 `uploads`。上传成功后仍需保存图书表单；未引用文件当前不自动清理。

## 接口说明

业务接口前缀为 `/api`。除登录、健康检查外，需要携带：

```http
Authorization: Bearer <token>
```

| 接口分组 | 路径与操作 |
| --- | --- |
| 认证与本人资料 | `POST /api/auth/login`、`GET /api/auth/me`、`PUT /api/auth/profile`、`PUT /api/auth/password` |
| 读者管理 | `GET/POST /api/users`、`PUT /api/users/{user_id}`、`POST /api/users/{user_id}/reset-password` |
| 分类管理 | `GET/POST /api/categories`、`PUT/DELETE /api/categories/{category_id}` |
| 图书管理 | `GET/POST /api/books`、`GET/PUT/DELETE /api/books/{book_id}` |
| 借阅管理 | `GET/POST /api/loans`、`GET /api/loans/export`、`POST /api/loans/{loan_id}/actions` |
| 统计与文件 | `GET /api/statistics`、`POST /api/uploads` |
| 健康检查 | `GET /api/health` |

上传字段名为 `file`，使用 multipart；其他业务输入主要使用 JSON。完整方法、字段和权限见[系统设计说明书的接口设计](docs/系统设计说明书.md)与运行中的 Swagger UI，手动请求示例见 [test_main.http](backend/test_main.http)。

图书、读者和借阅列表支持 `page`、`page_size`，页码从 1 开始，每页 1—100 条；关键词参数为 `q`。图书支持分类与上架状态筛选，借阅支持状态与逾期筛选，读者只能查询本人的借阅。

```json
{
  "items": [],
  "total": 0,
  "page": 1,
  "page_size": 10
}
```

成功时直接返回业务对象、列表或消息；失败时使用 HTTP 状态码和中文 `detail`：

```json
{
  "detail": "库存不足，申请仍保留待审批状态"
}
```

常见状态码为 `400`（业务参数不合理）、`401`（认证失败）、`403`（无权限或登录账号停用）、`404`（资源不存在或不可见）、`409`（数据或状态冲突）、`422`（输入校验失败）、`503`（数据库不可用）。

`/uploads` 是公开图片资源，FastAPI 接口文档当前也未配置认证保护。

## 测试与构建

### 后端测试

在项目根目录执行：

```powershell
backend/.venv/Scripts/python.exe -m pytest backend/tests -q
```

测试依赖真实 MySQL，会创建 `library_test_<随机标识>` 独立数据库，场景数据在测试库中重置，结束后删除该随机库；数据库账号需要具备相应建库、删库权限。正式演示库不作为测试数据清理目标。

已有用例覆盖权限与个人数据隔离、账号启停、资料密码、分类与书目约束、借还状态、逾期统计、图片和路径、初始 SQL 一致性，以及库存竞争、个人名额、重复申请和重复归还等并发场景。

### 前端构建

从项目根目录打开终端执行：

```powershell
Set-Location frontend
npm run build
```

构建输出位于 `frontend/dist`。在 `frontend` 目录执行 `npm run preview` 可启动本地构建预览服务，后端仍需运行。当前没有独立前端单元测试或端到端测试脚本。

2026 年 12 月 1 日的已有[验收记录](docs/验收记录.md)记载后端 18 项测试通过、前端构建通过及页面检查情况；这是历史结果，不表示每次文档更新都会重新执行这些检查。

## 部署与数据维护

### 服务部署

前端构建文件由 Web 服务器托管，后端由 Uvicorn 运行。生产部署不使用开发用的 `--reload`，需要自行配置进程管理与反向代理。

| 路径 | 处理方式 |
| --- | --- |
| `/api` | 代理到 FastAPI |
| `/uploads` | 代理到 FastAPI 静态资源服务 |
| 其他前端路由 | 提供静态文件；页面路由未匹配时回退 `index.html` |

Vue Router 使用 history 模式，需要配置刷新回退。Vite 开发代理和 `npm run preview` 不能代替正式部署方案。默认开发服务仅监听本机，其他设备访问时需按部署方案设置监听地址、代理和网络访问权限。

### 初始资料维护

初始书目以 [book_catalog.json](backend/scripts/book_catalog.json) 为来源，包含版本资料与来源信息。修改清单后，在项目根目录生成 SQL：

```powershell
backend/.venv/Scripts/python.exe backend/scripts/generate_seed.py
```

生成器检查书目完整性、ISBN 校验位及本地封面是否存在，然后重写 `backend/sql/seed.sql`；它不会直接修改运行中的数据库。出版资料仅精确到年月时，日期按当月 1 日存储，不代表实际发售日。

初始封面图片权利归原权利人所有。

### 备份与迁移

迁移或备份时同时保留业务数据库与整个 `uploads` 目录，并记录对应代码和配置版本。仅复制代码不能恢复用户上传的封面；仅复制数据库也不会带走图片。

建议恢复前在独立环境核对表结构、库存、关联及封面访问。当前没有自动备份、数据库结构迁移或定时文件清理任务，相关操作需按实际部署安排。

## 开发约定

- 路由接收请求并检查权限，借阅状态和库存规则集中在 `backend/app/services.py`。
- 修改持久化结构时同步维护 ORM、建表 SQL 与相关文档；已有表升级需要专门迁移，不能依赖重复初始化。
- 修改接口字段时同步维护 Pydantic 输入结构、前端表单和相关测试。
- 前端通过 `src/api.js` 访问后端，通过 Pinia 管理登录状态；后端独立校验权限及记录归属。
- `.env`、虚拟环境、依赖、构建产物和普通上传文件由 `.gitignore` 排除；`uploads/book-covers/*.jpg` 作为初始资料随项目交付。
- 功能变化时同步更新系统设计、数据库设计和用户操作文档。

## 常见问题

### 页面打不开或提示网络异常

确认两个终端中的服务仍在运行，先访问后端健康检查，再确认前端地址。`127.0.0.1` 指访问者自己的电脑，不能用它连接另一台电脑上的系统。

后端默认 8000 端口变化时，需要同步修改 Vite 代理；前端启动端口变化时，以终端实际地址为准，直接跨域访问还需匹配 `CORS_ORIGINS`。

### MySQL 连接失败或返回错误 1130

检查数据库服务、地址、端口、凭据和网络是否可用。错误 1130 通常表示 MySQL 账号不允许来自当前客户端主机的连接，需要由数据库管理员调整对应账号的来源主机授权。

### 接口返回 503

检查 `backend/.env`、进程环境变量和 MySQL 状态，确认用户表已初始化。后端启动时只检查连接与用户表，不自动修复结构；健康检查正常也不代表其他业务表一定完整。

### 初始化提示数据库已有业务数据

这是停止重复导入的保护。若数据库已正常初始化，直接启动应用。部分导入或结构异常时，应先备份并检查，不能靠反复运行种子 SQL 修复。

### 登录失败、账号停用或密码遗忘

演示密码只适用于未改密账号。读者忘记密码请管理员在“读者管理”重置；账号停用需恢复为“正常”，重置密码不会自动启用账号。登录失效后重新登录即可。

### 借阅申请被拒绝或库存不足

检查本人待审批与在借是否合计达到 5 条、同一书目是否已有有效申请，以及当前是否有库存。申请不预留库存，审批时库存不足会保留待审批申请。归还需管理员确认，读者没有自助归还按钮。

### 图片不显示或上传失败

迁移时确认 `uploads` 已一并复制，`/uploads` 代理可访问。上传请使用有效 JPEG、PNG 或 WebP，满足大小和像素限制，待上传完成后再保存图书。

### 刷新前端子页面返回 404

为 Web 服务器配置 history 路由回退，将未命中的前端页面请求返回 `index.html`，并保留 `/api` 与 `/uploads` 的代理规则。

### PowerShell 中 Python 中文输出乱码

在当前终端执行后重试：

```powershell
$env:PYTHONIOENCODING = 'utf-8'
```
