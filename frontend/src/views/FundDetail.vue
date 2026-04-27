<template>
  <div>
    <el-page-header @back="$router.back()" title="基金详情" />

    <el-card style="margin-top:16px">
      <div style="display:flex;justify-content:space-between;align-items:center">
        <div>
          <div class="fund-name">{{ info.name }}</div>
          <div class="fund-code">{{ info.code }}</div>
        </div>
        <div style="text-align:right">
          <div class="label-text">当日涨幅</div>
          <div class="big-value glow-text" :style="{ color: dailyChangeColor }">{{ dailyChangeText }}</div>
          <div class="label-text">{{ displayDate }}</div>
        </div>
      </div>
    </el-card>

    <el-card style="margin-top:16px">
      <template #header>
        <span class="card-title">今日走势</span>
      </template>
      <div v-if="intraday.data.length === 0" class="empty-chart">
        暂无今日走势数据，交易时间内会自动更新
      </div>
      <div v-else ref="intradayRef" style="width:100%;height:280px"></div>
    </el-card>

    <el-card style="margin-top:16px" v-loading="historyLoading">
      <template #header>
        <div style="display:flex;justify-content:space-between;align-items:center">
          <span class="card-title">历史净值</span>
          <el-radio-group v-model="historyPeriod" size="small" @change="onPeriodChange">
            <el-radio-button label="week">近1周</el-radio-button>
            <el-radio-button label="month">近1月</el-radio-button>
            <el-radio-button label="year">近1年</el-radio-button>
          </el-radio-group>
        </div>
      </template>
      <div v-if="info.history.length === 0" class="empty-chart">
        暂无历史净值数据，日终结算后会自动生成走势图表
      </div>
      <div v-else ref="chartRef" style="width:100%;height:280px"></div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import * as echarts from 'echarts'
import request from '../api/request.js'

const route = useRoute()
const code = route.params.code
const chartRef = ref(null)
const intradayRef = ref(null)
const info = ref({ name: code, code, history: [], latest: null })
const intraday = ref({ code, name: code, date: '', data: [], baseline_nav: null })
const historyPeriod = ref('month')
const historyLoading = ref(false)

const periodDays = { week: 7, month: 30, year: 365 }

const todayChange = computed(() => {
  const data = intraday.value.data
  const baseline = intraday.value.baseline_nav
  if (!data || data.length === 0 || baseline == null || baseline === 0) return null
  const lastNav = data[data.length - 1]?.nav
  if (lastNav == null) return null
  return (lastNav - baseline) / baseline
})

const effectiveChange = computed(() =>
  intraday.value.daily_change !== null && intraday.value.daily_change !== undefined
    ? intraday.value.daily_change
    : (todayChange.value !== null ? todayChange.value : info.value.daily_change)
)

const displayDate = computed(() =>
  todayChange.value !== null && intraday.value.date
    ? intraday.value.date
    : (info.value.latest?.date || '')
)

const dailyChangeText = computed(() => {
  const v = effectiveChange.value
  if (v === null || v === undefined) return '-'
  const pct = (v * 100).toFixed(2)
  return `${v >= 0 ? '+' : ''}${pct}%`
})

const dailyChangeColor = computed(() => {
  const v = effectiveChange.value
  if (v === null || v === undefined) return '#e2e8f0'
  return v >= 0 ? '#f87171' : '#4ade80'
})

async function load() {
  const [historyData, intradayData] = await Promise.all([
    request.get(`/funds/${code}/history?days=${periodDays[historyPeriod.value]}`),
    request.get(`/funds/${code}/intraday`)
  ])
  info.value = historyData
  intraday.value = intradayData
  await nextTick()
  if (historyData.history.length > 0) {
    renderChart(historyData.history)
  }
  if (intradayData.data.length > 0) {
    renderIntraday(intradayData.data, intradayData.baseline_nav)
  }
}

async function onPeriodChange() {
  historyLoading.value = true
  try {
    const data = await request.get(`/funds/${code}/history?days=${periodDays[historyPeriod.value]}`)
    info.value = data
    await nextTick()
    if (data.history.length > 0) {
      renderChart(data.history)
    }
  } finally {
    historyLoading.value = false
  }
}

const darkAxis = { lineStyle: { color: 'rgba(255,255,255,0.1)' }, axisLabel: { color: '#94a3b8' } }
const darkSplitLine = { lineStyle: { color: 'rgba(255,255,255,0.05)' } }

