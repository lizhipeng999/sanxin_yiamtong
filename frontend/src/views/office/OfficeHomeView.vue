<template>
  <div class="stack">
    <section class="hero-card">
      <div class="hero-top">
        <div>
          <div class="eyebrow">办公用品模块</div>
          <h2>部门领用明细</h2>
        </div>
        <div class="status-pill" :class="statusPillClass">
          {{ statusPillText }}
        </div>
      </div>

      <div class="hero-stats">
        <div class="metric-card">
          <span class="metric-label">部门领用金额</span>
          <strong>{{ formatMoney(currentDepartmentStat?.total_amount) }}</strong>
          <small>{{ departmentDisplayName }}</small>
        </div>
        <div class="metric-card">
          <span class="metric-label">人均费用</span>
          <strong>{{ formatMoney(currentDepartmentStat?.avg_amount) }}</strong>
          <small>阈值 {{ formatMoney(currentDepartmentStat?.threshold_amount || 30) }} 元</small>
        </div>
        <div class="metric-card">
          <span class="metric-label">本人领用金额</span>
          <strong>{{ formatMoney(myMonthlyAmount) }}</strong>
          <small>{{ currentUser?.name || "当前用户" }}</small>
        </div>
      </div>
    </section>

    <section class="profile-card">
      <div class="avatar">{{ currentUser?.name?.slice(0, 1) || "用" }}</div>
      <div class="profile-main">
        <div class="profile-name">{{ currentUser?.name || "-" }}</div>
        <div class="profile-desc">{{ currentDepartmentName }}</div>
        <div class="profile-desc">{{ currentUser?.position || "未设置职位" }}</div>
      </div>
    </section>

    <section class="section-card">
      <div class="section-head">
        <div>
          <div class="section-title">功能入口</div>
          <div class="section-sub">优先覆盖展示链路和手机操作体验</div>
        </div>
      </div>
      <div class="entry-grid">
        <button
          v-for="entry in visibleEntries"
          :key="entry.path"
          type="button"
          class="entry-btn"
          @click="router.push(entry.path)"
        >
          <span class="entry-chip" :class="entry.accent">{{ entry.tag }}</span>
          <span class="entry-title">{{ entry.title }}</span>
          <span class="entry-subtitle">{{ entry.subtitle }}</span>
        </button>
      </div>
    </section>

    <section v-if="isOfficeModuleAdminUser" class="section-card">
      <div class="section-head">
        <div>
          <div class="section-title">最近消息</div>
          <div class="section-sub">预警与系统提示会在这里优先展示</div>
        </div>
        <button type="button" class="text-btn" @click="router.push('/office/messages')">查看全部</button>
      </div>

      <div v-if="!recentMessages.length" class="empty-state">暂无消息，触发超30元预警后会显示在这里。</div>
      <div v-for="item in recentMessages" :key="item.id" class="message-item" :class="{ unread: !item.is_read }">
        <div class="message-row">
          <div class="message-title">{{ item.title }}</div>
          <span class="message-tag" :class="{ read: item.is_read }">{{ item.is_read ? "已读" : "未读" }}</span>
        </div>
        <div class="message-content">{{ item.content }}</div>
        <div class="message-time">{{ formatDateTime(item.created_at) }}</div>
      </div>
    </section>

    <section v-if="showDevTools" class="section-card dev-card">
      <div class="section-title">开发联调</div>
      <div class="section-sub">仅本地开发构建（Vite dev）且当前账号为系统管理员时显示：临时角色与展示用月度领用归零。</div>
      <div class="dev-buttons">
        <button type="button" class="grant-btn" :disabled="granting || revoking || deptResetting" @click="grantMyself">
          {{ granting ? "赋权中..." : "给当前账号临时赋权" }}
        </button>
        <button type="button" class="revoke-btn" :disabled="granting || revoking || deptResetting" @click="revokeMyself">
          {{ revoking ? "解除中..." : "解除赋权" }}
        </button>
      </div>

      <div class="dev-reset-block">
        <div class="dev-reset-title">部门展示用月度领用归零</div>
        <p class="dev-reset-desc">
          指定部门：该部门人员在所选统计月内「展示用」已领用金额归零（不删领用记录）；新领用/批量出库在归零后数值上继续累计；并清除该部门该月人均超标预警及关联消息。
        </p>
        <label class="dev-field">
          <span>统计月</span>
          <input v-model="deptResetMonth" type="month" class="dev-input" />
        </label>
        <label class="dev-field">
          <span>部门 ID</span>
          <input v-model="deptResetDeptId" class="dev-input" placeholder="与人员表 department_id 一致（可与名称二选一）" />
        </label>
        <label class="dev-field">
          <span>部门名称</span>
          <input v-model="deptResetDeptName" class="dev-input" placeholder="精确或模糊匹配用户表部门名" />
        </label>
        <button
          type="button"
          class="dev-reset-btn"
          :disabled="deptResetting || granting || revoking"
          @click="onDeptMonthlyDisplayReset"
        >
          {{ deptResetting ? "处理中..." : "执行部门展示归零" }}
        </button>
      </div>
    </section>
  </div>

  <BaseToast :show="toast.show" :title="toast.title" :message="toast.message" :type="toast.type" />
