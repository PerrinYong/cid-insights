import { chartTheme, isLight } from '@/theme'
import { activityLabel, activityValue } from '@/english/activity'
import type { EChartsCoreOption } from 'echarts/core'
import type { CustomSeriesRenderItem } from 'echarts'

import { chartCellText, chartColumnLabel, chartDisplayText, chartMetricText, chartValueText } from '@/content/chart-reading'
import type { ResearchChartDataset, ResearchChartSpec } from '@/data/serving'

function dimensions(dataset: ResearchChartDataset) {
  return dataset.columns.map((name) => ({ name, displayName: chartColumnLabel(name, dataset.dataset_id) }))
}

// Rich text keeps source strings out of HTML while presenting the original values.
function readableTooltip(trigger: 'axis' | 'item', dataset: ResearchChartDataset, englishActivity = false) {
  return {
    ...chartTheme.value.tooltip,
    trigger,
    renderMode: 'richText' as const,
    confine: true,
    formatter: (input: unknown): string => {
      const entries = Array.isArray(input) ? input : [input]
      return [...new Set(entries.map((entry) => {
        const item = entry as { data?: unknown }
        const data = Array.isArray(item?.data) ? item.data[3] : item?.data
        if (!data || typeof data !== 'object' || Array.isArray(data)) return ''
        if (englishActivity) {
          const row = data as Record<string, unknown>
          return ['period', 'period_status', 'total_project_count', 'analyzed_project_count', 'analysis_coverage']
            .map(key => activityLabel(key) + ': ' + activityValue(key, row[key])).join('\n')
        }
        if (trigger === 'axis' && entries.length > 1 && 'category' in data && 'share' in data) {
          const row = data as Record<string, unknown>
          return `${row.period}  ${chartCellText('category', row.category, dataset.dataset_id)}  ${chartValueText('share', row.share)}（${row.count}/${row.denominator}）`
        }
        return Object.entries(data)
          .filter(([key]) => !['project_ids', 'comparison_id', 'ci_span'].includes(key))
          .map(([key, value]) => `${chartColumnLabel(key, dataset.dataset_id)}：${chartCellText(key, value, dataset.dataset_id)}`)
          .join('\n')
      }).filter(Boolean))].join('\n\n')
    },
  }
}

function categoryScroll(count: number, limit: number, axis: 'x' | 'y') {
  if (count <= limit) return []
  return [{
    type: 'slider', showDetail: false, filterMode: 'none', startValue: 0, endValue: limit - 1,
    brushSelect: false, zoomLock: true,
    ...(axis === 'x' ? { xAxisIndex: 0, bottom: 46, height: 14 } : { yAxisIndex: 0, right: 4, width: 16 }),
  }]
}

function barOption(spec: ResearchChartSpec, dataset: ResearchChartDataset): EChartsCoreOption {
  const { axis, palette, text } = chartTheme.value
  return {
    animation: false,
    aria: { show: true, description: chartDisplayText(spec.accessibility_summary) },
    dataset: { dimensions: dimensions(dataset), source: dataset.rows },
    tooltip: readableTooltip('axis', dataset),
    dataZoom: categoryScroll(dataset.rows.length, 12, 'y'),
    grid: { top: 22, right: 66, bottom: 38, left: 14, containLabel: true },
    xAxis: { ...axis, type: 'value', axisLabel: {
      ...axis.axisLabel,
      formatter: (value: number) => spec.x?.unit === 'percent' ? chartValueText('share', value) : String(value),
    } },
    yAxis: { ...axis, type: 'category', inverse: true, axisLabel: { ...axis.axisLabel, width: 112, overflow: 'truncate', formatter: (value: string) => chartCellText('category', value, dataset.dataset_id) } },
    series: [
      {
        type: 'bar',
        encode: { x: spec.x?.field, y: spec.y?.field, tooltip: dataset.columns },
        itemStyle: { color: palette[0], borderRadius: 3 },
        barMaxWidth: 16,
        label: { show: true, position: 'right', color: text, formatter: (item: { data: Record<string, unknown> }) =>
          chartValueText(spec.x?.field ?? 'share', item.data[spec.x?.field ?? 'share']) },
      },
    ],
  }
}