function renderIntraday(data, baselineNav) {
  if (!intradayRef.value || data.length === 0) return
  const chart = echarts.init(intradayRef.value)
  const times = data.map(d => d.time)
  const values = data.map(d => d.nav)
  const singlePoint = values.length === 1

  const lastValue = values[values.length - 1]
  const color = baselineNav != null && lastValue < baselineNav ? '#4ade80' : '#f87171'

  const allValues = [...values]
  if (baselineNav != null) allValues.push(baselineNav)
  const minVal = Math.min(...allValues)
  const maxVal = Math.max(...allValues)
  const range = maxVal - minVal
  const padding = Math.max(range * 0.3, 0.02)

  const markLines = []
  if (singlePoint) {
    markLines.push({ yAxis: values[0], lineStyle: { type: 'solid', color, width: 2 }, label: { formatter: '{c}', position: 'insideEndTop', color } })
  }
  if (baselineNav != null) {
    markLines.push({ yAxis: baselineNav, lineStyle: { type: 'dashed', color: 'rgba(148,163,184,0.4)', width: 1 }, label: { formatter: p => p.value.toFixed(4), position: 'insideEndTop', color: '#94a3b8' } })
  }

  chart.setOption({
    backgroundColor: 'transparent',
    grid: { left: '3%', right: '4%', bottom: '3%', top: '10%', containLabel: true },
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(20,25,40,0.9)',
      borderColor: 'rgba(255,255,255,0.1)',
      textStyle: { color: '#e2e8f0' },
      formatter: p => {
        const it = p[0]
        const val = it.value
        let pctRow = ''
        if (baselineNav != null && baselineNav !== 0) {
          const pct = ((val - baselineNav) / baselineNav) * 100
          const sign = pct > 0 ? '+' : ''
          const color = pct > 0 ? '#f87171' : (pct < 0 ? '#4ade80' : '#94a3b8')
          pctRow = `<br/><span style="color:${color}">涨跌幅: ${sign}${pct.toFixed(2)}%</span>`
        }
        return `${it.name}<br/>估算净值: ${val.toFixed(4)}${pctRow}`
      }
    },
    xAxis: { type: 'category', boundaryGap: false, data: times, splitLine: { show: false }, axisLine: darkAxis.lineStyle, axisLabel: darkAxis.axisLabel },
    yAxis: {
      type: 'value',
      min: Number((minVal - padding).toFixed(4)),
      max: Number((maxVal + padding).toFixed(4)),
      splitLine: { show: false },
      axisLine: darkAxis.lineStyle,
      axisLabel: darkAxis.axisLabel
    },
    series: [{
      type: 'line',
      data: values,
      smooth: true,
      symbol: singlePoint ? 'none' : 'circle',
      symbolSize: 6,
      lineStyle: { width: 2, color },
      itemStyle: { color },
      areaStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [
        { offset: 0, color: color === '#f87171' ? 'rgba(248,113,113,0.25)' : 'rgba(74,222,128,0.25)' },
        { offset: 1, color: color === '#f87171' ? 'rgba(248,113,113,0.02)' : 'rgba(74,222,128,0.02)' }
      ]}},
      markLine: markLines.length ? {
        silent: true,
        symbol: 'none',
        data: markLines
      } : undefined
    }]
  })
}

function renderChart(history) {
  if (!chartRef.value || history.length === 0) return
  const chart = echarts.init(chartRef.value)
  const dates = history.map(h => {
    const d = h.date
    return d.slice(5)
  })
  const values = history.map(h => h.nav)
  chart.setOption({
    backgroundColor: 'transparent',
    grid: { left: '3%', right: '4%', bottom: '3%', top: '10%', containLabel: true },
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(20,25,40,0.9)',
      borderColor: 'rgba(255,255,255,0.1)',
      textStyle: { color: '#e2e8f0' },
      formatter: p => `${p[0].name}<br/>净值: ${p[0].value.toFixed(4)}`
    },
    xAxis: { type: 'category', boundaryGap: false, data: dates, axisLine: darkAxis.lineStyle, axisLabel: darkAxis.axisLabel },
    yAxis: { type: 'value', scale: true, splitLine: darkSplitLine, axisLine: darkAxis.lineStyle, axisLabel: darkAxis.axisLabel },
    series: [{
      type: 'line',
      data: values,
      smooth: true,
      symbol: 'circle',
      symbolSize: 6,
      lineStyle: { width: 2, color: '#60a5fa' },
      itemStyle: { color: '#60a5fa' },
      areaStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [
        { offset: 0, color: 'rgba(96,165,250,0.25)' },
        { offset: 1, color: 'rgba(96,165,250,0.02)' }
      ]}}
    }]
  })
}

onMounted(load)
</script>

<style scoped>
.fund-name { font-size: 20px; font-weight: bold; color: #e2e8f0; }
.fund-code { color: #64748b; font-size: 14px; }
.label-text { color: #64748b; font-size: 12px; }
.big-value { font-size: 24px; font-weight: bold; }
.glow-text { text-shadow: 0 0 20px currentColor; }
.card-title { color: #e2e8f0; font-weight: 600; }
.empty-chart {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 280px;
  color: #64748b;
}
</style>
