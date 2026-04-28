import { defineStore } from "pinia";
import {
  fetchAllMaintenanceTickets,
  fetchMyMaintenanceTickets,
  type MaintenanceChannel,
  type MaintenanceTicket
} from "../api/maintenance";

const STORAGE_KEY = "yimatong_maintenance_module_cache_v2";

function emptyChannelMap(): Record<MaintenanceChannel, MaintenanceTicket[] | null> {
  return { it: null, daily: null };
}

function emptyPromiseMap(): Record<MaintenanceChannel, Promise<MaintenanceTicket[]> | null> {
  return { it: null, daily: null };
}

export const useMaintenanceDataStore = defineStore("maintenanceData", {
  state: () => ({
    sessionGeneration: 0,
    myByChannel: emptyChannelMap(),
    allByChannel: emptyChannelMap(),
    _myPromises: emptyPromiseMap(),
    _allPromises: emptyPromiseMap()
  }),
  actions: {
    beginMaintenanceSession() {
      this.sessionGeneration += 1;
      this.myByChannel = emptyChannelMap();
      this.allByChannel = emptyChannelMap();
      this._myPromises = emptyPromiseMap();
      this._allPromises = emptyPromiseMap();
    },
    persistOnLeave() {
      try {
        sessionStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({
            v: 2,
            savedAt: Date.now(),
            sessionGeneration: this.sessionGeneration,
            myByChannel: this.myByChannel,
            allByChannel: this.allByChannel
          })
        );
      } catch {
        /* ignore */
      }
    },
    invalidateLists() {
      this.myByChannel = emptyChannelMap();
      this.allByChannel = emptyChannelMap();
      this._myPromises = emptyPromiseMap();
      this._allPromises = emptyPromiseMap();
    },
    invalidateMyTickets(channel?: MaintenanceChannel) {
      if (channel) {
        this.myByChannel[channel] = null;
        this._myPromises[channel] = null;
        return;
      }
      this.myByChannel = emptyChannelMap();
      this._myPromises = emptyPromiseMap();
    },
    invalidateAllTickets(channel?: MaintenanceChannel) {
      if (channel) {
        this.allByChannel[channel] = null;
        this._allPromises[channel] = null;
        return;
      }
      this.allByChannel = emptyChannelMap();
      this._allPromises = emptyPromiseMap();
    },
    async ensureMyTickets(channel: MaintenanceChannel = "it"): Promise<MaintenanceTicket[]> {
      const cached = this.myByChannel[channel];
      if (cached) return cached;
      const pending = this._myPromises[channel];
      if (pending) return pending;
      const p = fetchMyMaintenanceTickets(channel)
        .then((rows) => {
          this.myByChannel[channel] = rows;
          this._myPromises[channel] = null;
          return rows;
        })
        .catch((e) => {
          this._myPromises[channel] = null;
          throw e;
        });
      this._myPromises[channel] = p;
      return p;
    },
    async ensureAllTickets(channel: MaintenanceChannel = "it"): Promise<MaintenanceTicket[]> {
      const cached = this.allByChannel[channel];
      if (cached) return cached;
      const pending = this._allPromises[channel];
      if (pending) return pending;
      const p = fetchAllMaintenanceTickets(channel)
        .then((rows) => {
          this.allByChannel[channel] = rows;
          this._allPromises[channel] = null;
          return rows;
        })
        .catch((e) => {
          this._allPromises[channel] = null;
          throw e;
        });
      this._allPromises[channel] = p;
      return p;
    }
  }
});
