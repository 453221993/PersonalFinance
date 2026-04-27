<template>
  <div class="dashboard">
    <!-- Hero 区：总资产 + 今日变化 + 走势图 -->
    <section class="hero fade-up">
      <div class="hero-top">
        <div class="hero-label">总资产</div>
        <div class="hero-meta">
          <span class="dot" :class="{ live: isLive }"></span>
          <span>{{ marketStatus }}</span>
        </div>
      </div>

      <div class="hero-value">
        <span class="hero-currency">¥</span>
        <AnimatedNumber :value="currentAsset" :decimals="2" />
      </div>

      <div class="hero-change" :class="changeClass">
        <span class="change-num">
          <AnimatedNumber :value="todayProfit" :decimals="2" prefix="¥" :signed="true" />
        </span>
        <span class="change-pct">
          <AnimatedNumber :value="todayProfitPct" :decimals="2" suffix="%" :signed="true" />
        </span>
        <span class="change-tag">今日</span>
      </div>

      <div class="hero-chart-wrap">
        <div v-if="!hasData" class="chart-empty">
          <span>暂无今日走势数据</span>
          <span class="chart-empty-sub">{{ emptyHint }}</span>
        </div>
        <div v-show="hasData" ref="chartRef" class="hero-chart"></div>
      </div>
    </section>

    <!-- KPI 行 -->
    <section class="kpi-row fade-up delay-2">
      <div class="kpi">
        <div class="kpi-label">今日收益</div>
        <div class="kpi-value" :class="changeClass">
          <AnimatedNumber :value="todayProfit" :decimals="2" prefix="¥" :signed="true" />
        </div>
      </div>
      <div class="kpi-divider"></div>
      <div class="kpi">
        <div class="kpi-label">总收益</div>
        <div class="kpi-value" :class="totalProfitClass">
          <AnimatedNumber :value="totalProfit" :decimals="2" prefix="¥" :signed="true" />
        </div>
      </div>
      <div class="kpi-divider"></div>
      <div class="kpi">
        <div class="kpi-label">持仓数量</div>
        <div class="kpi-value">
          <AnimatedNumber :value="holdings.length" :decimals="0" :separator="false" :signed="false" />
        </div>
      </div>
    </section>

    <!-- 持仓列表 -->
    <section class="holdings fade-up delay-3">
      <div class="holdings-header">
        <h2 class="section-title">持仓</h2>
        <span class="holdings-count">{{ holdings.length }} 只</span>
      </div>
      <div v-if="holdings.length === 0" class="holdings-empty">
        还没有持仓，去
        <router-link to="/holdings" class="link-accent">添加持仓</router-link>
        开始记录吧
      </div>
      <ul v-else class="holding-list">
        <li
          v-for="h in sortedHoldings"
          :key="h.id"
          class="holding-row"
          @click="$router.push(`/fund/${h.fund_code}`)"
        >
          <div class="holding-name">
            <span class="fund-name">{{ h.fund_name }}</span>
            <span class="fund-code">{{ h.fund_code }}</span>
          </div>
          <div class="holding-amount num">{{ formatMoney(h.amount) }}</div>
          <div class="holding-yield num" :class="yieldChangeClass(h)">
            {{ formatYield(h) }}
          </div>
          <div class="holding-daily num" :class="rowChangeClass(h)">
            {{ formatMoney(h.daily_profit) }}
          </div>
          <div class="holding-change num" :class="rowChangeClass(h)">
            {{ formatPct(h.daily_profit, h.amount) }}
          </div>
        </li>
      </ul>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, nextTick, watch } from 'vue'
import * as echarts from 'echarts'
import { getIntraday } from '../api/modules/profits.js'
import { getHoldings } from '../api/modules/holdings.js'
import AnimatedNumber from '../components/AnimatedNumber.vue'

const chartRef = ref(null)
let chart = null
let resizeObs = null

const intraday = ref({
  date: '',
  baseline_asset: 0,
  current_asset: 0,
  total_profit_today: 0,
  data: []
})
const holdings = ref([])

const currentAsset = computed(() => intraday.value.current_asset || 0)
const baselineAsset = computed(() => intraday.value.baseline_asset || 0)
const todayProfit = computed(() =>
  holdings.value.reduce((s, h) => s + (h.daily_profit || 0), 0)
)
const todayProfitPct = computed(() => {
  const base = holdings.value.reduce((s, h) => s + (h.amount || 0), 0)
  if (!base) return 0
  return (todayProfit.value / base) * 100
})

const totalProfit = computed(() =>
  holdings.value.reduce((s, h) => s + (h.total_profit || 0), 0)
)

const hasData = computed(() => intraday.value.data && intraday.value.data.length > 0)

