<template>
  <div class="page">
    <section class="hero">
      <button type="button" class="back-home-btn" @click="router.push('/home')" title="返回首页">
        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M19 12H5M12 19l-7-7 7-7"/>
        </svg>
        <span>返回首页</span>
      </button>
      <div class="hero-badge">行政模块 / 办公用品</div>
      <h1>{{ currentTitle }}</h1>
      <p>{{ currentDesc }}</p>
    </section>

    <nav class="nav">
      <button
        v-for="item in navItems"
        :key="item.path"
        type="button"
        class="nav-btn"
        :class="{
          active: route.path === item.path,
          'nav-unread': item.path === '/office/messages' && unreadCount > 0
        }"
        @click="router.push(item.path)"
      >
        <span class="nav-label">{{ item.label }}</span>
        <span class="nav-sub">{{ item.short }}</span>
      </button>
    </nav>

    <main class="content">
      <!-- 办公内 Tab 切换保持各页实例与滚动等状态；离开 /office 布局卸载后缓存清空，再进会 beginOfficeSession 重拉 -->
      <router-view v-slot="{ Component }">
        <KeepAlive :max="20">
          <component :is="Component" :key="route.fullPath" />
        </KeepAlive>
      </router-view>
    </main>

    <BaseToast
      :show="officeToast.show"
      :title="officeToast.title"
      :message="officeToast.message"
      :type="officeToast.type"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, provide, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import BaseToast from "../../components/BaseToast.vue";
import { fetchMyMessages } from "../../api/message";
import { syncOfficeMessages } from "../../api/office";
import { fetchCurrentUser } from "../../api/user";
import { useAuthStore } from "../../stores/auth";
import { useOfficeDataStore } from "../../stores/officeData";
import { useOfficeOverviewStore } from "../../stores/officeOverview";
import { isOfficeModuleAdmin } from "../../utils/officeAccess";
import { officeMessageSyncAfterChangeKey } from "../../composables/useOfficeMessageSyncAfterChange";

/** 预拉取各 Tab  chunk，减少第一次点击 Tab 时的等待（不挂载页面，只下载代码） */
function prefetchOfficeTabChunks() {
  return Promise.all([
    import("./OfficeHomeView.vue"),
    import("./OfficeStockView.vue"),
    import("./OfficeIssuesView.vue"),
    import("./OfficeBatchOutboundView.vue"),
    import("./OfficeStatsView.vue"),
    import("./MyMessagesView.vue"),
    import("./OfficePurchasesView.vue"),
    import("./OfficeItemsView.vue")
  ]);
}

const router = useRouter();
const route = useRoute();
const authStore = useAuthStore();
const officeDataStore = useOfficeDataStore();
const officeOverviewStore = useOfficeOverviewStore();

const unreadCount = ref(0);

/** 未读数：管理员在「消息」Tab 上显示角标；非管理员无该入口但计数仍更新，供自动同步后的提示判断 */
async function refreshUnreadBadge() {
  try {
    const list = await fetchMyMessages();
    unreadCount.value = list.filter((m) => !m.is_read).length;
  } catch {
    unreadCount.value = 0;
  }
}

function syncUnreadCount(n: number) {
  unreadCount.value = n;
}

provide("officeSyncUnreadCount", syncUnreadCount);

const officeToast = reactive({
  show: false,
  title: "",
  message: "",
  type: "warning" as "success" | "warning" | "error"
});

let officeToastTimer: ReturnType<typeof setTimeout> | null = null;

function showOfficeMessageToast(title: string, message: string, type: "success" | "warning" | "error" = "warning") {
  if (officeToastTimer) {
    clearTimeout(officeToastTimer);
    officeToastTimer = null;
  }
  officeToast.title = title;
  officeToast.message = message;
  officeToast.type = type;
  officeToast.show = true;
  officeToastTimer = setTimeout(() => {
    officeToast.show = false;
    officeToastTimer = null;
  }, 3600);
}

