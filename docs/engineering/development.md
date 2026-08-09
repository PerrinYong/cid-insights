# 开发工作流

## 1. 目标开发环境

- Python 3.12+
- `pip` 或 `uv`
- Node.js 24 LTS
- npm

当前命令入口：

```powershell
uv sync --extra dev --locked
uv run python -m cid_insights export-schemas
uv run python -m cid_insights validate-bundle --directory tests/fixtures/analysis-bundle
uv run ruff check pipeline/src pipeline/tests apps/api/src apps/api/tests
uv run pytest

uv run uvicorn cid_insights_api.app:app --host 127.0.0.1 --port 8080

cd apps/web
npm ci
npm run test
npm run build
npm run dev
```

Owner 或 Agent 不需要记忆全部生产命令。使用
`.\scripts\cid-insights.ps1 -Phase Steps` 或 `-Phase Steps -Step <步骤>` 查询统一控制面；
完整映射见[日常操作](../operations/日常操作.md)。

GitHub Pages 使用仓库子路径构建，并为不支持路由重写的静态主机生成 `404.html`
回退。专用浏览器检查会模拟 Pages 对嵌套路由返回 HTTP 404 后仍由 Vue Router
恢复页面：

```powershell
$env:VITE_BASE_PATH = "/cid-insights/"
npm run build:pages
npm run test:pages
Remove-Item Env:VITE_BASE_PATH
```

个人博客子域名使用根路径 `/`；仓库子路径只用于 Pages 兼容性验证或备用托管。

## 2. 配置

- 使用 `.env.example` 说明变量；
- `.env` 和密钥不提交；
- 日志不得输出完整 token；
- 前端环境变量不得包含服务端凭据；
- 新增变量时同步更新示例、文档和验证逻辑。

MySQL 连接变量统一使用 `CID_MYSQL_*`。本地测试、分析和编译不连接数据库。下列数据库
命令只在 ECS、隔离的数据库开发环境或维护主机执行：

当前命令、PyMySQL 和 SQL Migration 面向 MySQL 8。生产实例已完成首次连接和项目数据装载；
新建环境、轮换凭据或调整网络时，仍须重新验证私网、白名单、TLS CA、最低权限账号和备份策略。

```powershell
.\scripts\cid-insights.ps1 -Phase DatabaseMigrate
.\scripts\cid-insights.ps1 -Phase DatabaseStatus
```

Migration 只初始化 Schema。启动 API 后，首次业务数据装载执行：

```powershell
.\scripts\cid-insights.ps1 -Phase SubmitCurrent
```

该步骤与日常发布都通过 `CID_API_*` 调用认证 API，不需要生产 Writer DSN。数据库结构和
安全配置见 [RDS 数据存储](../data/rds-storage.md)。

API 本地开发需要额外配置 `CID_API_WRITE_TOKEN` 和 `CID_API_CORS_ORIGINS`。Web 设置
`VITE_CID_API_BASE_URL=http://127.0.0.1:8080` 后读取 API；不设置时使用本地 Serving
回退数据。任何 `VITE_*` 变量都会进入浏览器构建，禁止把写 Token 或 RDS DSN 放入其中。

LLM 只在 Windows 工作站执行。Codex CLI 使用 `Analyze` / `AnalyzeLoop -ExecuteAgent`；
ChatGPT Desktop 常规并行任务使用 `DesktopWorkers`、稳定 Worker Pool 和滚动
`DesktopWorkerAdvance`，有界串行任务才使用 `DesktopAnalyze`。宏观分析的 `MacroResearch` 带
`-ExecuteAgent` 时走 CLI，省略时生成
`data/macro-runs/<macro-job-id>/agent-request.md`。项目研究同样使用
`data/runs/<run-id>/agent-request.md`；`data/owner/` 下的同名请求只是最近一次便捷别名。
两种界面共享同一 Prompt、Job、Schema、Attempt、去重和 Finalize 逻辑；Linux API / Web 服务不安装
LLM 运行时。

## 3. API 模块变更

API 代码按职责定位：