function trendOption(spec: ResearchChartSpec, dataset: ResearchChartDataset, english: boolean): EChartsCoreOption {
  const { axis, palette: researchPalette } = chartTheme.value
  if (spec.variant === 'source_activity') {
    return {
      animation: false,
      aria: { show: true, description: english ? 'New directory listings by week and how many of those projects have been analyzed.' : chartDisplayText(spec.accessibility_summary) },
      dataset: { dimensions: english ? dataset.columns.map(name => ({ name, displayName: activityLabel(name) })) : dimensions(dataset), source: dataset.rows },
      legend: { textStyle: { color: chartTheme.value.text }, pageTextStyle: { color: chartTheme.value.text }, top: 0 },
      tooltip: readableTooltip('axis', dataset, english),
      dataZoom: spec.zoom ? [{ type: 'inside' }, { type: 'slider', height: 18 }] : undefined,
      grid: { top: 48, right: 28, bottom: spec.zoom ? 72 : 42, left: 58 },
      xAxis: { ...axis, type: 'category', boundaryGap: false },
      yAxis: { ...axis, type: 'value', min: 0 },
      series: [
        {
          name: english ? activityLabel('total_project_count') : '新增收录项目',
          type: 'line',
          encode: { x: 'period', y: 'total_project_count', tooltip: dataset.columns },
          showSymbol: false,
          lineStyle: { width: 2.5, color: researchPalette[0] },
        },
        {
          name: english ? activityLabel('analyzed_project_count') : '已完成分析',
          type: 'line',
          encode: { x: 'period', y: 'analyzed_project_count', tooltip: dataset.columns },
          showSymbol: false,
          lineStyle: { width: 1.5, color: researchPalette[2] },
        },
      ],
    }
  }
  const categories = [...new Set(dataset.rows.map((row) => String(row.category)))].slice(0, 8)
  const datasets: EChartsCoreOption[] = [
    { id: 'raw', dimensions: dimensions(dataset), source: dataset.rows },
    ...categories.map((category) => ({
      id: `series-${category}`,
      fromDatasetId: 'raw',
      transform: { type: 'filter', config: { dimension: 'category', '=': category } },
    })),
  ]
  return {
    animation: false,
    aria: { show: true, description: chartDisplayText(spec.accessibility_summary) },
    dataset: datasets,
    legend: { textStyle: { color: chartTheme.value.text }, pageTextStyle: { color: chartTheme.value.text }, top: 0, type: 'scroll', data: categories, formatter: (value: string) => chartCellText('category', value, dataset.dataset_id) },
    tooltip: readableTooltip('axis', dataset),
    dataZoom: spec.zoom ? [{ type: 'inside' }, { type: 'slider', height: 18 }] : undefined,
    grid: { top: 48, right: 28, bottom: spec.zoom ? 72 : 42, left: 58 },
    xAxis: { ...axis, type: 'category', boundaryGap: false },
    yAxis: {
      ...axis,
      type: 'value',
      min: 0,
      max: 1,
      axisLabel: { ...axis.axisLabel, formatter: (value: number) => `${Math.round(value * 100)}%` },
    },
    series: categories.flatMap((category, index) => {
      const color = researchPalette[index % researchPalette.length]
      const stack = `confidence-${index}`
      return [
        {
          type: 'line',
          datasetId: `series-${category}`,
          stack,
          encode: { x: 'period', y: 'ci_low' },
          showSymbol: false,
          silent: true,
          tooltip: { show: false },
          lineStyle: { opacity: 0 },
          areaStyle: { opacity: 0 },
        },
        {
          type: 'line',
          datasetId: `series-${category}`,
          stack,
          encode: { x: 'period', y: 'ci_span' },
          showSymbol: false,
          silent: true,
          tooltip: { show: false },
          lineStyle: { opacity: 0 },
          areaStyle: { color, opacity: index < 4 ? 0.1 : 0.05 },
        },
        {
          name: category,
          type: 'line',
          datasetId: `series-${category}`,
          encode: { x: 'period', y: 'share', tooltip: dataset.columns },
          showSymbol: false,
          lineStyle: {
            color,
            width: index === 0 ? 3 : 1.5,
            opacity: index < 4 ? 1 : 0.55,
          },
          connectNulls: false,
        },
      ]
    }),
  }
}