/**
 * 与「消息」页「同步所有消息」相同的后端逻辑：低库存消息 + 当月部门人均费用预警。
 * 在领用/出库/采购等变更后后台调用，并提示有新预警时弹出通知。
 */
async function runOfficeMessageSyncAfterDataChange() {
  const prevUnread = unreadCount.value;
  try {
    const data = await syncOfficeMessages();
    await refreshUnreadBadge();
    const low = data.low_stock_item_count ?? 0;
    const dept = data.dept_warning_count ?? 0;
    const orphan = data.orphan_messages_cleared ?? 0;
    const nowUnread = unreadCount.value;

    const summary: string[] = [];
    if (orphan > 0) summary.push(`已清理无效低库存消息 ${orphan} 条`);
    if (low > 0) summary.push(`低库存预警已核对 ${low} 项`);
    if (dept > 0) summary.push(`人均费用预警已更新 ${dept} 条`);

    const shouldNotify = summary.length > 0 || nowUnread > prevUnread;

    if (shouldNotify) {
      const detail =
        summary.length > 0
          ? `${summary.join("；")}。`
          : nowUnread > prevUnread
            ? `未读预警 ${nowUnread} 条（较操作前增加）。`
            : `当前有 ${nowUnread} 条未读预警。`;
      showOfficeMessageToast("消息预警已同步", `${detail}可打开「消息 / 预警」查看。`, "warning");
    }
  } catch {
    /* 静默失败，不掩盖领用/出库成功提示 */
  } finally {
    void officeOverviewStore.refreshMonthlyMetrics();
    void officeOverviewStore.refreshRecentMessages(isOfficeModuleAdmin(authStore.user?.roles));
  }
}

function requestOfficeMessageSyncAfterDataChange() {
  void runOfficeMessageSyncAfterDataChange();
}

provide(officeMessageSyncAfterChangeKey, requestOfficeMessageSyncAfterDataChange);

const allNavItems = [
  { label: "首页", short: "概览", path: "/office" },
  { label: "领用", short: "登记", path: "/office/issues" },
  { label: "库存", short: "补货", path: "/office/stock" },
  { label: "批量出库", short: "活动", path: "/office/batch-outbound" },
  { label: "统计", short: "月度", path: "/office/stats" },
  { label: "消息", short: "预警", path: "/office/messages" },
  { label: "采购", short: "入库", path: "/office/purchases" },
  { label: "物品", short: "新物品录入", path: "/office/items" }
];

const navItems = computed(() => {
  const roles = authStore.user?.roles;
  if (isOfficeModuleAdmin(roles)) return allNavItems;
  return allNavItems.filter((i) => i.path === "/office" || i.path === "/office/issues");
});

onMounted(async () => {
  officeDataStore.beginOfficeSession();
  void prefetchOfficeTabChunks();
  try {
    const me = await fetchCurrentUser();
    authStore.patchUser({ roles: me.roles ?? [] });
  } catch {
    /* 保留本地 roles */
  }
  refreshUnreadBadge();
});

onBeforeUnmount(() => {
  officeDataStore.persistOnLeave();
});
watch(
  () => route.path,
  (path) => {
    if (path === "/office/messages") return;
    refreshUnreadBadge();
  }
);

const pageMeta: Record<string, { title: string; desc: string }> = {
  "/office": {
    title: "办公用品",
    desc: "手机上即可完成库存查看、领用登记、月度统计和预警追踪。"
  },
  "/office/stock": {
    title: "当前库存",
    desc: "一眼看到库存余量、安全库存和低库存补货提醒。"
  },
  "/office/issues": {
    title: "领用登记",
    desc: "面向手机使用优化，尽量 2 到 3 步完成一次登记。"
  },
  "/office/batch-outbound": {
    title: "批量出库",
    desc: "活动或大批量领用，一次选择多种物品和数量出库，支持查询出库明细。"
  },
  "/office/stats": {
    title: "月度统计",
    desc: "按部门查看本月总金额、人均费用与超标状态。"
  },
  "/office/messages": {
    title: "我的消息",
    desc: "查看办公用品费用预警，并及时标记处理。"
  },
  "/office/purchases": {
    title: "采购录入",
    desc: "登记采购入库，刷新后即可在库存中看到变更。"
  },
  "/office/items": {
    title: "新物品录入",
    desc: "单个新增、Excel 批量导入、导出总表、导入记录查询与备份下载。"
  }
};

