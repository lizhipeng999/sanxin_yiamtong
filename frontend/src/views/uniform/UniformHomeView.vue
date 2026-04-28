<template>
  <div class="stack">
    <section class="hero-card">
      <div class="hero-top">
        <div>
          <div class="eyebrow">工衣模块</div>
          <h2>首页概览</h2>
        </div>
        <div class="status-pill" :class="statusPillClass">
          {{ statusPillText }}
        </div>
      </div>

      <div class="hero-stats">
        <div class="metric-card">
          <span class="metric-label">规格种类</span>
          <strong>{{ skuCount }}</strong>
          <small>性别·码数·规格组合</small>
        </div>
        <div class="metric-card">
          <span class="metric-label">在库总件数</span>
          <strong>{{ totalPieces }}</strong>
          <small>实时汇总</small>
        </div>
        <div class="metric-card">
          <span class="metric-label">零库存 SKU</span>
          <strong>{{ zeroStockSkus }}</strong>
          <small>可联系行政补货</small>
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
          <div class="section-sub">普通员工仅「工衣领用」；行政人员显示全部入口</div>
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
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { storeToRefs } from "pinia";
import { useRouter } from "vue-router";
import { fetchCurrentUser, type CurrentUser } from "../../api/user";
import { useAuthStore } from "../../stores/auth";
import { useUniformDataStore } from "../../stores/uniformData";
import { isOfficeModuleAdmin } from "../../utils/officeAccess";

const router = useRouter();
const authStore = useAuthStore();
const uniformDataStore = useUniformDataStore();
const { uniformStock } = storeToRefs(uniformDataStore);
const currentUser = ref<CurrentUser | null>(null);
const stockRows = computed(() => uniformStock.value ?? []);

const allEntries = [
  {
    path: "/uniform/issues",
    title: "工衣领用",
    subtitle: "登记领用并通知行政",
    tag: "高频",
    accent: "chip-emerald"
  },
  {
    path: "/uniform/stock",
    title: "工衣库存",
    subtitle: "按性别、码数、规格查看在库",
    tag: "看板",
    accent: "chip-orange"
  },
  {
    path: "/uniform/batch-outbound",
    title: "批量出库",
    subtitle: "活动或大批量出库",
    tag: "活动",
    accent: "chip-amber"
  },
  {
    path: "/uniform/inbound",
    title: "工衣录入",
    subtitle: "单行或 Excel 批量入库",
    tag: "入库",
    accent: "chip-sky"
  }
];

/** 与布局区「临时赋权」一致：以 Pinia 为准（赋权/解除后即刻反映到功能入口） */
const isOfficeModuleAdminUser = computed(() =>
  isOfficeModuleAdmin(authStore.user?.roles ?? currentUser.value?.roles)
);

const visibleEntries = computed(() => {
  if (isOfficeModuleAdminUser.value) return allEntries;
  return allEntries.filter((e) => e.path === "/uniform/issues");
});

const currentDepartmentName = computed(
  () => currentUser.value?.department_full_name || currentUser.value?.department_name || "未识别部门"
);

const skuCount = computed(() => stockRows.value.length);
const totalPieces = computed(() => stockRows.value.reduce((s, r) => s + (r.current_stock || 0), 0));
const zeroStockSkus = computed(() => stockRows.value.filter((r) => (r.current_stock || 0) === 0).length);

const statusPillClass = computed(() => {
  if (!skuCount.value) return "warning";
  if (zeroStockSkus.value > 0) return "warning";
  return "safe";
});

const statusPillText = computed(() => {
  if (!skuCount.value) return "暂无库存数据";
  if (zeroStockSkus.value > 0) return "部分规格待补货";
  return "在库正常";
});

async function loadOverview() {
  try {
    currentUser.value = await fetchCurrentUser();
    authStore.patchUser({ roles: currentUser.value.roles ?? [] });
  } catch {
    currentUser.value = null;
  }
  try {
    await uniformDataStore.ensureUniformStock();
  } catch {
    /* ignore */
  }
}

onMounted(loadOverview);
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
  background: linear-gradient(135deg, #0f172a 0%, #0e7490 45%, #0891b2 78%, #22d3ee);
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
  background: linear-gradient(135deg, #0891b2, #2563eb);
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

.chip-emerald {
  background: #dcfce7;
  color: #047857;
}

.chip-orange {
  background: #ffedd5;
  color: #c2410c;
}

.chip-amber {
  background: #fef3c7;
  color: #b45309;
}

.chip-sky {
  background: #e0f2fe;
  color: #0369a1;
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
</style>
