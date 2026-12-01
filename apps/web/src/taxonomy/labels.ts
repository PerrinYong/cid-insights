const domainLabels: Record<string, string> = {
  ai_tools: 'AI 工具',
  content_creation: '内容创作',
  developer_tools: '开发工具',
  education: '教育学习',
  productivity: '效率工具',
  media_processing: '媒体处理',
  life_services: '生活服务',
  social_entertainment: '社交娱乐',
  game_tools: '游戏工具',
  marketing_growth: '营销增长',
  other: '其他',
  unknown: '待判断',
}

const productFormLabels: Record<string, string> = {
  web: 'Web',
  desktop: '桌面端',
  mobile: '移动端',
  browser_extension: '浏览器扩展',
  plugin: '插件',
  cli: 'CLI',
  api: 'API',
  library: '代码库',
  unknown: '待判断',
}

const statusLabels: Record<string, string> = {
  active: '已上线',
  developing: '开发中',
  closed: '已关闭',
  unknown: '状态未知',
}

const aiRoleLabels: Record<string, string> = {
  none: '无',
  assistive: '辅助',
  core: '核心',
  agentic: 'Agent 工作流',
  unknown: '待判断',
}

const capabilityLabels: Record<string, string> = {
  speech_to_text: '语音转文字',
  ai_rewrite: 'AI 改写',
  cross_app_input: '跨应用输入',
  translation: '翻译',
  voice_qa: '语音问答',
  generation: '生成',
  search: '搜索',
  filtering: '筛选',
  editing: '编辑',
  conversion: '转换',
  compression: '压缩',
  extraction: '提取',
  aggregation: '聚合',
  synchronization: '同步',
  backup: '备份',
  automation: '自动化',
  monitoring: '监控',
  analysis: '分析',
  structured_research: '结构化研究',
  evidence_linking: '证据关联',
  visualization: '可视化',
  collaboration: '协作',
  publishing: '发布',
  deployment: '部署',
  debugging: '调试',
  privacy_protection: '隐私保护',
  other: '其他',
  unknown: '待判断',
}

const technologyLabels: Record<string, string> = {
  javascript: 'JavaScript',
  typescript: 'TypeScript',
  python: 'Python',
  rust: 'Rust',
  go: 'Go',
  java: 'Java',
  kotlin: 'Kotlin',
  swift: 'Swift',
  vue: 'Vue',
  react: 'React',
  svelte: 'Svelte',
  nextjs: 'Next.js',
  nuxt: 'Nuxt',
  nodejs: 'Node.js',
  django: 'Django',
  fastapi: 'FastAPI',
  tauri: 'Tauri',
  electron: 'Electron',
  flutter: 'Flutter',
  react_native: 'React Native',
  sqlite: 'SQLite',
  postgresql: 'PostgreSQL',
  mysql: 'MySQL',
  redis: 'Redis',
  docker: 'Docker',
  webassembly: 'WebAssembly',
  ocr: 'OCR',
  ffmpeg: 'FFmpeg',
  unknown: '待判断',
}

const humanNeedLabels: Record<string, string> = {
  productivity_and_efficiency: '效率与生产力',
  learning_and_growth: '学习与成长',
  creativity_and_expression: '创造与表达',
  communication_and_connection: '沟通与连接',
  economic_activity_and_livelihood: '经济活动与生计',
  safety_and_privacy: '安全与隐私',
  health_and_wellbeing: '健康与福祉',
  convenience_and_access: '便利与可获得性',
  entertainment_and_recreation: '娱乐与休闲',
  identity_and_belonging: '身份与归属',
  accessibility_and_inclusion: '无障碍与包容',
  other: '其他',
  unknown: '待判断',
}

const technicalDomainLabels: Record<string, string> = {
  application_software: '应用软件',
  developer_experience: '开发者体验',
  data_processing: '数据处理',
  artificial_intelligence: '人工智能',
  media_processing: '媒体处理',
  security_and_privacy: '安全与隐私',
  systems_and_infrastructure: '系统与基础设施',
  networking_and_communication: '网络与通信',
  automation_and_integration: '自动化与集成',
  hardware_and_iot: '硬件与物联网',
  other: '其他',
  unknown: '待判断',
}

const technicalLayerLabels: Record<string, string> = {
  user_experience: '用户体验层',
  application: '应用层',
  automation_orchestration: '自动化与编排层',
  service_and_api: '服务与 API 层',
  data: '数据层',
  ai_model: 'AI 模型层',
  runtime_and_platform: '运行时与平台层',
  infrastructure_and_operations: '基础设施与运维层',
  security: '安全层',
  hardware: '硬件层',
  cross_layer: '跨层',
  unknown: '待判断',
}