</template>

<script setup lang="ts">
import { computed, onActivated, onMounted, reactive, ref } from "vue";
import { storeToRefs } from "pinia";
import { useRouter } from "vue-router";
import BaseToast from "../../components/BaseToast.vue";
import { useAuthStore } from "../../stores/auth";
import { useOfficeOverviewStore } from "../../stores/officeOverview";
import { bootstrapMyRoles, revokeMyRoles } from "../../api/admin";
import { devResetDeptMonthlyDisplay } from "../../api/office";
import { fetchCurrentUser, type CurrentUser } from "../../api/user";
import { formatDateTime, formatHttpError, formatMoney, nowLocalInputValue } from "../../utils/format";
import { isOfficeModuleAdmin, isSystemAdmin } from "../../utils/officeAccess";

const router = useRouter();
const authStore = useAuthStore();
const overviewStore = useOfficeOverviewStore();
const { stats, myMonthlyAmount, departmentUserCount, recentMessages } = storeToRefs(overviewStore);
const currentUser = ref<CurrentUser | null>(null);
const granting = ref(false);
const revoking = ref(false);
const deptResetMonth = ref(nowLocalInputValue().slice(0, 7));
const deptResetDeptId = ref("");
const deptResetDeptName = ref("");
const deptResetting = ref(false);

const toast = reactive({
  show: false,
  title: "",
  message: "",
  type: "success" as "success" | "warning" | "error"
});

const allEntries = [
  { path: "/office/items", title: "新物品录入", subtitle: "单个录入、Excel 批量导入、导出总表", tag: "基础", accent: "chip-blue" },
  { path: "/office/purchases", title: "采购录入", subtitle: "登记采购，库存即时增加", tag: "入库", accent: "chip-sky" },
  { path: "/office/issues", title: "领用申请", subtitle: "手机几步完成一次领用", tag: "高频", accent: "chip-emerald" },
  { path: "/office/batch-outbound", title: "批量出库", subtitle: "活动或大批量领用一次出库", tag: "活动", accent: "chip-amber" },
  { path: "/office/stock", title: "当前库存", subtitle: "低库存一眼可见", tag: "看板", accent: "chip-orange" },
  { path: "/office/stats", title: "月度统计", subtitle: "部门人均费用与超标状态", tag: "重点", accent: "chip-rose" },
  { path: "/office/messages", title: "我的消息", subtitle: "预警提醒和已读处理", tag: "提醒", accent: "chip-slate" }
];

const isOfficeModuleAdminUser = computed(() => isOfficeModuleAdmin(currentUser.value?.roles));

const visibleEntries = computed(() => {
  if (isOfficeModuleAdminUser.value) return allEntries;
  return allEntries.filter((e) => e.path === "/office/issues");
});

