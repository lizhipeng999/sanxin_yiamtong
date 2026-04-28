import { inject, type InjectionKey } from "vue";

/** 领用/出库/采购等变更后触发与「同步所有消息」相同的后台逻辑 */
export const officeMessageSyncAfterChangeKey: InjectionKey<() => void> = Symbol("officeMessageSyncAfterChange");

export function useOfficeMessageSyncAfterChange() {
  return inject(officeMessageSyncAfterChangeKey, () => {});
}
