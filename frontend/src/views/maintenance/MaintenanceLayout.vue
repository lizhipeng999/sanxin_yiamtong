<template>
  <div class="page">
    <section class="hero">
      <button type="button" class="back-home-btn" @click="router.push('/home')" title="返回首页">
        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        <span>返回首页</span>
      </button>
      <div class="hero-badge">行政模块 / 维修</div>
      <h1>{{ currentTitle }}</h1>
      <p>{{ currentDesc }}</p>
    </section>

    <nav class="nav">
      <button
        v-for="item in navItems"
        :key="item.path"
        type="button"
        class="nav-btn"
        :class="{ active: route.path === item.path }"
        @click="router.push(item.path)"
      >
        <span class="nav-label">{{ item.label }}</span>
        <span class="nav-sub">{{ item.short }}</span>
      </button>
    </nav>

    <main class="content">
      <router-view v-slot="{ Component }">
        <KeepAlive :max="12">
          <component :is="Component" :key="route.fullPath" />
        </KeepAlive>
      </router-view>
    </main>

    <BaseToast :show="toast.show" :title="toast.title" :message="toast.message" :type="toast.type" />
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, provide, reactive } from "vue";
import { useRoute, useRouter } from "vue-router";
import BaseToast from "../../components/BaseToast.vue";
import { fetchCurrentUser } from "../../api/user";
import { useAuthStore } from "../../stores/auth";
import { useMaintenanceDataStore } from "../../stores/maintenanceData";
import { isOfficeModuleAdmin, isSystemAdmin } from "../../utils/officeAccess";

function prefetchMaintenanceChunks() {
  return Promise.all([
    import("./MaintenanceHomeView.vue"),
    import("./MaintenanceApplyView.vue"),
    import("./MaintenanceInboxView.vue"),
    import("./MaintenanceAllTicketsOverviewView.vue")
  ]);
}

const router = useRouter();
const route = useRoute();
const authStore = useAuthStore();
const maintenanceStore = useMaintenanceDataStore();

const toast = reactive({
  show: false,
  title: "",
  message: "",
  type: "success" as "success" | "warning" | "error"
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

provide("maintenanceShowToast", showToast);

const adminOnlyPaths = new Set(["/maintenance/inbox", "/maintenance/daily-inbox"]);
/** 仅 system_admin 可见（office_admin 也不展示） */
const systemAdminOnlyPaths = new Set(["/maintenance/all-tickets-overview"]);

const allNavItems = [
  { label: "首页概览", short: "总览", path: "/maintenance" },
  { label: "IT报修申请", short: "申请/评价", path: "/maintenance/apply" },
  { label: "IT维修消息", short: "结果/通知", path: "/maintenance/inbox" },
  { label: "日常维修申请", short: "申请/评价", path: "/maintenance/daily-apply" },
  { label: "日常维修消息", short: "结果/通知", path: "/maintenance/daily-inbox" },
  { label: "所有工单概览", short: "系统管理", path: "/maintenance/all-tickets-overview" }
];

const navItems = computed(() => {
  const roles = authStore.user?.roles;
  const base = allNavItems.filter((i) => {
    if (systemAdminOnlyPaths.has(i.path)) {
      return isSystemAdmin(roles);
    }
    return true;
  });
  if (isOfficeModuleAdmin(roles)) return base;
  return base.filter((i) => !adminOnlyPaths.has(i.path));
});

const pageMeta: Record<string, { title: string; desc: string }> = {
  "/maintenance": {
    title: "设备/办公维修",
    desc: "报修提交、处理闭环与用户评价，与行政钉钉通知联动。"
  },
  "/maintenance/apply": {
    title: "IT保修申请与评价",
    desc: "填写座位与故障信息；维修完成后请在此打分，完结工单。"
  },
  "/maintenance/inbox": {
    title: "IT维修消息与结果",
    desc: "待处理工单、已处理归档与钉钉通知人配置。"
  },
  "/maintenance/daily-apply": {
    title: "日常维修申请与评价",
    desc: "填写座位与故障信息；处理完成后请在此打分，完结工单。"
  },
  "/maintenance/daily-inbox": {
    title: "日常维修消息与结果",
    desc: "待处理工单、已处理归档与钉钉通知人配置（与 IT 共用通知名单）。"
  },
  "/maintenance/all-tickets-overview": {
    title: "所有工单概览",
    desc: "系统管理员专用：跨 IT / 日常维修工单列表；未完成与已评价结案分列，并支持按故障描述、处理结果与时间范围筛选。"
  }
};

const currentTitle = computed(() => pageMeta[route.path]?.title || "维修");
const currentDesc = computed(() => pageMeta[route.path]?.desc || "");

onMounted(async () => {
  maintenanceStore.beginMaintenanceSession();
  void prefetchMaintenanceChunks();
  try {
    const me = await fetchCurrentUser();
    authStore.patchUser({ roles: me.roles ?? [] });
  } catch {
    /* keep cached */
  }
});

onBeforeUnmount(() => {
  maintenanceStore.persistOnLeave();
});
</script>

<style scoped>
.page {
  min-height: 100vh;
  background:
    radial-gradient(circle at top left, rgba(16, 185, 129, 0.12), transparent 32%),
    linear-gradient(180deg, #f8fffb 0%, #f5f7fb 48%, #eef2f7 100%);
}

.hero {
  position: relative;
  padding: 52px 16px 18px;
  color: #fff;
  background: linear-gradient(180deg, rgba(15, 23, 42, 0.96), rgba(5, 150, 105, 0.92));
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
  background: linear-gradient(135deg, #059669, #0d9488);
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

.nav-btn.active .nav-sub {
  opacity: 0.9;
}

.content {
  padding: 16px 16px 28px;
}
</style>
