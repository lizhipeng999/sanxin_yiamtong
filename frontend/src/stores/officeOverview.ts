import { defineStore } from "pinia";
import { fetchMyMessages, type SystemMessage } from "../api/message";
import {
  fetchDepartmentMonthlyStats,
  fetchMyDepartmentUserCount,
  fetchMyMonthlyAmount,
  type DepartmentMonthlyStat
} from "../api/office";
import { nowLocalInputValue } from "../utils/format";

/** 办公首页「部门领用金额 / 人均 / 本人领用」等月度指标，供多页在写操作或消息同步后统一刷新 */
export const useOfficeOverviewStore = defineStore("officeOverview", {
  state: () => ({
    stats: [] as DepartmentMonthlyStat[],
    myMonthlyAmount: 0,
    departmentUserCount: null as number | null,
    /** 管理员首页「最近消息」三条，与消息页列表同源 */
    recentMessages: [] as SystemMessage[]
  }),
  actions: {
    async refreshRecentMessages(isAdmin: boolean) {
      if (!isAdmin) {
        this.recentMessages = [];
        return;
      }
      try {
        const list = await fetchMyMessages();
        this.recentMessages = list.slice(0, 3);
      } catch {
        this.recentMessages = [];
      }
    },
    async refreshMonthlyMetrics(statMonth?: string) {
      const month = statMonth ?? nowLocalInputValue().slice(0, 7);
      try {
        const [deptStats, myAmount] = await Promise.all([
          fetchDepartmentMonthlyStats(month),
          fetchMyMonthlyAmount(month)
        ]);
        this.stats = deptStats;
        this.myMonthlyAmount = myAmount;
      } catch {
        this.stats = [];
      }
      try {
        this.departmentUserCount = await fetchMyDepartmentUserCount();
      } catch {
        this.departmentUserCount = null;
      }
    }
  }
});