const currentTitle = computed(() => pageMeta[route.path]?.title || "办公用品");
const currentDesc = computed(() => pageMeta[route.path]?.desc || "办公用品移动端展示版");
</script>

<style scoped>
.page {
  min-height: 100vh;
  background:
    radial-gradient(circle at top left, rgba(59, 130, 246, 0.12), transparent 32%),
    linear-gradient(180deg, #f8fbff 0%, #f5f7fb 48%, #eef2f7 100%);
}

.hero {
  position: relative;
  padding: 52px 16px 18px;
  color: #fff;
  background: linear-gradient(180deg, rgba(15, 23, 42, 0.96), rgba(37, 99, 235, 0.94));
}

.back-home-btn {
  position: absolute;
  top: 14px;
  left: 14px;
  display: flex;
  align-items: center;
  gap: 6px;
  border: none;
  border-radius: 14px;
  padding: 8px 12px;
  background: rgba(255, 255, 255, 0.2);
  color: #fff;
  font-size: 13px;
  font-weight: 600;
  backdrop-filter: blur(8px);
}

.back-home-btn:active {
  background: rgba(255, 255, 255, 0.3);
}

.hero-badge {
  position: absolute;
  top: 14px;
  right: 14px;
  display: inline-flex;
  align-items: center;
  padding: 8px 12px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.2);
  color: #fff;
  font-size: 13px;
  font-weight: 600;
  backdrop-filter: blur(8px);
}

.hero h1 {
  margin: 12px 0 6px;
  font-size: 26px;
  line-height: 1.2;
}

.hero p {
  margin: 0;
  max-width: 92%;
  font-size: 13px;
  line-height: 1.6;
  color: rgba(255, 255, 255, 0.86);
}

.nav {
  display: flex;
  gap: 10px;
  padding: 14px 16px 0;
  overflow-x: auto;
  scrollbar-width: none;
}

.nav::-webkit-scrollbar {
  display: none;
}

.nav-btn {
  flex: 0 0 auto;
  min-width: 74px;
  border: none;
  border-radius: 18px;
  padding: 12px 14px;
  background: rgba(255, 255, 255, 0.85);
  color: #334155;
  box-shadow: 0 10px 30px rgba(15, 23, 42, 0.08);
}

.nav-btn.active {
  background: linear-gradient(135deg, #2563eb, #0ea5e9);
  color: #fff;
}

/* 有未读时「消息/预警」白底入口改为橙色提示；全部已读后恢复默认白底 */
.nav-btn.nav-unread:not(.active) {
  background: linear-gradient(180deg, #ffedd5, #fed7aa);
  color: #9a3412;
  box-shadow: 0 10px 28px rgba(234, 88, 12, 0.2);
}

.nav-btn.nav-unread:not(.active) .nav-sub {
  color: rgba(154, 52, 18, 0.75);
  opacity: 1;
}

.nav-btn.nav-unread.active {
  box-shadow: 0 0 0 2px rgba(251, 146, 60, 0.75), 0 10px 30px rgba(15, 23, 42, 0.12);
}

.nav-label,
.nav-sub {
  display: block;
}

.nav-label {
  font-size: 14px;
  font-weight: 700;
}

.nav-sub {
  margin-top: 3px;
  font-size: 11px;
  opacity: 0.78;
}

.content {
  padding: 16px 16px 28px;
}
</style>
