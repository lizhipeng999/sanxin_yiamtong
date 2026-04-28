<template>
  <div class="ticket-filter">
    <div class="filter-title">查询</div>
    <label class="filter-field">
      <span class="filter-label">故障描述</span>
      <input v-model.trim="fault" class="input filter-input" type="search" placeholder="关键词，模糊匹配" />
    </label>
    <label class="filter-field">
      <span class="filter-label">处理结果</span>
      <input v-model.trim="result" class="input filter-input" type="search" placeholder="关键词，模糊匹配" />
    </label>
    <label class="filter-field">
      <span class="filter-label">时间范围（北京时间）</span>
      <select v-model="timeField" class="input filter-select">
        <option value="created">提交时间</option>
        <option value="expected">期望维修时间</option>
        <option value="handled">处理完成时间</option>
      </select>
    </label>
    <div class="filter-time-row">
      <label class="filter-field filter-field-grow">
        <span class="filter-label">开始</span>
        <input v-model="timeStart" class="input filter-input" type="datetime-local" />
      </label>
      <label class="filter-field filter-field-grow">
        <span class="filter-label">结束</span>
        <input v-model="timeEnd" class="input filter-input" type="datetime-local" />
      </label>
    </div>
    <div v-if="$slots.extra" class="filter-extra">
      <slot name="extra"></slot>
    </div>
    <div class="filter-actions">
      <button type="button" class="filter-search-btn" @click="emit('search')">搜索</button>
      <button type="button" class="filter-reset-btn" @click="emit('reset')">清空条件</button>
      <span class="filter-hint">共 {{ totalCount }} 条，当前显示 {{ shownCount }} 条</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { MaintenanceTicketTimeField } from "../../utils/maintenanceTicketSearch";

defineProps<{
  totalCount: number;
  shownCount: number;
}>();

const emit = defineEmits<{
  search: [];
  reset: [];
}>();

const fault = defineModel<string>("fault", { default: "" });
const result = defineModel<string>("result", { default: "" });
const timeField = defineModel<MaintenanceTicketTimeField>("timeField", { default: "created" });
const timeStart = defineModel<string>("timeStart", { default: "" });
const timeEnd = defineModel<string>("timeEnd", { default: "" });
</script>

<style scoped>
.ticket-filter {
  margin-bottom: 14px;
  padding: 14px 12px;
  border-radius: 16px;
  background: #f8fafc;
  box-shadow: inset 0 0 0 1px #e2e8f0;
}

.filter-title {
  font-size: 14px;
  font-weight: 700;
  color: #0f766e;
  margin-bottom: 12px;
}

.filter-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 12px;
}

.filter-field-grow {
  flex: 1;
  min-width: 0;
  margin-bottom: 0;
}

.filter-label {
  font-size: 12px;
  font-weight: 600;
  color: #64748b;
}

.filter-input,
.filter-select {
  width: 100%;
}

.input {
  border-radius: 12px;
  border: 1px solid #e2e8f0;
  padding: 10px 12px;
  font-size: 15px;
  box-sizing: border-box;
}

.filter-select {
  cursor: pointer;
  appearance: auto;
  background: #fff;
}

.filter-time-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 12px;
}

.filter-extra {
  margin-bottom: 12px;
}

.filter-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 14px;
  margin-top: 4px;
}

.filter-search-btn {
  border: none;
  border-radius: 12px;
  padding: 8px 18px;
  font-size: 13px;
  font-weight: 700;
  color: #fff;
  background: linear-gradient(135deg, #059669, #0d9488);
  box-shadow: 0 4px 12px rgba(5, 150, 105, 0.25);
}

.filter-search-btn:active {
  filter: brightness(0.96);
}

.filter-reset-btn {
  border: 1px solid #cbd5e1;
  border-radius: 12px;
  padding: 8px 14px;
  font-size: 13px;
  font-weight: 600;
  color: #475569;
  background: #fff;
}

.filter-reset-btn:active {
  background: #f1f5f9;
}

.filter-hint {
  font-size: 12px;
  color: #94a3b8;
}
</style>
