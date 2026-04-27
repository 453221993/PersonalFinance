<template>
  <div>
    <div class="page-header">
      <h3 class="section-title">收益日历</h3>
      <div>
        <el-date-picker
          v-model="currentMonth"
          type="month"
          placeholder="选择月份"
          value-format="YYYY-MM"
          @change="load"
        />
      </div>
    </div>

    <div class="calendar-grid">
      <div class="week-header" v-for="d in weekDays" :key="d">{{ d }}</div>
      <div
        v-for="cell in calendarCells"
        :key="cell.date"
        class="day-cell"
        :class="{ 'other-month': cell.otherMonth, 'today': cell.isToday }"
        :style="cellStyle(cell)"
      >
        <div class="day-number" :style="numberStyle(cell)">{{ cell.day }}</div>
        <div v-if="cell.profit !== null" class="day-profit" :style="profitStyle(cell)">
          {{ formatMoney(cell.profit) }}
        </div>
        <div v-else-if="!cell.isTradingDay && !cell.otherMonth" class="day-rest">休</div>
      </div>
    </div>

    <el-card style="margin-top:24px">
      <div style="display:flex;gap:32px">
        <div>
          <div class="label-text">本月合计</div>
          <div class="summary-value" :style="{ color: profitColor(monthTotal) }">
            {{ formatMoney(monthTotal) }}
          </div>
        </div>
        <div>
          <div class="label-text">本年累计</div>
          <div class="summary-value" :style="{ color: profitColor(yearTotal) }">
            {{ formatMoney(yearTotal) }}
          </div>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { getCalendar, getSummary } from '../api/modules/profits.js'

const weekDays = ['日', '一', '二', '三', '四', '五', '六']
const currentMonth = ref(new Date().toISOString().slice(0, 7))
const calendarData = ref([])
const yearSummary = ref([])

const monthTotal = computed(() => {
  return calendarData.value.reduce((sum, d) => sum + (d.profit || 0), 0)
})

const yearTotal = computed(() => {
  const year = currentMonth.value.slice(0, 4)
  const item = yearSummary.value.find(s => s.period === year)
  return item ? item.total_profit : 0
})

// 热力图归一化基准
const maxProfit = computed(() => {
  const vals = calendarData.value.filter(d => (d.profit || 0) > 0).map(d => d.profit)
  return vals.length ? Math.max(...vals) : 0
})
const maxLoss = computed(() => {
  const vals = calendarData.value.filter(d => (d.profit || 0) < 0).map(d => d.profit)
  return vals.length ? Math.min(...vals) : 0
})

