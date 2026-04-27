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
        :class="{ 'other-month': cell.otherMonth, 'weekend': cell.isWeekend }"
      >
        <div class="day-number">{{ cell.day }}</div>
        <div v-if="cell.profit !== null" class="day-profit" :style="{ color: profitColor(cell.profit) }">
          {{ formatMoney(cell.profit) }}
        </div>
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

const calendarCells = computed(() => {
  const [year, month] = currentMonth.value.split('-').map(Number)
  const firstDay = new Date(year, month - 1, 1)
  const lastDay = new Date(year, month, 0)
  const startPadding = firstDay.getDay()
  const daysInMonth = lastDay.getDate()

  const cells = []
  for (let i = startPadding - 1; i >= 0; i--) {
    const d = new Date(year, month - 1, -i)
    cells.push({ date: d.toISOString().slice(0, 10), day: d.getDate(), otherMonth: true, isWeekend: d.getDay() === 0 || d.getDay() === 6, profit: null })
  }
  const profitMap = Object.fromEntries(calendarData.value.map(d => [d.date, d.profit]))
  for (let d = 1; d <= daysInMonth; d++) {
    const dateStr = `${year}-${String(month).padStart(2, '0')}-${String(d).padStart(2, '0')}`
    const dateObj = new Date(year, month - 1, d)
    cells.push({
      date: dateStr,
      day: d,
      otherMonth: false,
      isWeekend: dateObj.getDay() === 0 || dateObj.getDay() === 6,
      profit: profitMap[dateStr] !== undefined ? profitMap[dateStr] : null
    })
  }
  const remaining = 42 - cells.length
  for (let i = 1; i <= remaining; i++) {
    const d = new Date(year, month, i)
    cells.push({ date: d.toISOString().slice(0, 10), day: d.getDate(), otherMonth: true, isWeekend: d.getDay() === 0 || d.getDay() === 6, profit: null })
  }
  return cells
})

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
  background: rgba(30, 35, 50, 0.4);
  min-height: 80px;
  padding: 8px;
  display: flex;
  flex-direction: column;
}
.day-cell.other-month { background: rgba(30, 35, 50, 0.2); color: #475569; }
.day-cell.weekend { background: rgba(30, 35, 50, 0.3); }
.day-number { font-size: 14px; color: #e2e8f0; margin-bottom: 4px; }
.day-profit { font-size: 13px; font-weight: bold; }
</style>
