<template>
  <div class="page">
    <section class="hero">
      <button type="button" class="back-home-btn" @click="router.push('/home')" title="返回首页">
        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M19 12H5M12 19l-7-7 7-7"/>
        </svg>
        <span>返回首页</span>
      </button>
      <div class="hero-badge">行政模块 / 工衣管理</div>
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
      <!-- 工衣内 Tab 切换保持各页实例与滚动等状态；离开 /uniform 布局卸载后缓存清空，再进会 beginUniformSession 重拉 -->
      <router-view v-slot="{ Component }">
        <KeepAlive :max="20">
          <component :is="Component" :key="route.fullPath" />
        </KeepAlive>
      </router-view>
    </main>

    <section v-if="showDevTools" class="dev-card">
      <div class="dev-title">开发联调</div>
      <p class="dev-sub">与办公模块相同：仅系统管理员可见；为当前账号临时授予 / 解除 office_admin（便于测库存与入库）。</p>
      <div class="dev-buttons">
        <button type="button" class="grant-btn" :disabled="granting || revoking" @click="grantMyself">
          {{ granting ? "赋权中..." : "给当前账号临时赋权" }}
        </button>
        <button type="button" class="revoke-btn" :disabled="granting || revoking" @click="revokeMyself">
          {{ revoking ? "解除中..." : "解除赋权" }}
        </button>
      </div>
    </section>
  </div>

  <BaseToast :show="toast.show" :title="toast.title" :message="toast.message" :type="toast.type" />
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import BaseToast from "../../components/BaseToast.vue";
import { bootstrapMyRoles, revokeMyRoles } from "../../api/admin";
import { fetchCurrentUser } from "../../api/user";
import { useAuthStore } from "../../stores/auth";
import { useUniformDataStore } from "../../stores/uniformData";
import { isOfficeModuleAdmin, isSystemAdmin } from "../../utils/officeAccess";

const router = useRouter();
const route = useRoute();
const authStore = useAuthStore();
const uniformDataStore = useUniformDataStore();

const granting = ref(false);
const revoking = ref(false);
const showDevTools = computed(() => import.meta.env.DEV && isSystemAdmin(authStore.user?.roles));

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

async function grantMyself() {
  granting.value = true;
  try {
    const data = await bootstrapMyRoles();
    showToast("赋权成功", `已授予：${data.granted_roles.join("、")}`);
    const me = await fetchCurrentUser();
    authStore.patchUser({ roles: me.roles ?? [] });
  } catch (error: unknown) {
    const e = error as { response?: { data?: { message?: string } }; message?: string };
    showToast("赋权失败", e?.response?.data?.message || e?.message || "请稍后重试", "error");
  } finally {
    granting.value = false;
  }
}

async function revokeMyself() {
  revoking.value = true;
  try {
    const data = await revokeMyRoles();
    showToast("解除成功", data.revoked_roles.length ? `已解除：${data.revoked_roles.join("、")}` : "当前无临时角色可解除");
    const me = await fetchCurrentUser();
    authStore.patchUser({ roles: me.roles ?? [] });
  } catch (error: unknown) {
    const e = error as { response?: { data?: { message?: string } }; message?: string };
    showToast("解除失败", e?.response?.data?.message || e?.message || "请稍后重试", "error");
  } finally {
    revoking.value = false;
  }
}

const allNavItems = [
  { label: "首页概览", short: "总览", path: "/uniform/home" },
  { label: "工衣库存", short: "看板", path: "/uniform/stock" },
  { label: "工衣领用", short: "登记", path: "/uniform/issues" },
  { label: "批量出库", short: "活动", path: "/uniform/batch-outbound" },
  { label: "工衣录入", short: "入库", path: "/uniform/inbound" }
];

/** 普通员工仅首页概览 + 工衣领用（前端 Tab 限制） */
const staffPaths = new Set(["/uniform/home", "/uniform/issues"]);

const navItems = computed(() => {
  const roles = authStore.user?.roles;
  if (isOfficeModuleAdmin(roles)) return allNavItems;
  return allNavItems.filter((i) => staffPaths.has(i.path));
});