const today = new Date()
const todayStr = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`

const calendarCells = computed(() => {
  const [year, month] = currentMonth.value.split('-').map(Number)
  const firstDay = new Date(year, month - 1, 1)
  const lastDay = new Date(year, month, 0)
  const startPadding = firstDay.getDay()
  const daysInMonth = lastDay.getDate()

  const profitMap = Object.fromEntries(calendarData.value.map(d => [d.date, d]))

  const cells = []
  // 上月补位
  for (let i = startPadding - 1; i >= 0; i--) {
    const d = new Date(year, month - 1, -i)
    const s = d.toISOString().slice(0, 10)
    cells.push({ date: s, day: d.getDate(), otherMonth: true, isWeekend: d.getDay() === 0 || d.getDay() === 6, profit: null, isTradingDay: true, isToday: s === todayStr })
  }
  // 当月
  for (let d = 1; d <= daysInMonth; d++) {
    const dateStr = `${year}-${String(month).padStart(2, '0')}-${String(d).padStart(2, '0')}`
    const dateObj = new Date(year, month - 1, d)
    const info = profitMap[dateStr]
    cells.push({
      date: dateStr,
      day: d,
      otherMonth: false,
      isWeekend: dateObj.getDay() === 0 || dateObj.getDay() === 6,
      profit: info ? info.profit : null,
      isTradingDay: info ? info.is_trading_day : true,
      isToday: dateStr === todayStr
    })
  }
  // 下月补位
  const remaining = 42 - cells.length
  for (let i = 1; i <= remaining; i++) {
    const d = new Date(year, month, i)
    const s = d.toISOString().slice(0, 10)
    cells.push({ date: s, day: d.getDate(), otherMonth: true, isWeekend: d.getDay() === 0 || d.getDay() === 6, profit: null, isTradingDay: true, isToday: s === todayStr })
  }
  return cells
})

function cellStyle(cell) {
  if (cell.otherMonth) return {}
  if (cell.profit !== null && cell.profit !== undefined) {
    const baseAlpha = 0.08
    const maxAlpha = 0.78
    if (cell.profit > 0 && maxProfit.value > 0) {
      const alpha = (cell.profit / maxProfit.value) * (maxAlpha - baseAlpha) + baseAlpha
      return { backgroundColor: `rgba(248, 113, 113, ${alpha})` }
    }
    if (cell.profit < 0 && maxLoss.value < 0) {
      const alpha = (Math.abs(cell.profit) / Math.abs(maxLoss.value)) * (maxAlpha - baseAlpha) + baseAlpha
      return { backgroundColor: `rgba(74, 222, 128, ${alpha})` }
    }
    return { backgroundColor: 'rgba(30, 35, 50, 0.4)' }
  }
  // 非交易日无数据
  if (!cell.isTradingDay) {
    return { backgroundColor: 'rgba(15, 20, 35, 0.9)' }
  }
  return { backgroundColor: 'rgba(30, 35, 50, 0.4)' }
}

function textAlpha(cell) {
  if (cell.profit !== null && cell.profit !== undefined) {
    const baseAlpha = 0.08
    const maxAlpha = 0.78
    if (cell.profit > 0 && maxProfit.value > 0) {
      return (cell.profit / maxProfit.value) * (maxAlpha - baseAlpha) + baseAlpha
    }
    if (cell.profit < 0 && maxLoss.value < 0) {
      return (Math.abs(cell.profit) / Math.abs(maxLoss.value)) * (maxAlpha - baseAlpha) + baseAlpha
    }
  }
  return 0
}

function numberStyle(cell) {
  const a = textAlpha(cell)
  if (a > 0.45) return { color: '#fff' }
  return { color: '#e2e8f0' }
}

function profitStyle(cell) {
  const a = textAlpha(cell)
  if (a > 0.45) return { color: '#fff', fontWeight: 'bold' }
  if (cell.profit > 0) return { color: '#f87171', fontWeight: 'bold' }
  if (cell.profit < 0) return { color: '#4ade80', fontWeight: 'bold' }
  return { color: '#e2e8f0' }
}

function profitColor(val) {
  if (val > 0) return '#f87171'
  if (val < 0) return '#4ade80'
  return '#e2e8f0'
}

function formatMoney(val) {
  if (val == null) return '-'
  const prefix = val > 0 ? '+' : ''
  return prefix + '¥' + val.toFixed(2)
}

async function load() {
  const [year, month] = currentMonth.value.split('-').map(Number)
  calendarData.value = await getCalendar(year, month)
  yearSummary.value = await getSummary('year')
}

onMounted(load)
watch(currentMonth, load)
</script>

<style scoped>
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.section-title {
  margin: 0;
  color: #e2e8f0;
  font-size: 18px;
  font-weight: 600;
}
.label-text {
  color: #64748b;
  font-size: 14px;
}
.summary-value {
  font-size: 20px;
  font-weight: bold;
}
.calendar-grid {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 1px;
  background: rgba(255,255,255,0.06);
  border: 1px solid rgba(255,255,255,0.06);
  border-radius: 8px;
  overflow: hidden;
}
.week-header {
  background: rgba(30, 35, 50, 0.8);
  text-align: center;
  padding: 10px 0;
  font-size: 14px;
  color: #94a3b8;
  font-weight: bold;
}
.day-cell {
  min-height: 80px;
  padding: 8px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  transition: transform 0.15s ease;
  cursor: default;
}
.day-cell:hover {
  transform: scale(1.03);
  z-index: 1;
}
.day-cell.today {
  box-shadow: inset 0 0 0 2px rgba(0, 0, 0, 0.45);
}
.day-cell.other-month {
  background: rgba(30, 35, 50, 0.2) !important;
  color: #475569;
}
.day-cell.other-month .day-number {
  color: #475569;
}
.day-number {
  font-size: 14px;
  margin-bottom: 4px;
}
.day-profit {
  font-size: 13px;
  font-weight: bold;
}
.day-rest {
  font-size: 13px;
  color: #475569;
}
</style>
