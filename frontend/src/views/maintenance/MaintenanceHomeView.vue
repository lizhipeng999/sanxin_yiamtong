<template>
  <div class="stack">
    <section class="hero-card">
      <div class="hero-top">
        <div>
          <div class="eyebrow">维修模块</div>
          <h2>设备 / 办公报修</h2>
        </div>
        <div class="status-pill">{{ isOfficeModuleAdmin(authStore.user?.roles) ? "行政处理入口" : "员工报修入口" }}</div>
      </div>
    </section>

    <section class="profile-card">
      <div class="avatar">{{ authStore.user?.name?.slice(0, 1) || "用" }}</div>
      <div class="profile-main">
        <div class="profile-name">{{ authStore.user?.name || "-" }}</div>
        <div class="profile-desc">{{ deptLine }}</div>
        <div class="profile-desc">{{ authStore.user?.position || "未设置职位" }}</div>
      </div>
    </section>

    <section class="section-card">
      <div class="section-head">
        <div>
          <div class="section-title">功能入口</div>
          <div class="section-sub">IT 与日常维修报修、评价与处理入口（权限按角色展示）</div>
        </div>
      </div>
      <div class="entry-grid">
        <button type="button" class="entry-btn" @click="router.push('/maintenance/apply')">
          <span class="entry-chip chip-a">报修</span>
          <span class="entry-title">IT保修申请与评价</span>
          <span class="entry-subtitle">提交工单、查看进度、维修完成后打分</span>
        </button>
        <button v-if="isOfficeModuleAdmin(authStore.user?.roles)" type="button" class="entry-btn" @click="router.push('/maintenance/inbox')">
          <span class="entry-chip chip-b">处理</span>
          <span class="entry-title">IT维修消息与结果</span>
          <span class="entry-subtitle">待办处理、归档查看、钉钉通知人</span>
        </button>
        <button type="button" class="entry-btn" @click="router.push('/maintenance/daily-apply')">
          <span class="entry-chip chip-c">日常</span>
          <span class="entry-title">日常维修申请与评价</span>
          <span class="entry-subtitle">提交工单、查看进度、处理完成后打分</span>
        </button>
        <button v-if="isOfficeModuleAdmin(authStore.user?.roles)" type="button" class="entry-btn" @click="router.push('/maintenance/daily-inbox')">
          <span class="entry-chip chip-d">处理</span>
          <span class="entry-title">日常维修消息与结果</span>
          <span class="entry-subtitle">待办处理、归档查看（与 IT 共用钉钉通知人）</span>
        </button>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "../../stores/auth";
import { isOfficeModuleAdmin } from "../../utils/officeAccess";

const router = useRouter();
const authStore = useAuthStore();
authStore.loadFromStorage();

const deptLine = computed(
  () =>
    authStore.user?.department_full_name ||
    authStore.user?.department_name ||
    (authStore.user?.department_names?.length ? authStore.user!.department_names!.join("、") : "") ||
    "未设置部门"
);
</script>

<style scoped>
.stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.hero-card,
.profile-card,
.section-card {
  background: #fff;
  border-radius: 18px;
  padding: 18px 16px;
  box-shadow: 0 12px 32px rgba(15, 23, 42, 0.06);
}

.hero-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}

.eyebrow {
  font-size: 12px;
  font-weight: 600;
  color: #059669;
  text-transform: uppercase;
  letter-spacing: 0.06em;
}

.hero-card h2 {
  margin: 6px 0 0;
  font-size: 22px;
  color: #0f172a;
}

.status-pill {
  flex-shrink: 0;
  font-size: 12px;
  font-weight: 600;
  padding: 8px 12px;
  border-radius: 999px;
  background: linear-gradient(135deg, #d1fae5, #a7f3d0);
  color: #065f46;
}

.profile-card {
  display: flex;
  align-items: center;
  gap: 14px;
}

.avatar {
  width: 52px;
  height: 52px;
  border-radius: 16px;
  background: linear-gradient(135deg, #059669, #0d9488);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 22px;
  font-weight: 700;
}

.profile-name {
  font-size: 17px;
  font-weight: 700;
  color: #0f172a;
}

.profile-desc {
  margin-top: 4px;
  font-size: 13px;
  color: #64748b;
}

.section-head {
  margin-bottom: 12px;
}

.section-title {
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.section-sub {
  margin-top: 4px;
  font-size: 13px;
  color: #64748b;
}

.entry-grid {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.entry-btn {
  text-align: left;
  border: none;
  border-radius: 16px;
  padding: 14px 14px;
  background: linear-gradient(180deg, #f8fafc, #f1f5f9);
  cursor: pointer;
  box-shadow: inset 0 0 0 1px rgba(148, 163, 184, 0.25);
}

.entry-btn:active {
  opacity: 0.92;
}

.entry-chip {
  display: inline-block;
  font-size: 11px;
  font-weight: 700;
  padding: 4px 8px;
  border-radius: 8px;
  margin-bottom: 8px;
}

.chip-a {
  background: #d1fae5;
  color: #065f46;
}

.chip-b {
  background: #cffafe;
  color: #155e75;
}

.chip-c {
  background: #fef3c7;
  color: #92400e;
}

.chip-d {
  background: #e0e7ff;
  color: #3730a3;
}

.entry-title {
  display: block;
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.entry-subtitle {
  display: block;
  margin-top: 6px;
  font-size: 13px;
  color: #64748b;
  line-height: 1.45;
}
</style>
