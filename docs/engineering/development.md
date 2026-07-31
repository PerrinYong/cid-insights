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

RDS 开发变量统一使用 `CID_RDS_*`。无 `CID_RDS_DSN` 时，本地测试和编译不连接数据库；
生产环境应设置 `CID_RDS_REQUIRED=true`，避免误跳过持久化。迁移、同步和状态检查分别执行：

```powershell
.\scripts\cid-insights.ps1 -Phase DatabaseMigrate
.\scripts\cid-insights.ps1 -Phase DatabaseSync
.\scripts\cid-insights.ps1 -Phase DatabaseStatus
```

数据库结构和安全配置见 [RDS 数据存储](../data/rds-storage.md)。

API 本地开发需要额外配置 `CID_API_WRITE_TOKEN` 和 `CID_API_CORS_ORIGINS`。Web 设置
`VITE_CID_API_BASE_URL=http://127.0.0.1:8080` 后读取 API；不设置时使用本地 Serving
回退数据。任何 `VITE_*` 变量都会进入浏览器构建，禁止把写 Token 或 RDS DSN 放入其中。

## 3. 功能变更流程

1. 确认对应用户任务和产品范围；
2. 完成功能方案；
3. 确认数据契约和版本影响；
4. 编写测试或最小回归夹具；
5. 实现最小垂直切片；
6. 验证数据、界面和文档；
7. 记录迁移、已知问题和回滚方式。

## 4. 数据规则变更

解析、身份、标签、统计和质量规则变更必须说明：

- 原因；
- 受影响记录；
- 版本变化；
- 是否需要全量重算；
- 前后结果比较；
- 发布兼容性。

## 5. 前端变更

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

## 6. 代码质量

当前统一工具链：

- Python：Ruff lint、Ruff format、Pytest；
- Web：Vue TypeScript 检查、Vitest、Vite 生产构建；
- 契约：Pydantic JSON Schema 与生成的 TypeScript 类型；
- 存储：Psycopg 3、版本化 SQL Migration 和 RDS 同步回归测试；
- 根目录提供 `check`、`test`、`build` 等统一脚本；
- CI 和本地使用相同命令；
- Python 依赖由 `pyproject.toml` 声明、`uv.lock` 固定，CI 使用 `--locked`
  拒绝未同步的依赖解析；Web 依赖由 `package-lock.json` 固定。
- `pip install -e ".[dev]"` 仍可用于临时开发环境，但正式 CI 和调度环境应消费
  `uv.lock`，确保契约生成与 DuckDB/Parquet 行为可复现。

Pyright、ESLint、Prettier、Testing Library 和 Playwright 只在出现对应真实检查需求时引入，不作为当前已安装能力描述。

## 7. 文档同步

以下变化必须更新文档：

- 页面或用户流程；
- 数据字段或口径；
- 标签；
- 环境变量；
- CLI；
- 发布方式；
- 已知限制；
- 项目边界。

## 8. 产品预览截图

README 中的产品预览必须来自当前已发布数据，不能保留与数据摘要冲突的旧截图。发布数据或
核心页面发生可见变化后，在仓库根目录执行：

```powershell
npm --prefix apps/web run capture:previews
```

该命令先完成生产构建，再以固定的 1440 × 900 视口启动本地预览，使用当前数据版本自动选择
一个已审核项目，并更新 `docs/assets/product-preview/` 中的首页、项目浏览和项目详情截图。
同时生成的 `manifest.json` 记录数据版本、来源 revision、详情样本的 Agent / 模型来源、
视口、文件大小和 SHA-256。统一 Verify 和 CI 会运行 `npm run test:previews`；数据已经更新
但截图未同步、截图被意外修改或尺寸不正确时会阻止通过。提交前仍应逐张进行视觉检查；
截图只是 README 的效果预览，不替代桌面端、移动端和可访问性回归。
