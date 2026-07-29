# Invoice-Downloader

## 一句话说明

面向个人职场报销用户，通过 Windows 本地应用从 QQ 或 163 邮箱筛选发票，下载附件与链接票据，识别归档并生成 Excel 汇总。

## 它解决什么问题

电子发票散落在邮件正文、压缩附件和网页链接中，手工寻找、下载、命名、配对凭证和录入 Excel 容易漏项且重复。

## 谁会使用它

从 QQ 或 163 邮箱接收电子发票、需要在 Windows 上整理个人职场报销资料的用户。

## 产品如何解决问题

应用用只读 IMAP 获取邮件，经四层漏斗筛选后处理 PDF、OFD、XML 和链接票据，再用 OCR、视觉模型或本地规则提取字段。低置信度结果进入 Manual_Check，合格票据按规则归档并生成 Excel 清单。

## 核心能力

- 发票邮件分层筛选
- 附件、压缩包与链接票据恢复
- OCR 和视觉字段提取
- 发票与配套凭证撮合
- 本地分类、重命名和 Excel 汇总

## 与现有方式相比的差异

它覆盖从邮箱发现到报销清单的完整链路，并把确定性筛选、外部识别与人工复核分层，而不是对每封邮件直接调用模型。

## 值得独立开发者借鉴的地方

- 在昂贵或敏感的 AI 步骤前加入确定性过滤
- 对低置信度结果设置显式人工队列
- 明确展示凭据如何存储、哪些数据离开本机

## 限制与未知信息

当前限定 Windows、QQ 与 163 邮箱；外部视觉识别会发送发票图片。OCR 结果、报销和税务判断仍需人工复核，链接页面变化也可能中断自动恢复。

## 事实与推断

工作流、隐私边界和人工复核要求来自固定 README；技术依赖来自固定 requirements.release.txt。对分层自动化价值的描述属于编辑解释。

## 公开来源

- [固定版本 README](https://github.com/EthanYoQ/Invoice-Downloader/blob/7d35fbd8c0cf7775ae7dea6fc5621a0cfd2474cb/README.md)
- [固定版本发布依赖](https://github.com/EthanYoQ/Invoice-Downloader/blob/7d35fbd8c0cf7775ae7dea6fc5621a0cfd2474cb/requirements.release.txt)
