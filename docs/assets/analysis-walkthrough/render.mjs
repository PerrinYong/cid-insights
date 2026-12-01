// Documentation-only diagrams: read frozen production outputs; write this asset directory only.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { chromium } from '../../../apps/web/node_modules/playwright/index.mjs';

const out = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(out, '../../..');
const version = 'data-5d5e8ad8dc54b244a6bc';
const input = path.join(root, 'data/serving', version, 'analytics.json');
const bytes = fs.readFileSync(input);
const research = JSON.parse(bytes).research;
const obs = (id) => {
  const value = research.observations.find((r) => r.metric_id === id);
  assert(value, id);
  assert(Math.abs(value.count / value.denominator - value.value) < 1e-10, id);
  return value;
};
const comp = (id) => {
  const value = research.comparisons.find((r) => r.metric_id === `calendar_month.${id}.share`);
  assert(value, id);
  assert.equal(value.baseline_denominator, 265);
  assert.equal(value.recent_denominator, 569);
  assert.deepEqual(value.baseline_period_ids, ['2026-03', '2026-04', '2026-05']);
  assert.deepEqual(value.recent_period_ids, ['2026-06', '2026-07', '2026-08']);
  return value;
};
const auto = comp('capability.automation');
const web = comp('product_form.web');
const commercial = comp('monetization_status.commercial');
const privacy = comp('human_need.safety_and_privacy');
const aiComparison = comp('primary_domain.ai_tools');
const aiTrend = research.trends.find(r => r.trend_id === 'trend-calendar_month-primary_domain-ai_tools');
assert(aiTrend);
assert.equal(aiTrend.direction, 'increasing');
assert.equal(commercial.comparable, false);
const months = research.observations.filter(r => r.metric_id === 'calendar_month.primary_domain.ai_tools.share' && r.period.period_id >= '2026-03' && r.period.period_id <= '2026-08');
assert.equal(months.length, 6);
const ai = Object.fromEntries(['core', 'assistive', 'agentic', 'none', 'unknown'].map(k => [k, obs(`snapshot.ai_role.${k}.share`).count]));
const explicit = ai.core + ai.assistive + ai.agentic;
assert.equal(Object.values(ai).reduce((a, b) => a + b), 2905);
const domains = {productivity:'生产力', developer_tools:'开发者工具', ai_tools:'AI 工具', content_creation:'内容创作', media_processing:'媒体处理', education:'教育', social_entertainment:'社交娱乐', life_services:'生活服务', marketing_growth:'营销增长', game_tools:'游戏工具', other:'其他', unknown:'未知'};
const distribution = Object.entries(domains).map(([id, label]) => ({id, label, ...obs(`snapshot.primary_domain.${id}.share`)}));
assert.equal(distribution.reduce((s, r) => s + r.count, 0), 2905);
const matrix = research.matrices.find(m => m.cells.some(c => c.x_value === 'content_creators' && c.y_value === 'generate_content'));
assert(matrix);
const cell = (x, y) => { const v = matrix.cells.find(c => c.x_value === x && c.y_value === y); assert(v, `${x}/${y}`); return v; };
const focal = cell('content_creators', 'generate_content');
const p = value => `${(value * 100).toFixed(1)}%`;
const signed = value => `${value > 0 ? '+' : ''}${value.toFixed(1)}`;
const C = {ink:'#142D47', muted:'#536A81', blue:'#2264CB', light:'#EAF2FC', pale:'#F5F8FC', border:'#D8E3EE', gray:'#91A3B7', darkgray:'#526C87', white:'#FFFFFF'};
const esc = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const text = (x,y,s,size=24,color=C.ink,weight=400,anchor='start') => `<text x="${x}" y="${y}" fill="${color}" font-size="${size}" font-weight="${weight}" text-anchor="${anchor}">${esc(s)}</text>`;
const lines = (x,y,ss,size=23,color=C.muted,gap=36) => ss.map((s,i)=>text(x,y+i*gap,s,size,color)).join('');
const rect = (x,y,w,h,fill=C.white,stroke=C.border,r=16) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}" stroke="${stroke}"/>`;
const line = (x1,y1,x2,y2,color=C.border,width=2,dash='') => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${color}" stroke-width="${width}" ${dash ? `stroke-dasharray="${dash}"`:''}/>`;
const arrow = (x1,y1,x2,y2) => `<path d="M${x1} ${y1} L${x2} ${y2}" stroke="${C.blue}" stroke-width="3" fill="none" marker-end="url(#arrow)"/>`;
const card = (x,y,w,h,kicker,title,body) => rect(x,y,w,h)+text(x+24,y+39,kicker,18,C.blue,700)+text(x+24,y+82,title,w<=420?26:29,C.ink,700)+lines(x+24,y+124,body,w<=420?20.5:22);
const footer = (h, source='现有结果教学重绘 · 数据快照 2026-09-05 · 不是新增分析或线上截图') => line(48,h-63,1392,h-63)+text(48,h-28,source,18,C.muted);
const page = (number,title,subtitle,body,h=820) => `<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="${h}" viewBox="0 0 1440 ${h}" role="img" aria-label="${esc(title)}"><defs><marker id="arrow" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto"><path d="M0,0 L0,6 L8,3 z" fill="${C.blue}"/></marker></defs><style>text{font-family:'Microsoft YaHei','Noto Sans CJK SC',sans-serif}</style><rect width="1440" height="${h}" fill="${C.pale}"/>${text(48,45,`CID INSIGHTS  /  图解 ${number}`,18,C.blue,700)}${text(48,101,title,38,C.ink,700)}${text(48,146,subtitle,23,C.muted)}${body}${footer(h)}</svg>`;
const drawings = [];
const add = (name, svg) => drawings.push({name,svg});

