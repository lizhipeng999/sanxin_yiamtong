import { defineStore } from "pinia";

const STORAGE_KEY = "yimatong_space_module_cache_v1";

/**
 * 电子卡位图子模块：进入布局时清空会话、离开时写入 sessionStorage（与办公模块 officeData 一致）。
 * 后续会议室 / 灭火用具等共享列表可挂在此 store。
 */
export const useSpaceDataStore = defineStore("spaceData", {
  state: () => ({
    sessionGeneration: 0
  }),
  actions: {
    beginSpaceSession() {
      this.sessionGeneration += 1;
    },
    persistOnLeave() {
      try {
        sessionStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({
            v: 1,
            savedAt: Date.now(),
            sessionGeneration: this.sessionGeneration
          })
        );
      } catch {
        /* quota / private mode */
      }
    }
  }
});
