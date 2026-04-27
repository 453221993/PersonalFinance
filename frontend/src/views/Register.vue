<template>
  <div class="login-page">
    <el-card class="login-card">
      <h2 class="login-title">注册</h2>
      <el-form :model="form" label-width="0" @keyup.enter="handleRegister">
        <el-form-item>
          <el-input v-model="form.username" placeholder="用户名" prefix-icon="User" />
        </el-form-item>
        <el-form-item>
          <el-input v-model="form.phone" placeholder="手机号（可选）" prefix-icon="Phone" />
        </el-form-item>
        <el-form-item>
          <el-input v-model="form.password" type="password" placeholder="密码" prefix-icon="Lock" />
        </el-form-item>
        <el-form-item>
          <el-input v-model="form.confirm" type="password" placeholder="确认密码" prefix-icon="Lock" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleRegister" style="width:100%">注册</el-button>
        </el-form-item>
        <div style="text-align:center">
          <el-button text @click="$router.push('/login')">已有账号？去登录</el-button>
        </div>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { register } from '../api/modules/auth.js'

const router = useRouter()
const form = reactive({ username: '', phone: '', password: '', confirm: '' })

async function handleRegister() {
  if (!form.username || !form.password) {
    ElMessage.warning('请输入用户名和密码')
    return
  }
  if (form.password !== form.confirm) {
    ElMessage.warning('两次密码不一致')
    return
  }
  try {
    await register({ username: form.username, phone: form.phone || null, password: form.password })
    ElMessage.success('注册成功，请登录')
    router.push('/login')
  } catch (e) {
    // handled by interceptor
  }
}
</script>

<style scoped>
.login-page {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 100vh;
  background: radial-gradient(ellipse at top, #0f172a 0%, #0a0e1a 60%);
}
.login-card {
  width: 360px;
  padding: 12px;
  border-radius: 16px;
}
.login-title {
  text-align: center;
  margin-bottom: 24px;
  color: #e2e8f0;
}
</style>
