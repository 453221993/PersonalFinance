<template>
  <div>
    <h3 class="section-title">用户管理</h3>
    <el-table :data="users" border style="border-radius:8px;overflow:hidden;margin-top:16px">
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="username" label="用户名" />
      <el-table-column prop="phone" label="手机号" />
      <el-table-column prop="is_admin" label="是否管理员" width="120">
        <template #default="{ row }">
          <el-tag :type="row.is_admin ? 'danger' : 'info'">{{ row.is_admin ? '是' : '否' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="注册时间" width="180">
        <template #default="{ row }">
          {{ new Date(row.created_at).toLocaleString() }}
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { getUsers } from '../api/modules/admin.js'

const users = ref([])

async function load() {
  users.value = await getUsers()
}

onMounted(load)
</script>

<style scoped>
.section-title {
  margin: 0;
  color: #e2e8f0;
  font-size: 18px;
  font-weight: 600;
}
</style>