- 路由、中间件或异常映射：`apps/api/src/cid_insights_api/app.py`；
- 认证或 Store 依赖：`dependencies.py`；
- HTTP 请求/响应契约和完整性校验：`contracts.py`；
- 本地 Artifact 读取：`submission_artifacts.py`；
- 上传 CLI 和 HTTP 传输：`client.py`；
- 数据库查询、事务和回执：`store.py`；使用 MySQL 增量实体和 current Web projection。

修改 API 时至少运行：

```powershell
uv run ruff check apps/api
uv run ruff format --check apps/api
uv run pytest apps/api/tests
uv run python -m cid_insights_api.client --help
```

接口路径、方法、状态码和 `Idempotency-Key` 属于公共行为。重构必须扩展 OpenAPI 回归测试，
不能依靠人工判断“看起来等价”。新代码使用数据库无关的 `ApiStore`、当前适配器
`MySqlApiStore` 和 `load_*_submission`；未来 PostgreSQL 通过新增适配器实现，不预留类别名。

## 4. 功能变更流程

1. 确认对应用户任务和产品范围；
2. 完成功能方案；
3. 确认数据契约和版本影响；
4. 编写测试或最小回归夹具；
5. 实现最小垂直切片；
6. 验证数据、界面和文档；
7. 记录迁移、已知问题和回滚方式。

## 5. 数据规则变更

解析、身份、标签、统计和质量规则变更必须说明：

- 原因；
- 受影响记录；
- 版本变化；
- 是否需要全量重算；
- 前后结果比较；
- 发布兼容性。

## 6. 前端变更

每个页面至少验证：

- 首次加载；
- 成功数据；
- 空数据；
- 无筛选结果；
- 请求或解析错误；
- 部分数据和过期提示；
- 移动端；
- 键盘和焦点；
- 来源入口。

## 7. 代码质量

当前统一工具链：

- Python：Ruff lint、Ruff format、Pytest；
- Web：Vue TypeScript 检查、Vitest、Vite 生产构建；
- 契约：Pydantic JSON Schema 与生成的 TypeScript 类型；
- 存储：PyMySQL、版本化 Migration、增量同步和 Web Release 契约回归；
- 根目录提供 `check`、`test`、`build` 等统一脚本；
- CI 和本地使用相同命令；
- Python 依赖由 `pyproject.toml` 声明、`uv.lock` 固定，CI 使用 `--locked`
  拒绝未同步的依赖解析；Web 依赖由 `package-lock.json` 固定。
- `pip install -e ".[dev]"` 仍可用于临时开发环境，但正式 CI 和调度环境应消费
  `uv.lock`，确保契约生成与 DuckDB/Parquet 行为可复现。

Pyright、ESLint、Prettier、Testing Library 和 Playwright 只在出现对应真实检查需求时引入，不作为当前已安装能力描述。

## 8. 文档同步

以下变化必须更新文档：

- 页面或用户流程；
- 数据字段或口径；
- 标签；
- 环境变量；
- CLI；
- 发布方式；
- 已知限制；
- 项目边界。

## 9. 产品预览截图

README 产品预览是发布资料，不属于项目 Insight 日常生产。仅当核心页面实现、视觉系统或
公开发布样本发生有意义的可见变化，并准备更新公开材料时，在仓库根目录执行：

```powershell
npm --prefix apps/web run capture:previews
```

该命令先完成生产构建，再以固定的 1440 × 900 视口启动本地预览，使用当前数据版本自动选择
一个已审核项目，并更新 `docs/assets/product-preview/` 中的首页、项目浏览和项目详情截图。
同时生成的 `manifest.json` 记录数据版本、来源 revision、详情样本的 Agent / 模型来源、
视口、文件大小和 SHA-256。截图任务会触发 Web 构建，因此不得在每个 `Finalize`、每轮回填或
普通数据提交后自动执行。公开材料发布前应运行 `npm run test:previews` 并逐张视觉检查；
截图只是 README 的效果预览，不替代桌面端、移动端和可访问性回归。
