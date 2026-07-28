import type { OverviewMetric, ProjectSummary, ReportSummary } from '@/types/presentation'

export const frameworkDemoMetadata = {
  generatedAt: '2026-07-29 02:30 CST',
  dataVersion: 'framework-demo-2026.07.29',
  notice: '当前页面使用框架演示数据，仅用于验证信息层级、交互和视觉，不代表真实生态结论。',
}

export const overviewMetrics: OverviewMetric[] = [
  { label: '规范项目', value: '1,248', context: '去重后的项目记录', tone: 'ink' },
  { label: '本周新增', value: '28', context: '较前一周 +6', tone: 'blue' },
  { label: '分析覆盖率', value: '94.2%', context: '1,176 / 1,248', tone: 'blue' },
  { label: '证据覆盖率', value: '87.6%', context: '关键结论可追溯', tone: 'gold' },
  { label: '待复核', value: '12', context: '3 项阻断发布', tone: 'gold' },
]

export const projectSummaries: ProjectSummary[] = [
  {
    id: 'local-agent-desk',
    name: 'Local Agent Desk',
    summary: '面向需要隐私控制的知识工作者，通过本地 Agent 工作流自动整理文件与重复任务。',
    whyItMatters: '它把“本地运行”从技术配置转化为清晰的产品承诺，并把复杂能力收束为可观察的任务队列。',
    domain: '效率工具',
    form: '桌面端',
    aiRole: 'Agentic',
    status: '已上线',
    analysisState: 'verified',
    collectedOn: '2026-07-29',
    mechanisms: ['本地优先', 'Agent 工作流', '任务队列'],
    takeaways: ['用可观察状态降低 Agent 黑盒感', '把隐私边界写进主流程'],
    evidenceCount: 5,
    inferenceCount: 1,
  },
  {
    id: 'voice-flow',
    name: 'Voice Flow',
    summary: '面向开发者和创作者，通过系统级语音输入减少长文本录入和上下文切换。',
    whyItMatters: '语音不只是输入方式，而是把高频表达任务嵌入现有工具的低摩擦入口。',
    domain: '内容创作',
    form: '桌面端',
    aiRole: '辅助',
    status: '开发中',
    analysisState: 'verified',
    collectedOn: '2026-07-28',
    mechanisms: ['语音转写', '全局快捷键', '上下文润色'],
    takeaways: ['入口比功能列表更影响使用频率', '将 AI 隐藏在既有工作流中'],
    evidenceCount: 4,
    inferenceCount: 2,
  },
  {
    id: 'tiny-monitor',
    name: 'Tiny Monitor',
    summary: '面向小团队，通过自托管的轻量监控与通知降低维护多个线上服务的成本。',
    whyItMatters: '它选择一个明确的资源约束，把企业监控中最常用的闭环压缩成独立开发者可维护的产品。',
    domain: '开发工具',
    form: 'Web',
    aiRole: '无',
    status: '已上线',
    analysisState: 'review',
    collectedOn: '2026-07-27',
    mechanisms: ['自托管', '状态监控', '异常通知'],
    takeaways: ['用明确约束建立轻量定位', '围绕异常闭环组织信息'],
    evidenceCount: 3,
    inferenceCount: 2,
  },
]

export const monthlyProjectTrend = [
  ['2025-08', 56, 12],
  ['2025-09', 61, 14],
  ['2025-10', 58, 15],
  ['2025-11', 67, 18],
  ['2025-12', 62, 17],
  ['2026-01', 71, 22],
  ['2026-02', 65, 21],
  ['2026-03', 78, 28],
  ['2026-04', 83, 31],
  ['2026-05', 80, 33],
  ['2026-06', 91, 40],
  ['2026-07', 88, 43],
]

export const domainProjectRanking = [
  ['开发工具', 218],
  ['效率工具', 184],
  ['内容创作', 156],
  ['AI 工具', 143],
  ['媒体处理', 112],
  ['教育学习', 78],
]

export const userTaskMatrix = {
  users: ['开发者', '创作者', '普通用户', '学生', '小团队'],
  tasks: ['自动化', '生成内容', '管理知识', '处理文件', '监控服务'],
  values: [
    [0, 0, 42],
    [1, 0, 18],
    [2, 0, 9],
    [3, 0, 6],
    [4, 0, 31],
    [0, 1, 12],
    [1, 1, 47],
    [2, 1, 21],
    [3, 1, 18],
    [4, 1, 8],
    [0, 2, 27],
    [1, 2, 32],
    [2, 2, 39],
    [3, 2, 41],
    [4, 2, 35],
    [0, 3, 19],
    [1, 3, 24],
    [2, 3, 51],
    [3, 3, 16],
    [4, 3, 11],
    [0, 4, 37],
    [1, 4, 4],
    [2, 4, 7],
    [3, 4, 2],
    [4, 4, 44],
  ],
}

export const reportSummaries: ReportSummary[] = [
  {
    type: '日报',
    title: '7 月 29 日新增项目观察',
    description: '从新增项目中识别本地优先、语音入口与轻量自托管三个产品机制。',
    period: '2026-07-29',
    status: '框架样稿',
  },
  {
    type: '周报',
    title: '第 31 周：开发者正在把 AI 嵌入已有入口',
    description: '观察新增项目的用户任务、产品形态和 Agent 角色分布。',
    period: '2026-W31',
    status: '框架样稿',
  },
  {
    type: '专题',
    title: '本地优先不是部署方式，而是产品边界',
    description: '以代表项目解释本地处理、自托管和离线能力如何改变产品设计。',
    period: '专题',
    status: '待编辑',
  },
]