const isLive = computed(() => {
  // 仅在交易时段（09:30-11:30, 13:00-15:00）显示活跃指示
  const now = new Date()
  const day = now.getDay()
  if (day === 0 || day === 6) return false
  const m = now.getHours() * 60 + now.getMinutes()
  return (m >= 9 * 60 + 30 && m <= 11 * 60 + 30) || (m >= 13 * 60 && m <= 15 * 60)
})

const marketStatus = computed(() => {
  if (isLive.value) return '盘中实时'
  return intraday.value.date ? `${intraday.value.date} 收盘` : '休市'
})

const emptyHint = computed(() => {
  if (holdings.value.length === 0) return '添加持仓后会显示当日资产走势'
  if (!isLive.value) return '交易时段开盘后会自动更新'
  return '正在等待估算数据...'
})

const changeClass = computed(() => {
  if (todayProfit.value > 0) return 'is-up'
  if (todayProfit.value < 0) return 'is-down'
  return 'is-flat'
})
const totalProfitClass = computed(() => {
  if (totalProfit.value > 0) return 'is-up'
  if (totalProfit.value < 0) return 'is-down'
  return 'is-flat'
})

const sortedHoldings = computed(() =>
  [...holdings.value].sort((a, b) => (b.daily_profit || 0) - (a.daily_profit || 0))
)

function formatMoney(val) {
  if (val == null || isNaN(val)) return '-'
  return '¥' + Number(val).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function formatPct(profit, base) {
  if (!base) return '-'
  const pct = (profit / base) * 100
  const sign = pct > 0 ? '+' : ''
  return `${sign}${pct.toFixed(2)}%`
}

function rowChangeClass(h) {
  const v = h.daily_profit
  if (v > 0) return 'is-up'
  if (v < 0) return 'is-down'
  return 'is-flat'
}

function formatYield(h) {
  if (!h.cost_nav || h.cost_nav <= 0) return '-'
  const costBasis = h.shares * h.cost_nav
  if (!costBasis) return '-'
  const pct = (h.total_profit / costBasis) * 100
  const sign = pct > 0 ? '+' : ''
  return `${sign}${pct.toFixed(2)}%`
}

function yieldChangeClass(h) {
  const v = h.total_profit
  if (v > 0) return 'is-up'
  if (v < 0) return 'is-down'
  return 'is-flat'
}

function renderChart() {
  if (!chartRef.value) return
  if (!hasData.value) return
  if (!chart) chart = echarts.init(chartRef.value)

  const data = intraday.value.data
  const baseline = baselineAsset.value
  const lastVal = data[data.length - 1]?.asset ?? baseline
  const isUp = lastVal >= baseline
  const lineColor = isUp ? '#f87171' : '#4ade80'
  const fillTop = isUp ? 'rgba(248,113,113,0.32)' : 'rgba(74,222,128,0.32)'
  const fillBottom = isUp ? 'rgba(248,113,113,0.0)' : 'rgba(74,222,128,0.0)'

  const allValues = data.map(d => d.asset).concat([baseline])
  const minV = Math.min(...allValues)
  const maxV = Math.max(...allValues)
  const range = maxV - minV
  const pad = range > 0 ? range * 0.6 : Math.max(maxV * 0.002, 1)

  chart.setOption({
    backgroundColor: 'transparent',
    animation: true,
    animationDuration: 1400,
    animationEasing: 'cubicOut',
    grid: { left: 8, right: 8, top: 16, bottom: 24, containLabel: false },
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(15,20,35,0.95)',
      borderColor: 'rgba(255,255,255,0.08)',
      borderWidth: 1,
      padding: [8, 12],
      textStyle: { color: '#e2e8f0', fontSize: 12 },
      axisPointer: {
        type: 'line',
        lineStyle: { color: 'rgba(255,255,255,0.16)', width: 1, type: 'dashed' }
      },
      formatter: (p) => {
        const it = p[0]
        const val = it.value
        const diff = val - baseline
        const sign = diff > 0 ? '+' : ''
        const color = diff > 0 ? '#f87171' : (diff < 0 ? '#4ade80' : '#94a3b8')
        return `<div style="font-size:11px;color:#94a3b8;margin-bottom:4px">${it.name}</div>
          <div style="font-size:14px;font-weight:600">¥${val.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</div>
          <div style="font-size:11px;color:${color};margin-top:2px">${sign}${diff.toFixed(2)}</div>`
      }
    },
    xAxis: {
      type: 'category',
      show: false,
      boundaryGap: false,
      data: data.map(d => d.time)
    },
    yAxis: {
      type: 'value',
      show: false,
      scale: true,
      min: minV - pad,
      max: maxV + pad
    },
    series: [{
      type: 'line',
      data: data.map(d => d.asset),
      smooth: true,
      symbol: 'none',
      lineStyle: {
        width: 2.4,
        color: lineColor,
        shadowColor: lineColor,
        shadowBlur: 14,
        shadowOffsetY: 2
      },
      areaStyle: {
        color: {
          type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: fillTop },
            { offset: 1, color: fillBottom }
          ]
        }
      },
      markLine: {
        silent: true,
        symbol: 'none',
        lineStyle: {
          type: 'dashed',
          color: 'rgba(148,163,184,0.4)',
          width: 1
        },
        label: {
          formatter: '昨收',
          color: '#94a3b8',
          fontSize: 10,
          position: 'insideStartTop'
        },
        data: [{ yAxis: baseline }]
      }
    }]
  })
}

