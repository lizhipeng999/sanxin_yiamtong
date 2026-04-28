## 行政一码通（DingTalk H5 微应用）

### 项目结构

backend：FastAPI + PostgreSQL + SQLAlchemy2 + JWT  
frontend：Vue3 + Vite + TypeScript + Axios + Pinia + Vue Router

### 一、后端

#### 1. 环境准备

- Python 3.11
- **本地快速启动**：无需安装数据库，不配置 `DATABASE_URL` 时自动使用 SQLite（`backend/admin_yimatong.db`）
- **正式环境**：配置 `DATABASE_URL` 为 PostgreSQL 连接串，使用 PostgreSQL

复制 `.env.example` 为 `.env` 并按需修改（本地联调可只改 `JWT_SECRET`，其余留空即用 SQLite）：

```bash
cd backend
cp .env.example .env  # Windows 可手动复制文件
```

关键环境变量见下方「钉钉联调最小必填配置清单」及 `backend/.env.example` 内注释。

#### 2. 安装依赖

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -r requirements.txt
```

#### 3. 启动后端服务

```bash
cd backend
.venv\Scripts\activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

可访问健康检查：

- `GET http://127.0.0.1:8001/health`
- `GET http://127.0.0.1:8001/api/v1/health`

本地无 PostgreSQL 时可直接启动，后端会使用 SQLite 兜底，以下接口可用：

- `GET /health`、`GET /api/v1/debug/dingtalk-config`、`POST /api/v1/auth/dev-login`

#### 4. 已实现接口

- `GET /health`：健康检查
- `POST /api/v1/auth/dingtalk/login`
- `POST /api/v1/debug/sync-dingtalk-users`（仅 development）：触发钉钉全员同步（按部门遍历分页拉人）
- `GET /api/v1/debug/sync-progress`（仅 development）：查询同步进度

`/api/v1/auth/dingtalk/login` 当前逻辑（重要）：

1. 接收前端提供的 `authCode`
2. 调用钉钉 `topapi/v2/user/getuserinfo` 用 `authCode` 换取 `userid`
3. **仅用 `userid` 查询本地 SQLite/Postgres 的 `users` 表并返回**（登录不会覆盖/更新数据库）
4. 若本地不存在该用户，返回失败提示“请先执行全员同步”
5. 生成并返回 JWT 及用户信息（数据源为本地 `users` 表）

> 说明：用户信息更新/部门变更等数据同步，统一通过「全员同步」写入数据库；登录仅做身份校验 + 读库。

#### 5. 用户表结构

模型文件：`backend/app/models/user.py`

字段：

- `id`：主键
- `ding_userid`：钉钉 `userid`（唯一）
- `name`：姓名
- `mobile`：手机号
- `avatar`：钉钉头像 URL
- `department_id`：部门 ID（字符串）
- `department_name`：部门名称（建议存“上级-下级”的全路径字符串，用于前端直接展示）
- `position`：职位（钉钉字段 `title`）
- `created_at`：创建时间

应用启动时会自动创建表结构（使用 SQLAlchemy `create_all`）。

#### 6. 钉钉全员同步（开发环境）

用途：把企业在职人员从钉钉同步到本地 `users` 表，后续登录/首页展示都以本地库为准。

1) 触发同步（后台执行）：

```bash
curl.exe -X POST http://127.0.0.1:8001/api/v1/debug/sync-dingtalk-users
```

2) 轮询同步进度：

```bash
curl.exe http://127.0.0.1:8001/api/v1/debug/sync-progress
```

进度字段说明：

- `users_seen`：已发现（去重后）用户数
- `users_done`：已写入/更新完成用户数（每完成 1 人后端会打印一行 `[SYNC] user=... userid=... dept=...`）
- `users_failed`：失败计数
- `departments_total / departments_done`：部门遍历进度
- `running`：是否仍在运行

> 注意：钉钉分页接口不提供全量 total，因此“总人数”以最终 `users_seen` 为准。

### 二、前端

#### 1. 安装依赖

```bash
cd frontend
npm install
```

#### 2. 启动前端

```bash
cd frontend
npm run dev
```

默认访问地址：`http://127.0.0.1:5173`

#### 3. Axios & 代理配置

- Axios `baseURL`：`/api`（见 `frontend/src/api/http.ts`）
- Vite 代理（见 `frontend/vite.config.ts`）：

  - `/api` → `http://127.0.0.1:8001`

前端调用示例：

- `POST /api/v1/auth/dingtalk/login`

### 三、前端页面与登录流程

#### 1. 页面结构

- `LoginEntry.vue`：登录入口页（应用启动页）
- `HomeView.vue`：登录后首页

#### 2. 页面启动流程

1. 应用启动进入 `LoginEntry.vue`
2. 判断是否在钉钉环境（通过 User-Agent 和 `window.dd`）
3. 如果在钉钉环境：
   - 调用 `dd.runtime.permission.requestAuthCode` 获取 `authCode`
   - 调用后端 `/api/v1/auth/dingtalk/login`
   - 接收 JWT 和用户信息，保存到 Pinia + `localStorage`
   - 跳转到 `/home`
4. 如果不在钉钉环境（本地开发场景）：
   - 显示“本地开发模式登录”按钮
   - 点击按钮使用固定 `authCode` 调用后端，完成同样的 JWT 登录流程

### 四、钉钉配置说明

- **后端**：仅使用 `DINGTALK_APP_KEY`、`DINGTALK_APP_SECRET`（来自钉钉开放平台「应用凭证」），用于调用 `gettoken`、`getuserinfo`、`user/get`。**不读取 corpId**。
- **前端**：`dd.runtime.permission.requestAuthCode({ corpId })` 中的 `corpId` 由前端传入，当前在 `LoginEntry.vue` 中为占位 `YOUR_CORP_ID`，需改为企业真实 corpId（钉钉管理后台 / 开放平台可查）。corpId 不写在后端 `.env`。