const dimensionLabels: Record<string, Record<string, string>> = {
  primary_domain: domainLabels,
  product_form: productFormLabels,
  ai_role: aiRoleLabels,
  status: statusLabels,
  source_board: {
    general: '普通用户版',
    developer: '程序员版',
    game: '游戏版',
    archive: '历史归档',
  },
  target_user: {
    general_users: '普通用户',
    developers: '开发者',
    content_creators: '内容创作者',
    students: '学生',
    designers: '设计师',
    merchants: '商家',
    marketers: '营销人员',
    small_teams: '小团队',
    unknown: '待判断',
  },
  primary_jtbd: {
    voice_input_and_rewrite: '语音输入与改写',
    generate_content: '生成内容',
    edit_content: '编辑内容',
    search_information: '搜索信息',
    compare_projects: '比较项目',
    organize_knowledge: '组织知识',
    manage_tasks: '管理任务',
    automate_workflow: '自动化工作流',
    convert_files: '转换文件',
    process_media: '处理媒体',
    analyze_data: '分析数据',
    build_software: '构建软件',
    debug_software: '调试软件',
    deploy_software: '部署软件',
    monitor_systems: '监控系统',
    learn_skill: '学习技能',
    collaborate: '协作',
    communicate: '沟通',
    market_product: '推广产品',
    manage_business: '经营业务',
    entertain: '娱乐',
    other: '其他',
    unknown: '待判断',
  },
  delivery_mode: {
    cloud: '云端',
    local_first: '本地优先',
    offline: '离线',
    self_hosted: '自托管',
    hybrid: '混合',
    unknown: '待判断',
  },
  capability: capabilityLabels,
  human_need: humanNeedLabels,
  technical_domain: technicalDomainLabels,
  technical_layer: technicalLayerLabels,
  technology: technologyLabels,
  pricing_model: {
    free: '免费', freemium: '免费增值', one_time: '一次性付费', subscription: '订阅',
    usage_based: '按用量付费', open_source: '开源', donation: '捐赠', advertising: '广告', unknown: '待判断',
  },
  monetization_status: {
    commercial: '商业化', non_commercial: '非商业化', pre_commercial: '商业化准备阶段',
    monetized: '已商业化', planned: '计划商业化', not_monetized: '暂未商业化', unknown: '待判断',
  },
  open_source: { yes: '开源', no: '闭源', partial: '部分开源', unknown: '待判断' },
}

const dimensionNameLabels: Record<string, string> = {
  primary_domain: '主领域',
  product_form: '产品形态',
  ai_role: 'AI 角色',
  status: '项目状态',
  source_board: '来源板面',
  target_user: '目标用户',
  primary_jtbd: '用户任务',
  delivery_mode: '交付方式',
  capability: '核心能力',
  human_need: '人类需要',
  technical_domain: '技术范畴',
  technical_layer: '技术层级',
  technology: '明确技术',
  pricing_model: '定价模式',
  monetization_status: '商业化状态',
  open_source: '开源状态',
}

const claimKindLabels: Record<string, string> = {
  source_fact: '来源事实',
  code_fact: '代码证据',
  structured_extraction: '结构化提取',
  reasoned_inference: '分析推断',
  editorial_interpretation: '编辑洞察',
}

export function labelDimension(dimension: string): string {
  return dimensionNameLabels[dimension] ?? dimension
}

export function labelDimensionValue(dimension: string, value: string): string {
  return dimensionLabels[dimension]?.[value] ?? value
}

export function labelClaimKind(kind: string): string {
  return claimKindLabels[kind] ?? kind
}

export function labelSimilaritySignal(signal: string): string {
  const commonTaskPrefix = '共同任务：'
  if (signal.startsWith(commonTaskPrefix)) {
    return `${commonTaskPrefix}${labelDimensionValue('primary_jtbd', signal.slice(commonTaskPrefix.length))}`
  }

  const commonDomainPrefix = '共同领域：'
  if (signal.startsWith(commonDomainPrefix)) {
    return `${commonDomainPrefix}${labelDimensionValue('primary_domain', signal.slice(commonDomainPrefix.length))}`
  }

  return signal
}

export function installPresentationLabels(registry: {
  dimension_names: Record<string, string>
  value_labels: Record<string, Record<string, string>>
}): void {
  Object.assign(dimensionNameLabels, registry.dimension_names)
  for (const [dimension, labels] of Object.entries(registry.value_labels)) {
    dimensionLabels[dimension] = {
      ...(dimensionLabels[dimension] ?? {}),
      ...labels,
    }
  }
}