/** 仅开发构建 + 系统管理员可见（行政管理员与普通员工不可见） */
const showDevTools = computed(() => import.meta.env.DEV && isSystemAdmin(authStore.user?.roles));

const currentDepartmentName = computed(() => {
  return currentUser.value?.department_full_name || currentUser.value?.department_name || "未识别部门";
});

const currentDepartmentStat = computed(() => {
  const departmentName = currentUser.value?.department_full_name || currentUser.value?.department_name || "";
  if (!departmentName) {
    return null;
  }
  const shortDeptName = currentUser.value?.department_name || "";
  return (
    stats.value.find((item) => item.department_name === departmentName || item.department_id === currentUser.value?.department_id) ||
    (shortDeptName ? stats.value.find((item) => item.department_name?.includes(shortDeptName)) : null) ||
    null
  );
});

const departmentDisplayName = computed(() => {
  const name = currentDepartmentName.value;
  if (name === "未识别部门") return name;
  const count =
    departmentUserCount.value != null
      ? departmentUserCount.value
      : currentDepartmentStat.value?.user_count;
  if (count != null) return `${name}：${count}人`;
  return name;
});

const statusPillClass = computed(() => {
  const stat = currentDepartmentStat.value;
  if (!stat) return "safe";
  const threshold = stat.threshold_amount || 30;
  const ratio = threshold > 0 ? stat.avg_amount / threshold : 0;
  if (ratio >= 1) return "danger";
  if (ratio >= 0.8) return "warning";
  return "safe";
});

const statusPillText = computed(() => {
  const stat = currentDepartmentStat.value;
  if (!stat) return "本月正常";
  const threshold = stat.threshold_amount || 30;
  const ratio = threshold > 0 ? stat.avg_amount / threshold : 0;
  if (ratio >= 1) return "本月超标";
  if (ratio >= 0.8) return "本月即将超标";
  return "本月正常";
});

function showToast(title: string, message = "", type: "success" | "warning" | "error" = "success") {
  toast.show = true;
  toast.title = title;
  toast.message = message;
  toast.type = type;
  window.setTimeout(() => {
    toast.show = false;
  }, 2400);
}

async function loadOverview() {
  const statMonth = nowLocalInputValue().slice(0, 7);
  currentUser.value = await fetchCurrentUser();
  authStore.patchUser({ roles: currentUser.value.roles ?? [] });
  if (currentUser.value?.department_id && !deptResetDeptId.value.trim()) {
    deptResetDeptId.value = currentUser.value.department_id;
  }
  if (currentUser.value?.department_name && !deptResetDeptName.value.trim()) {
    deptResetDeptName.value = currentUser.value.department_name;
  }
  await overviewStore.refreshRecentMessages(isOfficeModuleAdmin(currentUser.value?.roles));
  await overviewStore.refreshMonthlyMetrics(statMonth);
}

async function grantMyself() {
  granting.value = true;
  try {
    const data = await bootstrapMyRoles();
    showToast("赋权成功", `已授予：${data.granted_roles.join("、")}`);
    await loadOverview();
  } catch (error: any) {
    showToast("赋权失败", error?.response?.data?.message || error?.message || "请稍后重试", "error");
  } finally {
    granting.value = false;
  }
}

async function revokeMyself() {
  revoking.value = true;
  try {
    const data = await revokeMyRoles();
    showToast("解除成功", data.revoked_roles.length ? `已解除：${data.revoked_roles.join("、")}` : "当前无临时角色可解除");
    await loadOverview();
  } catch (error: any) {
    showToast("解除失败", error?.response?.data?.message || error?.message || "请稍后重试", "error");
  } finally {
    revoking.value = false;
  }
}

