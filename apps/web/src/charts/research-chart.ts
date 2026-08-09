import type { EChartsCoreOption } from 'echarts/core'

import type { ResearchChartDataset, ResearchChartSpec } from '@/data/serving'

const axis = {
  axisLine: { lineStyle: { color: '#bbb9b0' } },
  axisTick: { show: false },
  axisLabel: { color: '#59635f', fontSize: 11 },
  splitLine: { lineStyle: { color: '#e7e4dc' } },
}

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
    legend: { top: 0, type: 'scroll' },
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
    series: categories.map((category, index) => ({
      name: category,
      type: 'line',
      datasetId: `series-${category}`,
      encode: { x: 'period', y: 'share', tooltip: dataset.columns },
      showSymbol: false,
      lineStyle: { width: index === 0 ? 3 : 1.5, opacity: index < 4 ? 1 : 0.55 },
      connectNulls: false,
    })),
  }
}

function forestOption(spec: ResearchChartSpec, dataset: ResearchChartDataset): EChartsCoreOption {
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
