<template>
  <div class="page">
    <div class="card">
      <h1>行政一码通</h1>
      <p class="subtitle">正在为您获取钉钉登录信息...</p>
      <p v-if="error" class="error">{{ error }}</p>
    </div>

    <DebugPanel
      v-if="showDebugPanel"
      :is-ding-talk-env="debugInfo.isDingTalkEnv"
      :auth-code="debugInfo.authCode"
      :frontend-origin="debugInfo.frontendOrigin"
      :api-base="debugInfo.backendBaseURL"
      :login-response="debugInfo.loginResponse"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { dingtalkLogin } from "../api/auth";
import { isDingTalkEnv, getAuthCode } from "../utils/dingtalk";
import { fetchCurrentUser } from "../api/user";
import http from "../api/http";
import DebugPanel from "../components/DebugPanel.vue";
import { isSystemAdmin } from "../utils/officeAccess";

const router = useRouter();
const authStore = useAuthStore();
/** 登录页调试区：仅开发构建且（本地缓存的）当前用户为系统管理员时显示 */
const showDebugPanel = computed(() => import.meta.env.DEV && isSystemAdmin(authStore.user?.roles));

const error = ref<string | null>(null);

const debugInfo = ref({
  isDingTalkEnv: false,
  userAgent: window.navigator.userAgent,
  frontendOrigin: window.location.origin,
  backendBaseURL: (http.defaults.baseURL as string) || "/api",
  authCode: "",
  loginResponse: ""
});

async function doLogin(authCode: string) {
  try {
    console.log("[LoginEntry] calling dingtalkLogin, url=/api/v1/auth/dingtalk/login");
    debugInfo.value.authCode = authCode || "";
    const resp = await dingtalkLogin({ authCode });
    debugInfo.value.loginResponse = JSON.stringify(resp);
    const token = resp?.token;
    if (!token) {
      throw new Error("登录响应缺少 token");
    }
    // 首页以本地 users 表为准：登录后立刻拉一次 /users/me 存入本地
    authStore.setAuth(token, { id: 0, name: "加载中" });
    const me = await fetchCurrentUser();
    authStore.setAuth(token, me as any);
    router.replace("/home");
  } catch (e: any) {
    console.error("[LoginEntry] dingtalkLogin error:", e);
    // 优先展示后端返回的 message
    const backendMessage =
      e?.response?.data?.message || e?.message || "钉钉登录失败，请稍后重试";
    error.value = backendMessage;
  }
}

onMounted(async () => {
  const inDing = isDingTalkEnv();
  debugInfo.value.isDingTalkEnv = inDing;
  authStore.clear();

  if (inDing) {
    // 钉钉 WebView 的 localStorage 按站点域名存，不按「当前登录的钉钉账号」隔离。
    // 若先走「有 token 就 /users/me 进首页」，换钉钉账号后仍会沿用上一人的 JWT，看起来像「绑死电脑」。
    // 因此在钉钉内始终以当前会话的 authCode 换票登录，再覆盖本地 token。
    authStore.clear();
    try {
      const code = await getAuthCode("ding1909f3841a22da86ffe93478753d9884");
      console.log("[LoginEntry] authCode obtained:", !!code);
      await doLogin(code);
    } catch (e) {
      console.error(e);
      const msg = e instanceof Error ? e.message : String(e);
      error.value = `获取钉钉授权码失败：${msg}`;
    }
    return;
  }
  error.value = "当前环境不支持登录，请在钉钉内打开系统。";
});
</script>

<style scoped>
.page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 16px;
  padding: 16px;
  background: linear-gradient(135deg, #4c6fff, #5ac8fa);
  box-sizing: border-box;
}

.card {
  background: #fff;
  border-radius: 16px;
  padding: 24px 20px;
  box-shadow: 0 12px 30px rgba(0, 0, 0, 0.12);
  text-align: center;
  width: 100%;
  max-width: 420px;
  box-sizing: border-box;
}

h1 {
  margin: 0 0 12px;
  font-size: 24px;
  color: #1f2933;
}

.subtitle {
  margin: 0 0 24px;
  color: #6b7280;
  font-size: 14px;
}

.error {
  color: #dc2626;
  margin-bottom: 16px;
  font-size: 13px;
}

</style>