/** 预拉取各 Tab chunk，减少第一次点击 Tab 时的等待（不挂载页面，只下载代码） */
function prefetchUniformTabChunks() {
  return Promise.all([
    import("./UniformHomeView.vue"),
    import("./UniformStockView.vue"),
    import("./UniformIssueView.vue"),
    import("./UniformBatchOutboundView.vue"),
    import("./UniformInboundView.vue")
  ]);
}

onMounted(async () => {
  uniformDataStore.beginUniformSession();
  void prefetchUniformTabChunks();
  try {
    const me = await fetchCurrentUser();
    authStore.patchUser({ roles: me.roles ?? [] });
  } catch {
    /* 保留本地 roles */
  }
});

onBeforeUnmount(() => {
  uniformDataStore.persistOnLeave();
});

const pageMeta: Record<string, { title: string; desc: string }> = {
  "/uniform": { title: "工衣管理", desc: "工衣入库、领用、库存与批量出库。" },
  "/uniform/home": { title: "首页概览", desc: "个人信息、在库概况与常用入口（全员可见）。" },
  "/uniform/stock": { title: "工衣库存", desc: "按性别、码数、规格查看当前库存（入库减出库）。" },
  "/uniform/issues": { title: "工衣领用", desc: "登记领用并通知行政；支持按人、部门、时间查询。" },
  "/uniform/batch-outbound": { title: "批量出库", desc: "下拉选择性别、码数、规格与数量；支持 Excel 批量。" },
  "/uniform/inbound": { title: "工衣录入", desc: "单行或 Excel 批量入库。" }
};

const currentTitle = computed(() => pageMeta[route.path]?.title || "工衣管理");
const currentDesc = computed(() => pageMeta[route.path]?.desc || "工衣管理");
</script>

<style scoped>
.page {
  min-height: 100vh;
  padding-bottom: 24px;
  background:
    radial-gradient(circle at top left, rgba(14, 165, 233, 0.12), transparent 32%),
    linear-gradient(180deg, #f0fdfc 0%, #f5f7fb 48%, #eef2f7 100%);
}

.hero {
  position: relative;
  padding: 52px 16px 18px;
  color: #fff;
  background: linear-gradient(180deg, rgba(15, 23, 42, 0.96), rgba(8, 145, 178, 0.92));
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

.hero-badge {
  position: absolute;
  top: 14px;
  right: 14px;
  padding: 8px 12px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.2);
  font-size: 13px;
  font-weight: 600;
}

.hero h1 {
  margin: 12px 0 6px;
  font-size: 26px;
}

.hero p {
  margin: 0;
  max-width: 92%;
  font-size: 13px;
  line-height: 1.6;
  color: rgba(255, 255, 255, 0.88);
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
  background: rgba(255, 255, 255, 0.88);
  color: #334155;
  box-shadow: 0 10px 30px rgba(15, 23, 42, 0.08);
}

.nav-btn.active {
  background: linear-gradient(135deg, #0891b2, #2563eb);
  color: #fff;
}

.nav-label {
  display: block;
  font-size: 14px;
  font-weight: 700;
}

.nav-sub {
  display: block;
  margin-top: 3px;
  font-size: 11px;
  opacity: 0.78;
}

.content {
  padding: 16px 16px 8px;
}

.dev-card {
  margin: 16px 16px 0;
  padding: 16px;
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 12px 28px rgba(15, 23, 42, 0.08);
}

.dev-title {
  font-size: 15px;
  font-weight: 700;
  color: #0f172a;
}

.dev-sub {
  margin: 6px 0 12px;
  font-size: 12px;
  color: #64748b;
  line-height: 1.5;
}

.dev-buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.grant-btn,
.revoke-btn {
  border: none;
  border-radius: 14px;
  padding: 10px 14px;
  font-size: 13px;
  font-weight: 600;
}

.grant-btn {
  background: #e0f2fe;
  color: #0369a1;
}

.revoke-btn {
  background: #fee2e2;
  color: #b91c1c;
}

.grant-btn:disabled,
.revoke-btn:disabled {
  opacity: 0.55;
}
</style>
