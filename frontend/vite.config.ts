import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    strictPort: true,
    // 本机 IP / 局域网访问时也能走同一套 /api 代理（否则只绑 127.0.0.1 易误以为「开了 dev 仍 404」）
    host: true,
    // ngrok 每次隧道子域名不同，写死列表会导致请求被 Vite 拒掉或静态回退成 404。
    // 仅开发环境；生产请用正式域名 + 反向代理。
    allowedHosts: true,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8001",
        changeOrigin: true
      }
    }
  },
  // npm run preview 默认不带 dev 的 proxy，会导致 /api 走静态服务 → 404 Not Found
  preview: {
    port: 4173,
    strictPort: true,
    host: true,
    allowedHosts: true,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8001",
        changeOrigin: true
      }
    }
  }
});