#### 钉钉权限（同步必需）

全员同步需要开通并授权以下 scope（否则按部门拉人会报 60011）：

- `qyapi_get_department_member`

### 五、后续扩展建议

- 使用 Alembic 做数据库迁移管理
- 完善钉钉用户/部门信息同步逻辑（部门全路径、异常重试、限流等）
- 为前端增加实际的行政应用功能模块（如审批、用车、会议室预定等）

### 六、钉钉配置与联调说明

#### 1. 钉钉微应用后台配置

在钉钉开放平台的企业微应用配置中，需要注意以下项目：

- **应用首页地址**：指向前端部署地址（例如通过 Nginx 暴露的 `https://your-domain.com/`）  
- **JSAPI 可信域名**：必须包含前端访问域名，例如：
  - `your-domain.com`
  - 本地联调通过内网穿透时使用的域名（如 `xxx.ngrok.io`）
- **登录及回调相关重定向域名**：如果后续使用 OAuth/扫码等方式，需要将后端暴露域名或网关域名配置在此处。

后端中使用的是钉钉开放平台的：

- `https://oapi.dingtalk.com/gettoken`
- `https://oapi.dingtalk.com/topapi/v2/user/getuserinfo`
- `https://oapi.dingtalk.com/topapi/v2/user/get`

请在 `.env` 中正确配置：

- `DINGTALK_APP_KEY`
- `DINGTALK_APP_SECRET`

并重启后端。

#### 2. JSAPI 安全域名

前端通过钉钉 JS SDK (`dd.runtime.permission.requestAuthCode`) 获取 `authCode`，此操作依赖钉钉后台中配置的 **JSAPI 安全域名**：

- 必须与前端实际访问的域名一致（包括端口是否省略）；
- 若使用 `https://xxx.ngrok.io` 做本地联调，需要将该域名添加到 JSAPI 安全域名列表；
- 域名前不要带路径，仅填写域名部分，例如：
  - ✅ `xxx.ngrok.io`
  - ❌ `xxx.ngrok.io/app/one-code`

#### 3. 重定向域名

如果后续使用 OAuth 授权或扫码登录，需要在钉钉后台的**重定向域名**中配置：

- 后端或网关暴露出去的域名，例如 `api.your-domain.com`；
- 同样不包含路径，仅为域名本身。

当前项目中钉钉登录是通过 JSAPI 的 `authCode` 与后端接口配合完成的，暂未使用重定向 URL，但建议提前规划好后端域名，避免后续变更。

#### 4. 使用 ngrok / 内网穿透进行联调

当需要在真实钉钉客户端内联调本地环境时，可以：

1. 使用 ngrok 或类似工具，将本地前端端口（例如 `http://127.0.0.1:5173`）映射到公网域名，例如：

   ```bash
   ngrok http 5173
   ```

2. 记下 ngrok 分配的域名，如 `https://abc123.ngrok.io`，在钉钉后台：
   - 将 `abc123.ngrok.io` 配置到 **JSAPI 安全域名**；
   - 将相同或相关域名配置到需要的重定向域名位置（如果有）。

3. 确保前端访问地址与钉钉配置的域名一致，例如在浏览器和钉钉中都使用 `https://abc123.ngrok.io` 打开微应用。

4. 后端可以继续本地运行并通过代理或单独的 ngrok 通道暴露出来（如 `http://127.0.0.1:8001` → `https://api-abc123.ngrok.io`），并在前端的 Vite 代理或 Nginx 中指向正确的后端地址。

这样可以在不将服务正式发布到生产环境的前提下，完成真实钉钉客户端下的登录联调。

---

### 七、钉钉联调最小必填配置清单

#### 后端 `backend/.env`（从 `backend/.env.example` 复制后修改）

| 变量 | 必填 | 说明 |
|------|------|------|
| `JWT_SECRET` | 是 | JWT 签名密钥，任意足够长的随机字符串 |
| `DATABASE_URL` | 否 | 不填则使用 SQLite（`backend/admin_yimatong.db`）；正式环境填 PostgreSQL 连接串 |
| `DINGTALK_APP_KEY` | 钉钉登录时必填 | 钉钉开放平台 → 应用 → 应用凭证 → AppKey |
| `DINGTALK_APP_SECRET` | 钉钉登录时必填 | 同上 → AppSecret（勿泄露、勿提交仓库） |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 否 | 默认 60，JWT 过期分钟数 |
| `APP_NAME` / `API_V1_PREFIX` | 否 | 有默认值 |
| `ENVIRONMENT` | 否 | 用于调试接口展示，默认 development |

- **仅本地 dev-login**：只需 `JWT_SECRET`（可不配 `DATABASE_URL`，自动用 SQLite）。
- **真实钉钉登录**：在上述基础上必须正确配置 `DINGTALK_APP_KEY`、`DINGTALK_APP_SECRET`，并重启后端。

#### 前端（钉钉环境内打开微应用时）

- 在钉钉后台配置 **JSAPI 安全域名**（与前端访问域名一致，如 ngrok 域名）。
- 在 `LoginEntry.vue` 中将 `getAuthCode("YOUR_CORP_ID")` 的 `YOUR_CORP_ID` 改为本企业的 corpId（后端不参与 corpId，无需在 `.env` 配置）。

#### 调试接口

- `GET /api/v1/debug/dingtalk-config`：返回 `has_app_key`、`has_app_secret`、`base_url`、`environment`，不返回 secret 明文，用于排错。