async function load() {
  const [intradayData, holdingList] = await Promise.all([
    getIntraday(),
    getHoldings()
  ])
  intraday.value = intradayData
  holdings.value = holdingList
  await nextTick()
  renderChart()
}

function handleResize() {
  if (chart) chart.resize()
}

onMounted(() => {
  load()
  window.addEventListener('resize', handleResize)
  if (chartRef.value && 'ResizeObserver' in window) {
    resizeObs = new ResizeObserver(() => chart && chart.resize())
    resizeObs.observe(chartRef.value)
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  if (resizeObs) resizeObs.disconnect()
  if (chart) {
    chart.dispose()
    chart = null
  }
})

watch(hasData, (v) => {
  if (v) nextTick(renderChart)
})
</script>

<style scoped>
.dashboard {
  display: flex;
  flex-direction: column;
  gap: var(--space-10);
}

/* ========== Hero ========== */
.hero {
  position: relative;
}
.hero-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--space-3);
}
.hero-label {
  color: var(--text-muted);
  font-size: var(--text-sm);
  letter-spacing: 0.5px;
  text-transform: uppercase;
  opacity: 0.85;
}
.hero-meta {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  color: var(--text-faint);
  font-size: var(--text-xs);
  font-family: var(--font-mono);
}
.dot {
  width: 7px;
  height: 7px;
  border-radius: var(--radius-full);
  background: var(--text-faint);
}
.dot.live {
  background: var(--up);
  box-shadow: 0 0 12px var(--up-glow);
  animation: pulseGlow 1.6s ease-in-out infinite;
}

.hero-value {
  display: flex;
  align-items: baseline;
  gap: var(--space-3);
  font-family: var(--font-mono);
  font-size: var(--text-hero);
  font-weight: var(--weight-thin);
  letter-spacing: -2px;
  line-height: 1.05;
  color: var(--text-primary);
  text-shadow: 0 0 60px rgba(96, 165, 250, 0.18);
}
.hero-currency {
  font-size: 38px;
  font-weight: var(--weight-light);
  color: var(--text-muted);
  letter-spacing: 0;
}

.hero-change {
  display: inline-flex;
  align-items: center;
  gap: var(--space-3);
  margin-top: var(--space-3);
  font-size: var(--text-md);
  font-weight: var(--weight-medium);
}
.hero-change .change-num {
  font-family: var(--font-mono);
  font-size: var(--text-xl);
}
.hero-change .change-pct {
  font-family: var(--font-mono);
  padding: 4px 10px;
  border-radius: var(--radius-sm);
  font-size: var(--text-base);
}
.hero-change .change-tag {
  color: var(--text-faint);
  font-size: var(--text-sm);
  font-weight: var(--weight-regular);
}

/* 涨跌着色 */
.is-up {
  color: var(--up);
}
.is-up .change-pct,
.kpi-value.is-up {
  /* 在 hero 与 kpi 都生效 */
}
.hero-change.is-up .change-pct {
  background: var(--up-soft);
}
.is-down {
  color: var(--down);
}
.hero-change.is-down .change-pct {
  background: var(--down-soft);
}
.is-flat {
  color: var(--text-secondary);
}
.hero-change.is-flat .change-pct {
  background: var(--bg-glass);
  color: var(--text-muted);
}

/* 走势图 */
.hero-chart-wrap {
  position: relative;
  margin-top: var(--space-6);
  height: 260px;
}
.hero-chart {
  width: 100%;
  height: 100%;
}
.chart-empty {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  color: var(--text-faint);
  font-size: var(--text-sm);
  border: 1px dashed var(--border-subtle);
  border-radius: var(--radius-lg);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.015), transparent);
}
.chart-empty-sub {
  font-size: var(--text-xs);
  color: var(--text-disabled);
}

