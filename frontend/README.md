# 中国独立开发者洞察 - 前端界面

一个基于 Vue 3 + Vite + TailwindCSS 的轻量级展示平台，用于展示中国独立开发者项目的分析结果。

## 功能特点

- 首页概览：项目介绍、月度趋势和 AI 项目占比
- 标签分布：项目领域、目标用户、使用场景、技术栈分布可视化
- 趋势分析：多维度趋势图表，包括领域、用户、技术栈等
- 项目列表：所有分析项目的详情、标签和技术栈展示
- 响应式设计：适配桌面和移动设备
- 简洁现代的 UI 设计
- 集成数据可视化

## 技术栈

- **Vue 3**：渐进式 JavaScript 框架
- **Vite**：现代前端构建工具
- **TailwindCSS**：实用工具优先的 CSS 框架
- **Chart.js & Vue-ChartJS**：强大的图表库
- **Vue Router**：Vue.js 的官方路由管理器

## 安装和运行

### 前提条件

- Node.js (>=12.0.0)
- npm 或 yarn

### 安装依赖

```bash
cd frontend
npm install
# 或
yarn install
```

### 开发模式运行

```bash
npm run dev
# 或
yarn dev
```

访问 `http://localhost:3000` 查看应用。

### 打包构建

```bash
npm run build
# 或
yarn build
```

构建完成后，生成的文件将位于 `dist` 目录中。

### 预览打包结果

```bash
npm run serve
# 或
yarn serve
```

## 项目结构

```
frontend/
├── public/            # 静态资源
├── src/
│   ├── assets/        # 样式和资源文件
│   ├── components/    # 可复用组件
│   │   ├── charts/    # 图表组件
│   │   └── layout/    # 布局组件
│   ├── views/         # 页面视图
│   ├── router/        # 路由配置
│   ├── App.vue        # 根组件
│   └── main.js        # 入口文件
├── index.html         # HTML 模板
├── package.json       # 依赖和脚本
├── tailwind.config.js # TailwindCSS 配置
└── vite.config.js     # Vite 配置
```

## 自定义配置

如需定制，可以修改以下文件：

- **tailwind.config.js**：调整颜色、字体和其他设计元素
- **vite.config.js**：修改端口、代理设置等
- **router/index.js**：添加或修改路由

## 数据集成

数据来源于 JSON 文件，位于 `data/latest/stats` 目录。在实际部署中，您可以替换为 API 调用从后端获取数据。

## 贡献者

- [您的名字]

## 许可证

[MIT License](LICENSE) 