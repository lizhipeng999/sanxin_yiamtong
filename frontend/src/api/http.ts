import axios from "axios";
import router from "../router";

const TOKEN_KEY = "token";

const DEFAULT_DIRECT_API = "http://127.0.0.1:8001/api";

function envApiBase(): string | undefined {
  return (import.meta.env.VITE_API_BASE as string | undefined)?.trim() || undefined;
}

/**
 * 解析 API 根路径：
 * - 显式 VITE_API_BASE 优先；
 * - 开发模式默认 /api（走 Vite 代理）；
 * - 生产包在 file:// 打开、或异常 origin 时，相对 /api 无效，回退直连本机后端。
 */
function resolveApiBase(): string {
  const fromEnv = envApiBase();
  if (fromEnv) return fromEnv;
  if (import.meta.env.DEV) return "/api";
  if (typeof window !== "undefined") {
    const { protocol, hostname } = window.location;
    if (protocol === "file:") {
      console.warn(
        "[api] 检测到 file:// 打开页面，相对 /api 不可用，已改用",
        DEFAULT_DIRECT_API,
        "。请改用 npm run dev / npm run preview，或配置 VITE_API_BASE。"
      );
      return DEFAULT_DIRECT_API;
    }
    // 部分环境下的异常 origin
    if (hostname === "" || window.location.origin === "null") {
      return DEFAULT_DIRECT_API;
    }
  }
  return "/api";
}

/** 相对路径时走当前站点 + Vite 代理；绝对 URL 时直连后端（无代理场景） */
const API_BASE = resolveApiBase();

const http = axios.create({
  baseURL: API_BASE
});

if (import.meta.env.DEV) {
  console.info("[api] axios baseURL =", API_BASE, "（应为 /api 表示走 Vite 代理）");
}

/** 浏览器里可点击的完整 API 地址（模板下载等），与 axios baseURL 一致 */
export function apiUrl(path: string): string {
  const p = path.startsWith("/") ? path : `/${path}`;
  const base = API_BASE.endsWith("/") ? API_BASE.slice(0, -1) : API_BASE;
  if (base.startsWith("http")) {
    return `${base}${p}`;
  }
  if (typeof window !== "undefined" && (window.location.protocol === "file:" || window.location.origin === "null")) {
    return `${DEFAULT_DIRECT_API.replace(/\/$/, "")}${p}`;
  }
  return `${window.location.origin}${base}${p}`;
}

export { API_BASE };

http.interceptors.request.use((config) => {
  config.headers = config.headers ?? {};
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  // ngrok 免费隧道：避免部分 XHR 命中浏览器验证页，导致非 JSON / 异常状态
  if (typeof window !== "undefined" && /\.ngrok/i.test(window.location.hostname)) {
    (config.headers as Record<string, string>)["ngrok-skip-browser-warning"] = "true";
  }
  return config;
});

http.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      // 认证失败：清理 token 并回到登录页
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem("user");
      if (router.currentRoute.value.path !== "/") {
        router.replace("/");
      }
    }
    return Promise.reject(error);
  }
);

export default http;

