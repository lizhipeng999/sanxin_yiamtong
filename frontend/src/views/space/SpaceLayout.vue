<template>
  <div class="page">
    <section class="hero">
      <button type="button" class="back-home-btn" @click="router.push('/home')" title="返回首页">
        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        <span>返回首页</span>
      </button>
      <div class="hero-badge">空间模块 / 电子卡位图</div>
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
          'nav-unread': item.path === '/space/expiry-alerts' && unreadCount > 0
        }"
        @click="router.push(item.path)"
      >
        <span class="nav-label">{{ item.label }}</span>
        <span class="nav-sub">{{ item.short }}</span>
      </button>
    </nav>

    <main class="content">
      <router-view v-slot="{ Component }">
        <KeepAlive :max="20">
          <component :is="Component" :key="route.fullPath" />
        </KeepAlive>
      </router-view>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, provide, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useSpaceDataStore } from "../../stores/spaceData";
import { useAuthStore } from "../../stores/auth";
import { isOfficeModuleAdmin } from "../../utils/officeAccess";
import { fetchCurrentUser } from "../../api/user";
import { fetchFireEquipments } from "../../api/fireEquipment";
import { buildFireExpiryAlerts } from "../../utils/fireExpiryAlerts";

function prefetchSpaceTabChunks() {
  return Promise.all([
    import("./SpaceHomeView.vue"),
    import("./SpaceMeetingRoomsView.vue"),
    import("./SpaceFireEquipmentView.vue"),
    import("./SpaceExpiryAlertsView.vue")
  ]);
}

const router = useRouter();
const route = useRoute();
const spaceDataStore = useSpaceDataStore();
const authStore = useAuthStore();
const unreadCount = ref(0);
const spaceAlertReadStoragePrefix = "space-fire-expiry-read-v1:";

function syncUnreadCount(n: number) {
  unreadCount.value = n;
}

provide("spaceSyncUnreadCount", syncUnreadCount);

function readStorageKey(uid: number): string {
  return `${spaceAlertReadStoragePrefix}${uid || 0}`;
}

async function refreshExpiryUnreadBadge() {
  if (!isOfficeModuleAdmin(authStore.user?.roles)) {
    unreadCount.value = 0;
    return;
  }
  try {
    const [me, rows] = await Promise.all([fetchCurrentUser(), fetchFireEquipments()]);
    const alerts = buildFireExpiryAlerts(rows);
    const raw = localStorage.getItem(readStorageKey(me.id || 0));
    const readIds = new Set<string>(raw ? ((JSON.parse(raw) as string[]) || []) : []);
    unreadCount.value = alerts.filter((a) => !readIds.has(a.id)).length;
  } catch {
    unreadCount.value = 0;
  }
}

const allNavItems = [
  { label: "首页", short: "概览", path: "/space" },
  { label: "会议室预约", short: "预约", path: "/space/meeting-rooms" },
  { label: "灭火用具", short: "台账", path: "/space/fire-equipment" },
  { label: "临期通知", short: "预警", path: "/space/expiry-alerts" }
];

const navItems = computed(() => {
  authStore.loadFromStorage();
  if (isOfficeModuleAdmin(authStore.user?.roles)) {
    return allNavItems;
  }
  return allNavItems.filter((item) => item.path === "/space" || item.path === "/space/meeting-rooms");
});

const pageMeta: Record<string, { title: string; desc: string }> = {
  "/space": {
    title: "电子卡位图",
    desc: "以空间为底座，串联会议室与消防设施等业务入口；后续与首页 3D 卡位联动。"
  },
  "/space/meeting-rooms": {
    title: "会议室预约",
    desc: "与电子工位图一致：11F 会议室；10F 1号、2号、3号会议室；预约占用与查询。"
  },
  "/space/fire-equipment": {
    title: "灭火用具数据",
    desc: "灭火器、消火栓等点位与巡检数据台账，支撑合规与日常巡检。"
  },
  "/space/expiry-alerts": {
    title: "临期通知",
    desc: "按 10F / 11F 汇总 40 天内质保到期物品，支持未读提醒与标记已读。"
  }
};

const currentTitle = computed(() => pageMeta[route.path]?.title || "电子卡位图");
const currentDesc = computed(() => pageMeta[route.path]?.desc || "空间模块移动端展示版");

onMounted(() => {
  spaceDataStore.beginSpaceSession();
  void prefetchSpaceTabChunks();
  authStore.loadFromStorage();
  void refreshExpiryUnreadBadge();
});

onBeforeUnmount(() => {
  spaceDataStore.persistOnLeave();
});

watch(
  () => route.path,
  (path) => {
    if (path === "/space/expiry-alerts") return;
    void refreshExpiryUnreadBadge();
  }
);
</script>

<style scoped>
.page {
  min-height: 100vh;
  background:
    radial-gradient(circle at top left, rgba(14, 165, 233, 0.12), transparent 32%),
    linear-gradient(180deg, #f8fbff 0%, #f5f7fb 48%, #eef2f7 100%);
}

.hero {
  position: relative;
  padding: 52px 16px 18px;
  color: #fff;
  background: linear-gradient(180deg, rgba(15, 23, 42, 0.96), rgba(14, 116, 144, 0.92));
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
  background: linear-gradient(135deg, #0ea5e9, #0284c7);
  color: #fff;
}

.nav-btn.nav-unread {
  border: 1px solid #fb7185;
  background: #fff1f2;
}

.nav-btn.nav-unread.active {
  border: none;
  background: linear-gradient(135deg, #e11d48, #be123c);
  color: #fff;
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
