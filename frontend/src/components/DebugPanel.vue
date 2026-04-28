<template>
  <div class="debug-panel">
    <h3 class="debug-title">调试信息（开发环境 · 仅系统管理员）</h3>
    <div class="item">
      <div class="item-label">钉钉环境</div>
      <div class="item-value">{{ isDingTalkEnv ? "是" : "否" }}</div>
    </div>
    <div class="item">
      <div class="item-label">authCode</div>
      <div class="item-value">{{ authCode || "-" }}</div>
    </div>
    <div class="item">
      <div class="item-label">前端域名</div>
      <div class="item-value">{{ frontendOrigin }}</div>
    </div>
    <div class="item">
      <div class="item-label">API 地址</div>
      <div class="item-value">{{ apiBase }}</div>
    </div>
    <div class="item">
      <div class="item-label">登录响应</div>
      <div class="item-value">{{ loginResponse }}</div>
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  isDingTalkEnv: boolean;
  authCode: string;
  frontendOrigin: string;
  apiBase: string;
  loginResponse: string;
}>();
</script>

<style scoped>
.debug-panel {
  width: 100%;
  max-width: 420px;
  margin: 0 auto;
  padding: 12px 14px;
  border-radius: 12px;
  background: #f9fafb;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.06);
  font-size: 14px;
  box-sizing: border-box;
}

.debug-title {
  margin: 0 0 8px;
  font-size: 15px;
  color: #111827;
}

.item {
  margin-bottom: 6px;
}

.item-label {
  font-size: 13px;
  color: #6b7280;
  margin-bottom: 2px;
}

.item-value {
  font-size: 14px;
  color: #111827;
  word-break: break-all;
  white-space: normal;
  overflow-wrap: anywhere;
}
</style>

