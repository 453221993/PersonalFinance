<template>
  <div>
    <div class="page-header">
      <h3 class="section-title">持仓管理</h3>
      <el-button type="primary" @click="showAdd = true">添加持仓</el-button>
    </div>

    <el-table :data="holdings" border style="border-radius:8px;overflow:hidden">
      <el-table-column prop="fund_name" label="基金名称">
        <template #default="{ row }">
          <el-link type="primary" @click="$router.push(`/fund/${row.fund_code}`)">{{ row.fund_name }}</el-link>
        </template>
      </el-table-column>
      <el-table-column prop="fund_code" label="基金代码" width="120" />
      <el-table-column label="持仓金额" width="140">
        <template #default="{ row }">
          <span v-if="!row._editing" class="table-text">{{ formatMoney(row.amount) }}</span>
          <el-input v-else v-model.number="row._editAmount" size="small" />
        </template>
      </el-table-column>
      <el-table-column label="持有收益" width="140">
        <template #default="{ row }">
          <span v-if="!row._editing" :style="{ color: profitColor(row.total_profit) }">{{ formatMoney(row.total_profit) }}</span>
          <el-input v-else v-model.number="row._editProfit" size="small" />
        </template>
      </el-table-column>
      <el-table-column label="持有收益率" width="120">
        <template #default="{ row }">
          <span :style="{ color: profitColor(row.total_profit) }">{{ formatYield(row) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="当日预估" width="140">
        <template #default="{ row }">
          <span :style="{ color: profitColor(row.daily_profit) }">{{ formatMoney(row.daily_profit) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="当前净值" width="120">
        <template #default="{ row }">
          <span class="table-text">{{ row.latest_nav || row.estimate_nav || '-' }}</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="160">
        <template #default="{ row }">
          <template v-if="!row._editing">
            <el-button size="small" @click="startEdit(row)">编辑</el-button>
            <el-button size="small" type="danger" @click="remove(row.id)">删除</el-button>
          </template>
          <template v-else>
            <el-button size="small" type="primary" :loading="row._submitting" @click="saveEdit(row)">保存</el-button>
            <el-button size="small" @click="row._editing = false">取消</el-button>
          </template>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="showAdd" title="添加持仓" width="400px">
      <el-form :model="addForm" label-width="90px">
        <el-form-item label="基金">
          <el-select-v2
            v-model="addForm.fund_code"
            :options="fundOptions"
            placeholder="搜索基金代码或名称"
            clearable
            filterable
            remote
            :remote-method="searchRemote"
            :loading="searching"
            style="width:100%"
          />
        </el-form-item>
        <el-form-item label="持仓金额">
          <el-input v-model.number="addForm.amount" placeholder="当前持仓总市值" />
        </el-form-item>
        <el-form-item label="持有收益">
          <el-input v-model.number="addForm.total_profit" placeholder="当前累计收益（可负）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAdd = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitAdd">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getHoldings, createHolding, updateHolding, deleteHolding, searchFunds } from '../api/modules/holdings.js'

const holdings = ref([])
const showAdd = ref(false)
const addForm = ref({ fund_code: '', amount: null, total_profit: null })
const fundOptions = ref([])
const searching = ref(false)
const submitting = ref(false)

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

function formatYield(row) {
  if (!row.cost_nav || row.cost_nav <= 0) return '-'
  const costBasis = row.shares * row.cost_nav
  if (!costBasis) return '-'
  const pct = (row.total_profit / costBasis) * 100
  const sign = pct > 0 ? '+' : ''
  return `${sign}${pct.toFixed(2)}%`
}

async function load() {
  holdings.value = await getHoldings()
}

async function searchRemote(q) {
  if (!q || q.length < 2) return
  searching.value = true
  const res = await searchFunds(q)
  fundOptions.value = res.map(i => ({ value: i.code, label: `${i.code} ${i.name || ''}` }))
  searching.value = false
}

async function submitAdd() {
  if (!addForm.value.fund_code || addForm.value.amount == null) {
    ElMessage.warning('请选择基金并输入持仓金额')
    return
  }
  if (submitting.value) return
  submitting.value = true
  try {
    await createHolding({
      fund_code: addForm.value.fund_code,
      amount: addForm.value.amount,
      total_profit: addForm.value.total_profit || 0
    })
    ElMessage.success('添加成功')
    showAdd.value = false
    addForm.value = { fund_code: '', amount: null, total_profit: null }
    await load()
  } catch (e) {
    // handled by interceptor
  } finally {
    submitting.value = false
  }
}

function startEdit(row) {
  row._editing = true
  row._editAmount = row.amount
  row._editProfit = row.total_profit
}

async function saveEdit(row) {
  if (row._submitting) return
  row._submitting = true
  try {
    await updateHolding(row.id, { amount: row._editAmount, total_profit: row._editProfit })
    ElMessage.success('更新成功')
    row._editing = false
    await load()
  } catch (e) {
    // handled by interceptor
  } finally {
    row._submitting = false
  }
}

async function remove(id) {
  await ElMessageBox.confirm('确认删除该持仓？', '提示', { type: 'warning' })
  await deleteHolding(id)
  ElMessage.success('删除成功')
  await load()
}

onMounted(load)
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
.table-text {
  color: #e2e8f0;
}
</style>