add('01-pipeline', page('01','两次 LLM，一次程序统计：它们回答不同的问题','先认识一个项目，再测量整个样本，最后解释值得关注的变化。',
  card(48,208,290,278,'输入','公开项目资料',['名称、简介、链接','开发者、来源、收录时间','公开网页 / 代码证据'])+
  card(395,208,290,278,'第一次 LLM','它具体做什么？',['识别用户、任务与工作流','区分事实、推断和未知','写解释，同时选分类标签'])+
  card(742,208,290,278,'确定性程序','多少？怎样变化？',['项目去重 → 分组计数','计算占比、比较与趋势','冻结数值与图表数据'])+
  card(1089,208,303,278,'第二次 LLM','这些变化说明什么？',['读取冻结统计与代表项目','形成解释、反证和限制','每个结论绑定统计引用'])+
  arrow(344,340,389,340)+arrow(691,340,736,340)+arrow(1038,340,1083,340)+
  text(68,545,'原始记录',25,C.ink,700)+text(415,545,'单项目 Insight',25,C.ink,700)+text(762,545,'Analytics + 图表',25,C.ink,700)+text(1109,545,'Macro / Trend 报告',25,C.ink,700)+
  rect(48,593,1344,126,C.light)+text(74,636,'同一个项目，留下两种信息：',25,C.blue,700)+text(74,680,'标签让它能被计数；具体叙述与证据，让它不被压缩成几个抽象词。',27)
));

add('02-project', page('02','把 CrossTool 展开：标签背后是一条真实工作流','当前研究无法访问官网、未读到实现代码；下方功能与隐私承诺来自上游描述。',
  card(48,210,374,386,'原始陈述 · 不是独立实测','CrossTool',['跨境卖家的浏览器工具箱','52 个工具；免费、无需注册','商品视频压缩 / 图片转 PDF','成本计算；宣称零上传', '', '谁：Amazon / Shopify 等卖家','任务：处理商品素材与计算'])+
  arrow(438,393,499,393)+
  rect(522,207,870,116,C.light)+text(550,246,'具体工作流',22,C.blue,700)+text(550,292,'商品素材  →  浏览器内压缩 / 转档 / 计算  →  可用文件与结果',25)+
  rect(522,350,417,246)+text(548,390,'可统计的结构',27,C.ink,700)+lines(548,435,['领域：生产力','用户：商家；主任务：媒体处理','能力：压缩、转换、分析、隐私','交付：本地优先；形态：Web'],22)+
  rect(963,350,429,246)+text(989,390,'必须保留的证据边界',27,C.ink,700)+lines(989,435,['上游声明：52 个工具、零上传','推断：浏览器本地处理方式','未知：具体框架、算法、收入','不能推导：真实销量或隐私达标'],22)+
  rect(48,630,1344,90,C.light)+text(76,686,'输出不是“打完标签”：还要保留用户任务、能力、技术判断和可追溯的来源。',28)
));