async function onDeptMonthlyDisplayReset() {
  if (!deptResetDeptId.value.trim() && !deptResetDeptName.value.trim()) {
    showToast("请填写部门", "填写部门 ID 或部门名称至少一项", "warning");
    return;
  }
  const ok = window.confirm(
    `确认对统计月 ${deptResetMonth.value} 的指定部门执行「展示用归零」？\n领用记录不会删除；预警消息将按部门与月份清除。`
  );
  if (!ok) return;
  deptResetting.value = true;
  try {
    const res = await devResetDeptMonthlyDisplay({
      stat_month: deptResetMonth.value || undefined,
      department_id: deptResetDeptId.value.trim() || undefined,
      department_name: deptResetDeptName.value.trim() || undefined
    });
    showToast(
      "已处理",
      `部门 ${res.department_id}，已更新 ${res.users_offset_updated} 人偏移；清除预警 ${res.warning_records_cleared} 条`,
      "success"
    );
    await loadOverview();
  } catch (e: unknown) {
    showToast("操作失败", formatHttpError(e), "error");
  } finally {
    deptResetting.value = false;
  }
}

const isFirstTabActivation = ref(true);

onMounted(loadOverview);
onActivated(() => {
  if (isFirstTabActivation.value) {
    isFirstTabActivation.value = false;
    return;
  }
  void overviewStore.refreshMonthlyMetrics();
  void overviewStore.refreshRecentMessages(isOfficeModuleAdmin(authStore.user?.roles));
});
</script>

<style scoped>
.stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.hero-card,
.profile-card,
.section-card {
  border-radius: 24px;
  padding: 18px;
  box-shadow: 0 16px 34px rgba(15, 23, 42, 0.08);
}

.hero-card {
  background: linear-gradient(135deg, #0f172a, #2563eb 68%, #38bdf8);
  color: #fff;
}

.hero-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.eyebrow {
  font-size: 12px;
  opacity: 0.78;
}

.hero-card h2 {
  margin: 10px 0 0;
  font-size: 28px;
  line-height: 1.15;
}

.status-pill {
  flex: 0 0 auto;
  border-radius: 999px;
  padding: 7px 12px;
  font-size: 12px;
  font-weight: 700;
}

.status-pill.safe {
  background: rgba(134, 239, 172, 0.18);
  color: #dcfce7;
}

.status-pill.warning {
  background: rgba(251, 191, 36, 0.25);
  color: #fef3c7;
}

.status-pill.danger {
  background: rgba(254, 202, 202, 0.18);
  color: #fee2e2;
}

.hero-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-top: 16px;
  align-items: stretch;
}

.metric-card {
  display: grid;
  grid-template-rows: 1fr 1fr 1fr;
  align-items: center;
  justify-items: start;
  border-radius: 20px;
  padding: 14px;
  background: rgba(255, 255, 255, 0.12);
  backdrop-filter: blur(8px);
  min-height: 100px;
}

.metric-label {
  display: block;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.76);
}

.metric-card strong {
  display: block;
  font-size: 20px;
  line-height: 1.2;
  word-break: break-all;
}

.metric-card small {
  display: block;
  font-size: 11px;
  color: rgba(255, 255, 255, 0.72);
  line-height: 1.4;
}

.profile-card,
.section-card {
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(14px);
}

.profile-card {
  display: flex;
  align-items: center;
  gap: 14px;
}

