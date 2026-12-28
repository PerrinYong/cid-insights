export const directory = 'https://github.com/1c7/chinese-independent-developer'
export const github = 'https://github.com/PerrinYong'
export const blog = 'https://perrinyong.com/'

export const aboutZh = {
  page: {
    heading: '关于 CID Insights',
    title: '中国独立开发者洞察的定位、数据来源与维护人',
    description: '中国独立开发者洞察（CID Insights）把分散在社区名录里的项目整理成可检索、可比较的产品分析。你可以从一个具体需求出发，找到已有的解决方案，再沿着趋势和报告回到原始资料。',
    exclude: false,
  },
  value: '从一个问题开始',
  example: '比如，你想做一款给视频创作者用的工具。搜索“字幕”，看看哪些产品在做语音转写，哪些在处理翻译、校对或时间轴同步。同样写着“自动字幕”，它们帮创作者省下的可能是不同环节的时间。',
  follow: '在趋势分析里，你可以比较不同时期收录的项目，再打开报告里的代表项目，核对开发者实际提供了哪些功能。',
  links: [
    { path: '/projects?q=字幕', label: '查找字幕工具' },
    { path: '/analytics/trends', label: '查看趋势' },
    { path: '/reports', label: '阅读分析报告' },
  ],
  source: '数据从哪里来',
  origin: '项目线索主要来自 1c7 维护的中国独立开发者社区名录。CID Insights 独立整理和分析这些公开资料，与上游名录没有隶属或官方合作关系。',
  method: 'AI 辅助阅读项目介绍、产品网站和公开代码仓库，梳理目标用户、使用场景与技术实现。程序按统一口径统计，AI 再结合统计结果和项目证据解释变化。',
  limits: '收录时间记录的是项目进入名录的时间，可能晚于产品上线。图表中的占比只描述收录样本，不能据此推算市场份额或真实用户规模。',
  author: '构建与维护',
  name: '石心（Perrin Yong）',
  bio: '跨平台软件工程师与产品构建者，专注于开发者工具和可靠的 AI Agent 系统。他独立构建并维护 CID Insights，负责从公开资料整理、分析流程到网站的设计与开发。',
  blogLabel: '石心的博客 · perrinyong.com',
}

export const aboutEn: typeof aboutZh = {
  page: {
    heading: 'About CID Insights',
    title: 'About the project, its sources and its maintainer',
    description: 'Chinese Independent Developer Insights (CID Insights) helps you explore products built by independent developers in China. Start with a problem, compare how different tools solve it and trace a finding back to the original projects.',
    exclude: false,
  },
  value: 'Start with a question',
  example: 'Suppose you want to build a tool for video creators. Search for subtitles and compare the work each product takes on. One transcribes speech, another translates captions, and a third helps editors align text with the video.',
  follow: 'Compare listings across time in Trends. Then follow the examples in a report to see which features the developers actually describe.',
  links: [
    { path: '/projects?q=字幕', label: 'Find subtitle tools (字幕)' },
    { path: '/analytics/trends', label: 'Explore trends' },
    { path: '/reports', label: 'Read reports' },
  ],
  source: 'Where the data comes from',
  origin: 'Most projects come from a community directory of Chinese independent developers maintained by 1c7. CID Insights is an independent research project with no official affiliation with the directory.',
  method: 'AI helps review project descriptions, product websites and public repositories to identify audiences, workflows and technologies. Software calculates the statistics using consistent definitions. AI then draws on those figures and project evidence to explain changes.',
  limits: 'A listing date tells you when a project entered the directory. The product may have launched earlier. Percentages describe the listed sample and cannot establish market share or audience size.',
  author: 'Built and maintained by',
  name: 'Perrin Yong (石心)',
  bio: 'Perrin is a cross-platform software engineer and product builder focused on developer tools and reliable AI agent systems. He built and maintains CID Insights, from the research workflow to the reading experience.',
  blogLabel: 'Perrin’s blog · perrinyong.com',
}
