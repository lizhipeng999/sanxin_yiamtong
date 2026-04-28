import { defineStore } from "pinia";
import { fetchUniformStock, type UniformStockRow } from "../api/uniform";

const STORAGE_KEY = "yimatong_uniform_module_cache_v1";

export const useUniformDataStore = defineStore("uniformData", {
  state: () => ({
    /** 每次进入工衣布局（从站外进入）自增，便于调试或后续扩展 */
    sessionGeneration: 0,
    uniformStock: null as UniformStockRow[] | null,
    stockLoading: false,
    _stockPromise: null as Promise<UniformStockRow[]> | null
  }),
  actions: {
    /** 进入工衣模块：清空共享缓存，各 Tab 按需拉接口（与办公模块 beginOfficeSession 一致） */
    beginUniformSession() {
      this.sessionGeneration += 1;
      this.uniformStock = null;
      this._stockPromise = null;
    },
    /** 离开工衣模块：备份当前库存缓存；再次进入仍会先 beginUniformSession 再拉最新 */
    persistOnLeave() {
      try {
        sessionStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({
            v: 1,
            savedAt: Date.now(),
            sessionGeneration: this.sessionGeneration,
            uniformStock: this.uniformStock
          })
        );
      } catch {
        /* quota / private mode */
      }
    },
    async ensureUniformStock(): Promise<UniformStockRow[]> {
      if (this.uniformStock) return this.uniformStock;
      if (this._stockPromise) return this._stockPromise;
      this._stockPromise = fetchUniformStock()
        .then((data) => {
          this.uniformStock = data;
          this._stockPromise = null;
          return data;
        })
        .catch((e) => {
          this._stockPromise = null;
          throw e;
        });
      return this._stockPromise;
    },
    async refreshUniformStock() {
      this._stockPromise = null;
      this.stockLoading = true;
      try {
        const rows = await fetchUniformStock();
        this.uniformStock = rows;
        return rows;
      } finally {
        this.stockLoading = false;
      }
    },
    clearUniformStock() {
      this.uniformStock = null;
      this._stockPromise = null;
    }
  }
});
