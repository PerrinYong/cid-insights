# JetBrains Maple Mono

JetBrains Maple Mono: 一只基于 Github Workflows (Bash) 的 JetBrains Mono + Maple Mono 合成字体。

适用平台: Any

## 字形特征

- 完美融合，Maple Mono 补充 JetBrains Mono 中日字形空缺
- 高可读性，等宽无衬线，中英文 2:1 宽完美对齐
- 丰富字重，智能连字，Nerd Font，Hints 原生支持
- 实时更新，构建合成优化发布全流程自动化

## 下载哪个

发布文件按 JetBrainsMapleMono-[NF/XX]-[NR/XX]-[NL/XX]-[HT/XX].zip 的格式命名。

NF 表示 Nerd Font；NR 表示 CN Narrow；NL 表示 No Ligatures；HT 表示 Hinted。

## 脚本流程

每 5 - 30 分钟自动向上游 JetBrains Mono 与 Maple Mono 存储库检查 Release 和 Commit 更新。如有更新则构建、合成字体，并执行字体优化流程；成功后发布到 Github Release。

## 开源协议

OFL-1.1