.avatar {
  width: 54px;
  height: 54px;
  border-radius: 18px;
  background: linear-gradient(135deg, #2563eb, #22c55e);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
  font-weight: 700;
}

.profile-main {
  min-width: 0;
}

.profile-name {
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}

.profile-desc {
  margin-top: 4px;
  font-size: 13px;
  color: #64748b;
  line-height: 1.5;
  word-break: break-all;
}

.section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.section-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.section-title {
  font-size: 17px;
  font-weight: 700;
  color: #0f172a;
}

.section-sub {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.5;
  color: #64748b;
}

.text-btn {
  border: none;
  background: transparent;
  color: #2563eb;
  font-size: 13px;
  font-weight: 600;
}

.entry-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.entry-btn {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
  border: none;
  border-radius: 20px;
  padding: 16px 14px;
  background: linear-gradient(180deg, rgba(248, 250, 252, 0.96), rgba(241, 245, 249, 0.96));
  box-shadow: inset 0 0 0 1px rgba(148, 163, 184, 0.12);
}

.entry-chip {
  display: inline-flex;
  border-radius: 999px;
  padding: 5px 8px;
  font-size: 11px;
  font-weight: 700;
}

.chip-blue {
  background: #dbeafe;
  color: #1d4ed8;
}

.chip-sky {
  background: #e0f2fe;
  color: #0369a1;
}

.chip-emerald {
  background: #dcfce7;
  color: #047857;
}

.chip-amber {
  background: #fef3c7;
  color: #b45309;
}

.chip-orange {
  background: #ffedd5;
  color: #c2410c;
}

.chip-rose {
  background: #ffe4e6;
  color: #be123c;
}

.chip-slate {
  background: #e2e8f0;
  color: #334155;
}

.entry-title {
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.entry-subtitle {
  font-size: 12px;
  line-height: 1.55;
  color: #64748b;
  text-align: left;
}

.empty-state {
  border-radius: 18px;
  padding: 16px;
  background: #f8fafc;
  color: #64748b;
  font-size: 13px;
}

.message-item {
  border-radius: 18px;
  padding: 14px;
  background: #f8fafc;
}

.message-item + .message-item {
  margin-top: 10px;
}

.message-item.unread {
  background: linear-gradient(180deg, #fff7ed, #fffbeb);
  box-shadow: inset 0 0 0 1px rgba(249, 115, 22, 0.12);
}

.message-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.message-title {
  font-size: 15px;
  font-weight: 700;
  color: #0f172a;
}

.message-tag {
  flex: 0 0 auto;
  border-radius: 999px;
  padding: 4px 8px;
  background: #fee2e2;
  color: #b91c1c;
  font-size: 11px;
  font-weight: 700;
}

.message-tag.read {
  background: #e2e8f0;
  color: #475569;
}

.message-content {
  margin-top: 8px;
  font-size: 13px;
  line-height: 1.6;
  color: #475569;
}

.message-time {
  margin-top: 8px;
  font-size: 11px;
  color: #94a3b8;
}

.dev-card {
  border: 1px dashed rgba(59, 130, 246, 0.26);
}

.dev-buttons {
  display: flex;
  gap: 12px;
  margin-top: 12px;
}

.dev-buttons button {
  flex: 1;
}

.grant-btn,
.revoke-btn {
  border: none;
  border-radius: 16px;
  padding: 13px 16px;
  font-size: 14px;
  font-weight: 700;
}

.grant-btn {
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
}

.revoke-btn {
  background: #f1f5f9;
  color: #64748b;
}

.revoke-btn:hover:not(:disabled) {
  background: #e2e8f0;
}

.dev-reset-block {
  margin-top: 18px;
  padding-top: 16px;
  border-top: 1px dashed rgba(234, 88, 12, 0.35);
}

.dev-reset-title {
  font-size: 15px;
  font-weight: 800;
  color: #9a3412;
}

.dev-reset-desc {
  margin: 8px 0 12px;
  font-size: 12px;
  line-height: 1.55;
  color: #b45309;
}

.dev-field {
  display: block;
  margin-bottom: 10px;
}

.dev-field span {
  display: block;
  margin-bottom: 4px;
  font-size: 11px;
  font-weight: 700;
  color: #92400e;
}

.dev-input {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid #fcd34d;
  border-radius: 14px;
  padding: 10px 12px;
  font-size: 14px;
  background: #fff;
  color: #0f172a;
}

.dev-reset-btn {
  margin-top: 6px;
  width: 100%;
  border: none;
  border-radius: 16px;
  padding: 12px 14px;
  font-size: 13px;
  font-weight: 800;
  background: linear-gradient(135deg, #ea580c, #c2410c);
  color: #fff;
}

.dev-reset-btn:disabled {
  opacity: 0.55;
}
</style>