let bars = '';
distribution.forEach((r,i)=>{
  const y=212+i*43;
  bars += text(205,y+23,r.label,22,C.ink,400,'end')+rect(225,y, r.count/650*860,29,r.id==='unknown'?C.gray:C.blue,'none',4)+text(240+r.count/650*860,y+23,`${r.count}  /  ${p(r.value)}`,21);
});
add('03-landscape', page('03','先看全貌：这 2,905 个项目主要在解决哪类问题？','主领域互斥，每项目计一次；全部类别均展示，条长编码项目数量。',
  [0,200,400,600].map(v=>line(225+v/650*860,194,225+v/650*860,730)+text(225+v/650*860,775,String(v),19,C.muted,400,'middle')).join('')+bars+text(1120,775,'单位：项目',19,C.muted),850));

let stack = ''; let start=60;
[[explicit,C.blue,'明确 AI'],[ai.none,C.darkgray,'明确非 AI'],[ai.unknown,C.gray,'未知']].forEach(([n,color,label])=>{
  const width=n/2905*1320;
  stack+=rect(start,237,width,110,color,'none',0)+text(start+width/2,280,label,25,C.white,700,'middle')+text(start+width/2,320,`${n} · ${p(n/2905)}`,23,C.white,400,'middle'); start+=width;
});
add('04-denominator', page('04','未知不是“没有”：同一分子，换分母会换答案','AI 角色为单选：核心 / 辅助 / Agent 合并为“明确 AI”；none 与 unknown 保持分开。',
  text(60,210,'所有合格项目  N = 2,905',25,C.ink,700)+stack+
  card(60,403,635,242,'主要口径 · 保留未知','在全部项目里，明确 AI 占多少？',[`${explicit} ÷ 2,905 = ${p(explicit/2905)}`,'分母包含 518 个未知项目。','这是可确认的标签占比，不是 AI 总量的真值。'])+
  card(723,403,657,242,'敏感性口径 · 排除未知','只在角色已知的项目里，占多少？',[`${explicit} ÷ ${2905-ai.unknown} = ${p(explicit/(2905-ai.unknown))}`,'分母换成角色已知项目，问题也变了。','不能把这个较高比例直接写成总体占比。'])+
  text(60,708,`字段覆盖率 = ${2905-ai.unknown} / 2,905 = ${p((2905-ai.unknown)/2905)}；有合格分析，不意味着每个字段都已知。`,26)
));

let pairs='';
for (const [col,r,label,max] of [[0,auto,'自动化能力',1],[1,web,'Web 产品形态',1]]) {
  const x=60+col*686;
  pairs+=rect(x,205,634,458)+text(x+24,246,label,30,C.ink,700);
  [['3—5 月',r.baseline_count,r.baseline_share,C.gray],['6—8 月',r.recent_count,r.recent_share,C.blue]].forEach(([period,n,share,color],i)=>{
    const y=308+i*130;
    pairs+=text(x+24,y,`${period}  ${n} / ${i?569:265}`,23)+rect(x+24,y+18,share/max*480,43,color,'none',4)+text(x+36+share/max*480,y+50,p(share),25,color,700);
  });
  pairs+=line(x+24,554,x+504,554)+text(x+24,583,'0%',19,C.muted)+text(x+504,583,p(max),19,C.muted,400,'end')+text(x+24,632,`数量 +${r.absolute_count_change} 项；占比 ${signed(r.share_change_pp)} 个百分点`,25,C.ink,700);
}
add('05-comparison', page('05','数量上升，占比却可以下降：先看分母有没有变','比较 2026 年 3—5 月（265 项）与 6—8 月（569 项）的新增收录样本；左右均为 0—100% 比例轴。',pairs+
  text(60,713,'Web 项目从 210 增至 371，但全部样本从 265 增至 569；所以 Web 在样本中的比例下降。',25)
));

