import type { EChartsCoreOption } from 'echarts/core'
import type { CustomSeriesRenderItem } from 'echarts'

import type { ResearchChartDataset, ResearchChartSpec } from '@/data/serving'

const axis = {
  axisLine: { lineStyle: { color: '#bbb9b0' } },
  axisTick: { show: false },
  axisLabel: { color: '#59635f', fontSize: 11 },
  splitLine: { lineStyle: { color: '#e7e4dc' } },
}

const researchPalette = ['#2359c4', '#b06a16', '#23806b', '#8a4fb0', '#b23a48', '#4c6f91', '#6e7139', '#875c43']

function barOption(spec: ResearchChartSpec, dataset: ResearchChartDataset): EChartsCoreOption {
  return {
    aria: { show: true, description: spec.accessibility_summary },
    dataset: { dimensions: dataset.columns, source: dataset.rows },
    tooltip: { trigger: 'axis' },
    grid: { top: 22, right: 46, bottom: 38, left: 116, containLabel: true },
    xAxis: { ...axis, type: 'value' },
    yAxis: { ...axis, type: 'category', inverse: true },
    series: [
      {
        type: 'bar',
        encode: { x: spec.x?.field, y: spec.y?.field, tooltip: dataset.columns },
        itemStyle: { color: '#2359c4', borderRadius: 3 },
        barMaxWidth: 16,
      },
    ],
  }
}

function trendOption(spec: ResearchChartSpec, dataset: ResearchChartDataset): EChartsCoreOption {
  if (spec.variant === 'source_activity') {
    return {
      aria: { show: true, description: spec.accessibility_summary },
      dataset: { dimensions: dataset.columns, source: dataset.rows },
      legend: { top: 0 },
      tooltip: { trigger: 'axis' },
      dataZoom: spec.zoom ? [{ type: 'inside' }, { type: 'slider', height: 18 }] : undefined,
      grid: { top: 48, right: 28, bottom: spec.zoom ? 72 : 42, left: 58 },
      xAxis: { ...axis, type: 'category', boundaryGap: false },
      yAxis: { ...axis, type: 'value', min: 0 },
      series: [
        {
          name: '新增收录项目',
          type: 'line',
          encode: { x: 'period', y: 'total_project_count', tooltip: dataset.columns },
          showSymbol: false,
          lineStyle: { width: 2.5, color: researchPalette[0] },
        },
        {
          name: '已完成分析',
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
    { id: 'raw', dimensions: dataset.columns, source: dataset.rows },
    ...categories.map((category) => ({
      id: `series-${category}`,
      fromDatasetId: 'raw',
      transform: { type: 'filter', config: { dimension: 'category', '=': category } },
    })),
  ]
  return {
    aria: { show: true, description: spec.accessibility_summary },
    dataset: datasets,
    legend: { top: 0, type: 'scroll', data: categories },
    tooltip: { trigger: 'axis' },
    dataZoom: spec.zoom ? [{ type: 'inside' }, { type: 'slider', height: 18 }] : undefined,
    grid: { top: 48, right: 28, bottom: spec.zoom ? 72 : 42, left: 58 },
    xAxis: { ...axis, type: 'category', boundaryGap: false },
    yAxis: {
      ...axis,
      type: 'value',
      min: 0,
      max: 1,
      axisLabel: { formatter: (value: number) => `${Math.round(value * 100)}%` },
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
          style: { stroke: '#59635f', lineWidth: 1.5 },
        },
        {
          type: 'line',
          shape: { x1: low[0], y1: low[1] - cap, x2: low[0], y2: low[1] + cap },
          style: { stroke: '#59635f', lineWidth: 1.5 },
        },
        {
          type: 'line',
          shape: { x1: high[0], y1: high[1] - cap, x2: high[0], y2: high[1] + cap },
          style: { stroke: '#59635f', lineWidth: 1.5 },
        },
      ],
    }
  }
  return {
    aria: { show: true, description: spec.accessibility_summary },
    dataset: { dimensions: dataset.columns, source: dataset.rows },
    tooltip: { trigger: 'item' },
    grid: { top: 24, right: 36, bottom: 44, left: 180, containLabel: true },
    xAxis: { ...axis, type: 'value', axisLabel: { formatter: '{value} pp' } },
    yAxis: {
      ...axis,
      type: 'category',
      inverse: true,
      data: dataset.rows.map((row) => row.metric_id),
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
        itemStyle: { color: '#2359c4' },
        markLine: { silent: true, symbol: 'none', data: [{ xAxis: 0 }] },
      },
    ],
  }
}

function matrixOption(spec: ResearchChartSpec, dataset: ResearchChartDataset): EChartsCoreOption {
  const xValues = [...new Set(dataset.rows.map((row) => String(row.x)))]
  const yValues = [...new Set(dataset.rows.map((row) => String(row.y)))]
  return {
    aria: { show: true, description: spec.accessibility_summary },
    tooltip: { position: 'top' },
    grid: { top: 24, right: 26, bottom: 90, left: 110 },
    xAxis: { ...axis, type: 'category', data: xValues, axisLabel: { rotate: 35 } },
    yAxis: { ...axis, type: 'category', data: yValues },
    visualMap: {
      min: 0,
      max: Math.max(1, ...dataset.rows.map((row) => Number(row.count))),
      calculable: true,
      orient: 'horizontal',
      left: 'center',
      bottom: 4,
      inRange: { color: ['#eef3fb', '#2359c4'] },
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
        label: { show: true },
      },
    ],
  }
}

export function researchChartOption(
  spec: ResearchChartSpec,
  dataset: ResearchChartDataset,
): EChartsCoreOption {
  if (spec.family === 'bar') return barOption(spec, dataset)
  if (spec.family === 'trend') return trendOption(spec, dataset)
  if (spec.family === 'forest' || spec.family === 'comparison') {
    return forestOption(spec, dataset)
  }
  if (spec.family === 'matrix') return matrixOption(spec, dataset)
  return barOption(spec, dataset)
}