function forestOption(spec: ResearchChartSpec, dataset: ResearchChartDataset): EChartsCoreOption {
  const { axis, palette, text } = chartTheme.value
  const renderInterval: CustomSeriesRenderItem = (_params, api) => {
    const low = api.coord([api.value(0), api.value(2)])
    const high = api.coord([api.value(1), api.value(2)])
    const cap = 5
    return {
      type: 'group',
      children: [
        {
          type: 'line',
          shape: { x1: low[0], y1: low[1], x2: high[0], y2: high[1] },
          style: { stroke: text, lineWidth: 1.5 },
        },
        {
          type: 'line',
          shape: { x1: low[0], y1: low[1] - cap, x2: low[0], y2: low[1] + cap },
          style: { stroke: text, lineWidth: 1.5 },
        },
        {
          type: 'line',
          shape: { x1: high[0], y1: high[1] - cap, x2: high[0], y2: high[1] + cap },
          style: { stroke: text, lineWidth: 1.5 },
        },
      ],
    }
  }
  return {
    animation: false,
    aria: { show: true, description: chartDisplayText(spec.accessibility_summary) },
    dataset: { dimensions: dimensions(dataset), source: dataset.rows },
    tooltip: readableTooltip('item', dataset),
    dataZoom: categoryScroll(dataset.rows.length, 9, 'y'),
    grid: { top: 24, right: 38, bottom: 44, left: 12, containLabel: true },
    xAxis: { ...axis, type: 'value', axisLabel: { ...axis.axisLabel, formatter: '{value}' }, name: '百分点', nameLocation: 'middle', nameGap: 28 },
    yAxis: {
      ...axis,
      type: 'category',
      inverse: true,
      data: dataset.rows.map((row) => row.metric_id),
      axisLabel: { ...axis.axisLabel, width: 142, overflow: 'truncate', formatter: (id: string) => chartMetricText(id).replace('：', '\n').replace(/占比$/, '') },
    },
    series: [
      {
        type: 'custom',
        name: '95% 置信区间',
        renderItem: renderInterval,
        data: dataset.rows.map((row, index) => [row.ci_low_pp, row.ci_high_pp, index]),
        encode: { x: [0, 1], y: 2 },
        silent: true,
      },
      {
        type: 'scatter',
        encode: { x: 'share_change_pp', y: 'metric_id', tooltip: dataset.columns },
        symbolSize: 11,
        itemStyle: { color: palette[0] },
        markLine: { silent: true, symbol: 'none', data: [{ xAxis: 0 }] },
      },
    ],
  }
}

function matrixOption(spec: ResearchChartSpec, dataset: ResearchChartDataset): EChartsCoreOption {
  const { axis, text } = chartTheme.value
  const xValues = [...new Set(dataset.rows.map((row) => String(row.x)))]
  const yValues = [...new Set(dataset.rows.map((row) => String(row.y)))]
  return {
    animation: false,
    aria: { show: true, description: chartDisplayText(spec.accessibility_summary) },
    tooltip: readableTooltip('item', dataset),
    dataZoom: [...categoryScroll(xValues.length, 6, 'x'), ...categoryScroll(yValues.length, 10, 'y')],
    grid: { top: 16, right: 32, bottom: 146, left: 104 },
    xAxis: { ...axis, type: 'category', data: xValues, axisLabel: { ...axis.axisLabel, rotate: 42, width: 83, overflow: 'truncate', formatter: (value: string) => chartCellText('x', value, dataset.dataset_id) } },
    yAxis: { ...axis, type: 'category', data: yValues, axisLabel: { ...axis.axisLabel, width: 95, overflow: 'truncate', formatter: (value: string) => chartCellText('y', value, dataset.dataset_id) } },
    visualMap: {
      min: 0,
      dimension: 2,
      max: Math.max(1, ...dataset.rows.map((row) => Number(row.count))),
      calculable: false,
      text: ['项目多', '少'],
      itemHeight: 96,
      itemWidth: 10,
      orient: 'horizontal',
      left: 'center',
      bottom: 4,
      textStyle: { color: text },
      inRange: { color: isLight.value ? ['#edf3fd', '#83aeef'] : ['#19273b', '#335b91'] },
    },
    series: [
      {
        type: 'heatmap',
        data: dataset.rows.map((row) => [
          xValues.indexOf(String(row.x)),
          yValues.indexOf(String(row.y)),
          Number(row.count),
          row,
        ]),
        label: { color: isLight.value ? '#101d34' : '#f1f5ff', show: true, formatter: (item: { value: number[] }) => String(item.value[2]) },
      },
    ],
  }
}

export function researchChartOption(
  spec: ResearchChartSpec,
  dataset: ResearchChartDataset,
  english = false,
): EChartsCoreOption {
  if (spec.family === 'bar') return barOption(spec, dataset)
  if (spec.family === 'trend') return trendOption(spec, dataset, english)
  if (spec.family === 'forest' || spec.family === 'comparison') {
    return forestOption(spec, dataset)
  }
  if (spec.family === 'matrix') return matrixOption(spec, dataset)
  return barOption(spec, dataset)
}