let forest='';const fx=v=>400+(v+25)/50*900;
for (const t of [-20,-10,0,10,20]) forest+=line(fx(t),223,fx(t),479,t===0?C.gray:C.border, t===0?2:1,t===0?'6 5':'')+text(fx(t),515,`${t>0?'+':''}${t}`,21,C.muted,400,'middle');
for(const [r,label,y] of [[auto,'自动化能力',295],[web,'Web 产品形态',427]]){
  const low=r.difference_uncertainty.low*100, high=r.difference_uncertainty.high*100;
  forest+=text(60,y-8,label,27,C.ink,700)+text(60,y+27,`两期 q = ${r.q_value.toExponential(2)}`,19,C.muted)+line(fx(low),y,fx(high),y,C.blue,7)+line(fx(low),y-13,fx(low),y+13,C.blue,3)+line(fx(high),y-13,fx(high),y+13,C.blue,3)+`<circle cx="${fx(r.share_change_pp)}" cy="${y}" r="10" fill="${C.blue}"/>`+text(fx(r.share_change_pp),y-28,`${signed(r.share_change_pp)} pp  [${signed(low)}, ${signed(high)}]`,22,C.blue,700,'middle');
}
add('06-uncertainty',page('06','不只看一个差值：还要看区间、覆盖与样本偏差','2026 年 6—8 月 vs 3—5 月 · 点 = 差值；线 = Newcombe 95% 区间；pp = 百分点；不是长期趋势模型。',forest+
  text(800,557,'← 近期占比降低                     0 = 无差异                     近期占比提高 →',21,C.muted,400,'middle')+
  rect(60,598,1320,128,C.light)+text(86,638,`反例：商业化状态的字段覆盖只有 ${p(commercial.baseline_coverage)} → ${p(commercial.recent_coverage)}，程序标记为不可比较。`,25,C.ink,700)+text(86,680,'区间不跨零也不能消除收录偏差；统计显著不等于市场需求变化，更不是因果证据。',24)
));

const users=[['content_creators','内容创作者'],['designers','设计师'],['developers','开发者']];
const tasks=[['generate_content','生成内容'],['edit_content','编辑内容'],['build_software','开发软件']];
let grid='';
tasks.forEach(([,label],j)=>grid+=text(304+j*164,219,label,23,C.ink,700,'middle'));
users.forEach(([user,label],i)=>{
 grid+=text(194,284+i*117,label,23,C.ink,400,'end');
 tasks.forEach(([task],j)=>{const r=cell(user,task); const alpha=.08+.92*r.count/Math.max(...users.flatMap(([u])=>tasks.map(([t])=>cell(u,t).count)));grid+=rect(224+j*164,242+i*117,154,106,`rgba(34,100,203,${alpha})`,'white',6)+text(301+j*164,306+i*117,r.count,34,alpha>.5?C.white:C.ink,700,'middle');});
});
add('07-matrix',page('07','共现图：把“谁在用”与“做什么”放在一起看','当前全量样本的用户 × 主任务矩阵，下面只摘取 3 × 3；格内数字是项目数，颜色越深表示数量越多。',grid+
  card(790,215,590,399,'放大一格 · 内容创作者 × 生成内容',`${focal.count} 个项目同时符合两者`,[
    `行内占比：${focal.count} / ${focal.row_denominator} = ${p(focal.row_share)}`,
    '读作：创作者相关项目里，有多少项目', '以生成内容为主任务。',
    `提升度 lift：${focal.lift.toFixed(2)} 倍`,
    '相对两标签独立时的期望，共现更集中。',
    '不是需求强度、成功概率或因果作用。'])+
  rect(60,646,1320,83,C.light)+text(87,698,'矩阵用于找到值得研究的组合，再回到这些项目；它不直接告诉你“应该做什么生意”。',26)
));