/* ========== KPI ========== */
.kpi-row {
  display: grid;
  grid-template-columns: 1fr auto 1fr auto 1fr;
  align-items: center;
  padding: var(--space-6) var(--space-8);
  background: var(--bg-elevated);
  backdrop-filter: var(--blur-md);
  -webkit-backdrop-filter: var(--blur-md);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-xl);
}
.kpi {
  display: flex;
  flex-direction: column;
  gap: 6px;
  align-items: flex-start;
}
.kpi-label {
  font-size: var(--text-xs);
  color: var(--text-muted);
  letter-spacing: 0.4px;
  text-transform: uppercase;
}
.kpi-value {
  font-family: var(--font-mono);
  font-size: var(--text-xl);
  font-weight: var(--weight-medium);
  color: var(--text-primary);
}
.kpi-value.is-up { color: var(--up); }
.kpi-value.is-down { color: var(--down); }
.kpi-divider {
  width: 1px;
  height: 32px;
  background: linear-gradient(180deg, transparent, var(--border-default), transparent);
}

/* ========== 持仓列表 ========== */
.holdings-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: var(--space-4);
}
.section-title {
  margin: 0;
  font-size: var(--text-lg);
  font-weight: var(--weight-semibold);
  color: var(--text-primary);
  letter-spacing: 0.3px;
}
.holdings-count {
  font-family: var(--font-mono);
  font-size: var(--text-sm);
  color: var(--text-faint);
}
.holdings-empty {
  padding: var(--space-10) var(--space-6);
  text-align: center;
  color: var(--text-muted);
  font-size: var(--text-sm);
  border: 1px dashed var(--border-subtle);
  border-radius: var(--radius-lg);
}
.link-accent {
  color: var(--accent);
  text-decoration: none;
  border-bottom: 1px solid transparent;
  transition: border-color var(--duration-fast) var(--ease-out);
}
.link-accent:hover {
  border-bottom-color: var(--accent);
}

.holding-list {
  list-style: none;
  margin: 0;
  padding: 0;
  border-radius: var(--radius-lg);
  overflow: hidden;
  background: var(--bg-elevated);
  backdrop-filter: var(--blur-md);
  -webkit-backdrop-filter: var(--blur-md);
  border: 1px solid var(--border-subtle);
}
.holding-row {
  display: grid;
  grid-template-columns: 1fr auto auto auto auto;
  gap: var(--space-6);
  align-items: center;
  padding: var(--space-4) var(--space-5);
  cursor: pointer;
  border-bottom: 1px solid var(--border-subtle);
  transition: background var(--duration-fast) var(--ease-out);
}
.holding-row:last-child {
  border-bottom: none;
}
.holding-row:hover {
  background: var(--bg-glass);
}
.holding-name {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.fund-name {
  color: var(--text-primary);
  font-size: var(--text-base);
  font-weight: var(--weight-medium);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.fund-code {
  font-family: var(--font-mono);
  font-size: var(--text-xs);
  color: var(--text-faint);
  letter-spacing: 0.3px;
}
.holding-amount {
  font-size: var(--text-base);
  color: var(--text-secondary);
  font-feature-settings: "tnum";
}
.holding-yield {
  font-size: var(--text-base);
  font-weight: var(--weight-medium);
  min-width: 90px;
  text-align: right;
  font-feature-settings: "tnum";
}
.holding-yield.is-up { color: var(--up); }
.holding-yield.is-down { color: var(--down); }
.holding-yield.is-flat { color: var(--text-muted); }

.holding-daily {
  font-size: var(--text-base);
  font-weight: var(--weight-medium);
  min-width: 100px;
  text-align: right;
  font-feature-settings: "tnum";
}
.holding-daily.is-up { color: var(--up); }
.holding-daily.is-down { color: var(--down); }
.holding-daily.is-flat { color: var(--text-muted); }

.holding-change {
  font-size: var(--text-base);
  font-weight: var(--weight-medium);
  min-width: 80px;
  text-align: right;
  font-feature-settings: "tnum";
}
.holding-change.is-up { color: var(--up); }
.holding-change.is-down { color: var(--down); }
.holding-change.is-flat { color: var(--text-muted); }

/* 响应式 */
@media (max-width: 720px) {
  .hero-value {
    font-size: 56px;
  }
  .hero-currency {
    font-size: 24px;
  }
  .kpi-row {
    grid-template-columns: 1fr;
    gap: var(--space-4);
    padding: var(--space-5);
  }
  .kpi-divider {
    width: 100%;
    height: 1px;
    background: linear-gradient(90deg, transparent, var(--border-default), transparent);
  }
  .holding-row {
    grid-template-columns: 1fr auto;
    gap: var(--space-3);
  }
  .holding-amount {
    grid-column: 2;
    font-size: var(--text-sm);
  }
  .holding-change {
    grid-column: 2;
    text-align: right;
    font-size: var(--text-sm);
  }
}
</style>
