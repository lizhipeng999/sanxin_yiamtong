import { defineStore } from "pinia";
import {
  fetchCurrentStock,
  fetchOfficeItems,
  type OfficeCurrentStock,
  type OfficeItem
} from "../api/office";

const STORAGE_KEY = "yimatong_office_module_cache_v1";

export const useOfficeDataStore = defineStore("officeData", {
  state: () => ({
    /** 每次进入办公布局（从站外进入）自增，便于调试或后续扩展 */
    sessionGeneration: 0,
    officeItems: null as OfficeItem[] | null,
    officeStock: null as OfficeCurrentStock[] | null,
    _itemsPromise: null as Promise<OfficeItem[]> | null,
    _stockPromise: null as Promise<OfficeCurrentStock[]> | null
  }),
  actions: {
    /** 进入办公模块：清空共享缓存，强制各 Tab 重新拉接口 */
    beginOfficeSession() {
      this.sessionGeneration += 1;
      this.officeItems = null;
      this.officeStock = null;
      this._itemsPromise = null;
      this._stockPromise = null;
    },
    /** 离开办公模块：把当前共享列表写入 sessionStorage（备份）；再次进入仍会先走 beginOfficeSession 再拉最新 */
    persistOnLeave() {
      try {
        sessionStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({
            v: 1,
            savedAt: Date.now(),
            sessionGeneration: this.sessionGeneration,
            officeItems: this.officeItems,
            officeStock: this.officeStock
          })
        );
      } catch {
        /* quota / private mode */
      }
    },
    invalidateSharedLists() {
      this.officeItems = null;
      this.officeStock = null;
      this._itemsPromise = null;
      this._stockPromise = null;
    },
    async ensureOfficeItems(): Promise<OfficeItem[]> {
      if (this.officeItems) return this.officeItems;
      if (this._itemsPromise) return this._itemsPromise;
      this._itemsPromise = fetchOfficeItems()
        .then((data) => {
          this.officeItems = data;
          this._itemsPromise = null;
          return data;
        })
        .catch((e) => {
          this._itemsPromise = null;
          throw e;
        });
      return this._itemsPromise;
    },
    async ensureOfficeStock(): Promise<OfficeCurrentStock[]> {
      if (this.officeStock) return this.officeStock;
      if (this._stockPromise) return this._stockPromise;
      this._stockPromise = fetchCurrentStock()
        .then((data) => {
          this.officeStock = data;
          this._stockPromise = null;
          return data;
        })
        .catch((e) => {
          this._stockPromise = null;
          throw e;
        });
      return this._stockPromise;
    },
    /** 写操作后同步更新共享缓存，其它 Tab 无需再点刷新 */
    async refreshSharedLists() {
      this._itemsPromise = null;
      this._stockPromise = null;
      const [items, stock] = await Promise.all([fetchOfficeItems(), fetchCurrentStock()]);
      this.officeItems = items;
      this.officeStock = stock;
      return { items, stock };
    }
  }
});