let timechart='';
const tx=i=>150+i*141, ty=value=>523-value/.4*285;
[0,.1,.2,.3,.4].forEach(v=>timechart+=line(126,ty(v),897,ty(v))+text(105,ty(v)+7,p(v),20,C.muted,400,'end'));
timechart+=`<polyline points="${months.map((r,i)=>`${tx(i)},${ty(r.value)}`).join(' ')}" fill="none" stroke="${C.blue}" stroke-width="4"/>`;
months.forEach((r,i)=>timechart+=`<circle cx="${tx(i)}" cy="${ty(r.value)}" r="7" fill="${C.blue}"/>`+text(tx(i),ty(r.value)-21,p(r.value),23,C.blue,700,'middle')+text(tx(i),560,`${i+3} 月`,23,C.ink,400,'middle')+text(tx(i),595,`${r.count}/${r.denominator}`,20,C.muted,400,'middle'));
add('09-trend',page('09','近期回落，长期增加：两个结论可以同时成立','例：AI 工具主领域。左图是最近六个完整月的实际占比，不是模型拟合线；每个点下方给出分子 / 分母。',
 timechart+card(960,211,420,388,'同一指标 · 两种时间尺度','比较不等于趋势',[
   '短期：3—5 月 vs 6—8 月',
   `${p(aiComparison.baseline_share)} → ${p(aiComparison.recent_share)}，比例下降`, '',
   '长期：2018-03—2026-08',
   '来源调整、开发者聚类 GEE：增加',
   `长期 q = ${aiTrend.q_value.toExponential(2)}`,
   '模型不只对左侧六点拟合。'])+
 rect(60,647,1320,82,C.light)+text(85,698,'横轴始终是收录日期；9 月尚不完整，未参与比较。这些变化不是市场规模或未来走势预测。',25)
));

add('08-report',page('08','从统计到报告：数字可追溯，解释仍需审读','下面摘述当前八月月报的一条隐私观察；不是逐字引文。该条统计实际比较两个三个月窗口。',
  card(60,211,403,282,'① 程序冻结的事实','隐私相关需要占比上升',[
    `3—5 月：${privacy.baseline_count} / 265 = ${p(privacy.baseline_share)}`,
    `6—8 月：${privacy.recent_count} / 569 = ${p(privacy.recent_share)}`,
    `差值：${signed(privacy.share_change_pp)} 个百分点`,
    '引用固定 comparison ID'])+
  card(520,211,403,282,'② LLM 联系产品机制','隐私进入具体工作流',[
    '结合本地处理等项目机制解释。',
    'CrossTool 可说明：处理素材时，',
    '上传边界与使用便利性相联系。',
    '这是语义综合，不是新计算。'])+
  card(980,211,400,282,'③ 保留反证与限制','不能跳到市场因果',[
    '来源或任务组合也可能变化。',
    '缺少使用量、收入与市场样本。',
    'CrossTool 在 9 月收录，不能',
    '证明它属于八月比较样本。'])+
  arrow(471,350,510,350)+arrow(931,350,970,350)+
  rect(60,536,1320,185,C.light)+text(88,578,'结构化报告怎样落地？',28,C.blue,700)+text(88,623,'Claim：观察 / 解释 / 假设 / 启示  +  指标引用  +  项目引用  +  替代解释与限制',25)+text(88,669,'程序解析引用和数字 → 校验并编译报告 → Web 展示；通过格式校验，不等于结论一定有价值。',25)
));

const browser=await chromium.launch({headless:true});
try {
 const tab=await browser.newPage({viewport:{width:1440,height:900},deviceScaleFactor:1.5});
 for(const {name,svg} of drawings){
   fs.writeFileSync(path.join(out,`${name}.svg`),svg);
   await tab.setContent(`<html><head><meta charset="utf-8"/></head><body style="margin:0">${svg}</body></html>`);
   await tab.evaluate(()=>document.fonts.ready);
   const overflow=await tab.locator('svg').evaluate(svg=>[...svg.querySelectorAll('text')].filter(el=>{const r=el.getBBox();return r.x<0||r.y<0||r.x+r.width>1440||r.y+r.height>Number(svg.getAttribute('height'));}).map(el=>el.textContent));
   assert.deepEqual(overflow,[],`${name}: text outside canvas`);
   await tab.locator('svg').screenshot({path:path.join(out,`${name}.png`)});
 }
} finally {await browser.close();}
const slim = ({project_ids, ...rest}) => rest;
fs.writeFileSync(path.join(out,'source-summary.json'),JSON.stringify({version,input_sha256:crypto.createHash('sha256').update(bytes).digest('hex'),ai,distribution:distribution.map(slim),comparisons:[auto,web,commercial,privacy,aiComparison],trend:aiTrend,months:months.map(slim),matrix_excerpt:users.flatMap(([u])=>tasks.map(([t])=>slim(cell(u,t)))),outputs:drawings.map(x=>x.name)},null,2)+'\n');
console.log(`Rendered ${drawings.length} diagrams; source counts, windows and canvas bounds verified.`);
