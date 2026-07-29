# touch-fish

在终端(cmd / PowerShell / macOS / Linux)里摸鱼。支持知乎、V2EX、虎扑、NGA、Linux.do、股票自选，统一「列表 → 详情」交互，全程方向键浏览，界面就画在当前终端窗口里。

## 安装

```bash
# 直接运行（无需安装）
npx moyu-fish

# 或全局安装
npm install -g moyu-fish
moyu
```

安装 npm 包时不会预先下载股票扩展时段抓取依赖；首次进入股票模块并触发美股扩展时段抓取时，程序会优先尝试本地 Python `yfinance` WebSocket 子进程，失败后再回退到现有 Yahoo 方案。

## 使用

启动后是平台选择列表，方向键选择平台、回车进入。V2EX、虎扑或股票无需 cookie；知乎、NGA、Linux.do 需要 cookie，首次进入会要求粘贴对应站点的 Cookie，验证通过后保存到本地配置。

## 多平台

支持知乎、V2EX、虎扑、NGA、Linux.do、股票自选，统一「列表 → 详情」交互。论坛帖子的主楼与楼层回复拼成一页正文，可整页滚动。

股票自选无需 cookie。进入 `/stock` 后可添加 A 股或美股；列表展示实时价格与涨跌幅，默认每 60 秒自动轮询一次。

## 配置

Cookie 明文保存在：

- macOS：`~/Library/Application Support/touch-fish/config.toml`
- Linux：`~/.config/touch-fish/config.toml`
- Windows：`%APPDATA%\touch-fish\config.toml`

## 实现说明

- 终端界面：`ratatui` + `crossterm`；异步：`tokio`；HTTP：`reqwest`。
- 知乎接口的 `x-zse-96` 签名使用 `rquickjs` 在 Rust 里执行生成。

仅供学习与个人使用。请遵守知乎的使用条款，不要高频请求。
