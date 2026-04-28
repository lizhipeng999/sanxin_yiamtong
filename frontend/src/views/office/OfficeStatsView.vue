<template>
  <div class="stack">
    <section class="toolbar-card">
      <div class="section-title">月度统计</div>
      <div class="section-sub">按部门查看总金额、人数、人均费用，并高亮显示超30元的部门。</div>

      <div class="toolbar">
        <input v-model="statMonth" type="month" />
        <button class="primary-btn" @click="loadStats">查询</button>
      </div>

      <div class="action-row">
        <button class="warn-btn" :disabled="checking" @click="checkWarnings">
          {{ checking ? "检查中..." : "手动触发预警检查" }}
        </button>
      </div>

      <div class="summary-grid">
        <div class="metric">
          <span>部门数</span>
          <strong>{{ stats.length }}</strong>
        </div>
        <div class="metric metric-warn">
          <span>超标部门</span>
          <strong>{{ exceededCount }}</strong>
        </div>
      </div>
    </section>

    <section class="list-card">
      <div v-if="!stats.length" class="empty-state">当前月份暂无统计结果，先录入领用后再查看。</div>

      <div
        v-for="item in stats"
        :key="item.department_id + item.stat_month"
        class="stat-card"
        :class="{ exceeded: item.exceeded }"
      >
        <div class="stat-top">
          <div>
            <div class="title">{{ item.department_name || item.department_id }}</div>
            <div class="sub">{{ monthLabel(item.stat_month) }} / 部门人数 {{ item.user_count }}</div>
          </div>
          <span class="status-tag" :class="item.exceeded ? 'tag-danger' : 'tag-safe'">
            {{ item.exceeded ? "超标" : "正常" }}
          </span>
        </div>

        <div class="stat-grid">
          <div class="stat-box">
            <span>总金额</span>
            <strong>{{ formatMoney(item.total_amount) }}</strong>
          </div>
          <div class="stat-box">
            <span>人均费用</span>
            <strong>{{ formatMoney(item.avg_amount) }}</strong>
          </div>
        </div>

        <div class="footer-line" :class="{ warning: item.exceeded }">
          阈值 {{ formatMoney(item.threshold_amount) }} 元 / 人 {{ item.exceeded ? "，已生成预警条件" : "，未超标" }}
        </div>
      </div>
    </section>
  </div>

  <BaseToast :show="toast.show" :title="toast.title" :message="toast.message" :type="toast.type" />
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import BaseToast from "../../components/BaseToast.vue";
import { useOfficeMessageSyncAfterChange } from "../../composables/useOfficeMessageSyncAfterChange";
import { fetchDepartmentMonthlyStats, triggerWarningCheck, type DepartmentMonthlyStat } from "../../api/office";
import { formatMoney, monthLabel, nowLocalInputValue } from "../../utils/format";

const requestOfficeMessageSync = useOfficeMessageSyncAfterChange();

const statMonth = ref(nowLocalInputValue().slice(0, 7));
const stats = ref<DepartmentMonthlyStat[]>([]);
const checking = ref(false);

const toast = reactive({
  show: false,
  title: "",
  message: "",
  type: "success" as "success" | "warning" | "error"
});

const exceededCount = computed(() => stats.value.filter((item) => item.exceeded).length);

function showToast(title: string, message = "", type: "success" | "warning" | "error" = "success") {
  toast.show = true;
  toast.title = title;
  toast.message = message;
  toast.type = type;
  window.setTimeout(() => {
    toast.show = false;
  }, 2200);
}

async function loadStats() {
  stats.value = await fetchDepartmentMonthlyStats(statMonth.value);
}

async function checkWarnings() {
  checking.value = true;
  try {
    const warnings = await triggerWarningCheck(statMonth.value, 30);
    showToast("预警检查完成", `本次命中 ${warnings.length} 条超标记录`);
    await loadStats();
    requestOfficeMessageSync();
  } catch (error: any) {
    showToast("预警检查失败", error?.response?.data?.message || error?.message || "请稍后重试", "error");
  } finally {
    checking.value = false;
  }
}

onMounted(loadStats);
</script>

<style scoped>
.stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.toolbar-card,
.list-card {
  background: rgba(255, 255, 255, 0.9);
  border-radius: 24px;
  padding: 18px;
  box-shadow: 0 16px 34px rgba(15, 23, 42, 0.08);
}

.section-title {
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}

.section-sub {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.55;
  color: #64748b;
}

.toolbar {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 10px;
  margin-top: 14px;
}

input {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid #dbe4f0;
  border-radius: 16px;
  padding: 12px 14px;
  font-size: 14px;
  background: #f8fafc;
}

.action-row {
  margin-top: 12px;
}

.primary-btn,
.warn-btn {
  border: none;
  border-radius: 16px;
  padding: 12px 14px;
  font-size: 14px;
  font-weight: 700;
}

.primary-btn {
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
}

.warn-btn {
  width: 100%;
  background: linear-gradient(135deg, #f97316, #fb7185);
  color: #fff;
}

.summary-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-top: 14px;
}

.metric {
  border-radius: 18px;
  padding: 14px;
  background: #f8fafc;
}

.metric span {
  display: block;
  font-size: 12px;
  color: #64748b;
}

.metric strong {
  display: block;
  margin-top: 8px;
  font-size: 28px;
  line-height: 1;
  color: #0f172a;
}

.metric-warn {
  background: #fff1f2;
}

.metric-warn strong {
  color: #be123c;
}

.empty-state {
  border-radius: 18px;
  padding: 16px;
  background: #f8fafc;
  color: #64748b;
  font-size: 13px;
}

.stat-card {
  border-radius: 20px;
  padding: 16px;
  background: #f8fafc;
}

.stat-card + .stat-card {
  margin-top: 12px;
}

.stat-card.exceeded {
  background: linear-gradient(180deg, #fff1f2, #fff7ed);
  box-shadow: inset 0 0 0 1px rgba(239, 68, 68, 0.16);
}

.stat-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.title {
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.sub {
  margin-top: 6px;
  font-size: 12px;
  color: #64748b;
}

.status-tag {
  flex: 0 0 auto;
  border-radius: 999px;
  padding: 5px 10px;
  font-size: 11px;
  font-weight: 700;
}

.tag-safe {
  background: #dcfce7;
  color: #047857;
}

.tag-danger {
  background: #fee2e2;
  color: #b91c1c;
}

.stat-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin-top: 14px;
}

.stat-box {
  border-radius: 16px;
  padding: 12px;
  background: rgba(255, 255, 255, 0.84);
}

.stat-box span {
  display: block;
  font-size: 12px;
  color: #64748b;
}

.stat-box strong {
  display: block;
  margin-top: 6px;
  font-size: 24px;
  color: #0f172a;
}

.footer-line {
  margin-top: 14px;
  font-size: 12px;
  color: #64748b;
}

.footer-line.warning {
  color: #b91c1c;
  font-weight: 600;
}
</style>
