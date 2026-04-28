<template>
  <div class="stack">
    <div class="seg">
      <button type="button" class="seg-btn" :class="{ on: tab === 'pending' }" @click="tab = 'pending'">
        待处理
      </button>
      <button type="button" class="seg-btn" :class="{ on: tab === 'done' }" @click="tab = 'done'">
        已处理
      </button>
    </div>

    <section class="card">
      <div v-if="loading" class="muted">加载中…</div>
      <template v-else-if="!tabBaseList.length">
        <div class="muted">{{ tab === "pending" ? "暂无待处理工单" : "暂无已处理记录" }}</div>
      </template>
      <template v-else>
        <MaintenanceTicketSearchPanel
          v-if="tab === 'done'"
          v-model:fault="doneFilterFault"
          v-model:result="doneFilterResult"
          v-model:time-field="doneFilterTimeField"
          v-model:time-start="doneFilterTimeStart"
          v-model:time-end="doneFilterTimeEnd"
          :total-count="tabBaseList.length"
          :shown-count="displayedTickets.length"
          @search="runDoneTicketSearch"
          @reset="resetDoneTicketFilters"
        />
        <div v-if="tab === 'done' && !displayedTickets.length" class="muted filter-empty">
          没有符合当前检索条件的工单，可修改条件后点击「搜索」，或点击「清空条件」显示全部已处理记录。
        </div>
        <div
          v-else-if="displayedTickets.length"
          class="ticket-list"
          :class="{ 'ticket-list-scroll': displayedTickets.length > 5 }"
        >
          <div v-for="t in displayedTickets" :key="t.id" class="ticket">
            <div class="ticket-top">
              <span class="mono">#{{ t.id }}</span>
              <span class="pill" :class="statusClass(t)">{{ statusLabel(t) }}</span>
            </div>
            <div class="who">{{ t.applicant_name }} · {{ t.applicant_department || "—" }}</div>
            <div class="meta">
              {{ t.floor }} / {{ t.seat_number }} · 期望（北京）{{ formatDateTimeAsiaShanghai(t.expected_repair_at) }}
            </div>
            <div class="meta mini-line">提交 {{ formatDateTimeAsiaShanghai(t.created_at) }}</div>
            <div v-if="t.handled_at" class="meta mini-line">处理 {{ formatDateTimeAsiaShanghai(t.handled_at) }}</div>
            <div v-if="t.rated_at" class="meta mini-line">评价 {{ formatDateTimeAsiaShanghai(t.rated_at) }}</div>
            <div class="fault">{{ t.fault_description }}</div>
            <div v-if="t.handler_result" class="result"><strong>处理结果：</strong>{{ t.handler_result }}</div>
            <div v-if="t.rating != null" class="stars-line">用户评分：{{ t.rating }} 星</div>
            <div v-if="t.rating_comment" class="rating-comment-line">
              <strong>评价备注：</strong>{{ t.rating_comment }}
            </div>
            <div v-if="tab === 'pending' && t.status === 'open'" class="row-actions">
              <button type="button" class="primary-sm" @click="openComplete(t)">提交处理结果</button>
            </div>
          </div>
        </div>
      </template>
    </section>

    <section class="card notify-card">
      <div class="card-title">{{ ui.notifyCardTitle }}</div>
      <div class="card-sub">
        {{ ui.notifyCardSub }}
      </div>

      <div class="notify-block-title">当前通知对象</div>
      <div v-if="notifyLoading" class="empty-state">加载中…</div>
      <div v-else-if="notifyRecipientsError" class="empty-state notify-load-error">
        <p><strong>无法加载当前通知人</strong></p>
        <p class="notify-error-detail">{{ notifyRecipientsError }}</p>
        <button type="button" class="secondary-btn notify-retry-btn" @click="loadNotify">重试</button>
      </div>
      <div v-else-if="!notifyRecipients.length" class="empty-state">
        暂无通知对象。请在服务器 .env 配置
        {{ channel === "daily" ? "DINGTALK_REPAIR_NOTIFY_USERID_DAILY" : "DINGTALK_REPAIR_NOTIFY_USERID_IT" }}
        （逗号分隔 ding_userid），或使用下方功能追加已在系统中同步的员工。
      </div>
      <div v-else class="notify-recipients-scroll">
        <div v-for="r in notifyRecipients" :key="r.ding_userid" class="notify-recipient-row">
          <div class="notify-recipient-main">
            <span class="notify-source-pill">{{ notifySourceLabel(r.source) }}</span>
            <div class="notify-ding mono">{{ r.ding_userid }}</div>
            <div class="notify-meta-line">
              {{ r.name || "—" }} · {{ r.department_name || "—" }} · {{ r.position || "—" }}
            </div>
          </div>
          <div class="notify-recipient-actions">
            <button
              v-if="r.source === 'database'"
              type="button"
              class="ghost-btn notify-remove-btn"
              :disabled="notifyDeleting === r.ding_userid"
              @click="confirmRemoveNotifyRecipient(r)"
            >
              {{ notifyDeleting === r.ding_userid ? "删除中…" : "删除" }}
            </button>
            <span v-else class="notify-env-hint">环境配置</span>
          </div>
        </div>
      </div>

      <div class="notify-block-title notify-block-title-spaced">追加通知人</div>
      <div class="notify-add-row">
        <input
          v-model.trim="notifyDingInput"
          type="text"
          class="notify-ding-input"
          placeholder="输入 ding_userid 检索"
          autocomplete="off"
        />
        <button
          type="button"
          class="notify-action-btn notify-action-btn-outline"
          :disabled="notifyLookupLoading"
          @click="runNotifyLookup"
        >
          {{ notifyLookupLoading ? "检索中…" : "检索" }}
        </button>
        <button
          type="button"
          class="notify-action-btn notify-action-btn-primary"
          :disabled="notifyLookupLoading || !notifyDingInput.trim()"
          @click="runNotifyLookupThenPrompt"
        >
          加入待选
        </button>
      </div>

      <div v-if="notifyPendingCart.length" class="notify-pending-section">
        <div class="cart-title">待选通知人（{{ notifyPendingCart.length }}）</div>
        <div class="notify-pending-list">
          <div v-for="(p, idx) in notifyPendingCart" :key="p.ding_userid" class="notify-pending-row">
            <div class="notify-pending-main">
              <div class="mono notify-pending-ding">{{ p.ding_userid }}</div>
              <div class="notify-pending-meta">{{ p.name || "—" }} · {{ p.department_name || "—" }} · {{ p.position || "—" }}</div>
            </div>
            <button type="button" class="notify-pending-remove" @click="removeNotifyPending(idx)">移除</button>
          </div>
        </div>
        <button type="button" class="primary-btn notify-submit-btn" :disabled="notifySubmitting" @click="submitNotifyPending">
          {{ notifySubmitting ? "提交中…" : "提交至通知名单" }}
        </button>
      </div>
    </section>

    <div v-if="completeModal.show" class="modal-mask" @click.self="completeModal.show = false">
      <div class="modal">
        <div class="modal-title">工单 #{{ completeModal.ticket?.id }}</div>
        <p class="modal-sub">提交后将通知提报人进行评价，工单进入「待评价」。</p>
        <textarea v-model.trim="completeModal.text" class="textarea" rows="4" placeholder="处理结果说明" />
        <div class="modal-actions">
          <button type="button" class="ghost-btn" @click="completeModal.show = false">取消</button>
          <button type="button" class="primary-btn" :disabled="completeBusy || !completeModal.text" @click="submitComplete">
            {{ completeBusy ? "提交中…" : "确认提交" }}
          </button>
        </div>
      </div>
    </div>
  </div>

  <teleport to="body">
    <div v-if="notifyPickModal.show" class="modal-overlay" @click.self="notifyPickModal.show = false">
      <div class="modal-content notify-pick-modal">
        <div class="modal-title">加入待选通知人</div>
        <div class="modal-body" v-if="notifyPickModal.detail">
          <p class="notify-pick-lead">
            是否将以下人员加入待选？提交至通知名单后，维修工单相关钉钉工作通知将一并发送给该人员。
          </p>
          <ul class="notify-pick-facts">
            <li><span>姓名</span>{{ notifyPickModal.detail.name || "—" }}</li>
            <li><span>部门</span>{{ notifyPickModal.detail.department_name || "—" }}</li>
            <li><span>岗位</span>{{ notifyPickModal.detail.position || "—" }}</li>
            <li><span>ding_userid</span><span class="mono">{{ notifyPickModal.detail.ding_userid }}</span></li>
          </ul>
        </div>
        <div class="modal-actions">
          <button type="button" class="ghost-btn" @click="notifyPickModal.show = false">取消</button>
          <button type="button" class="primary-btn notify-pick-confirm-btn" @click="confirmNotifyAddToPending">加入待选</button>
        </div>
      </div>
    </div>
  </teleport>
</template>

<script setup lang="ts">
import { computed, inject, onActivated, reactive, ref } from "vue";
import { useRoute } from "vue-router";
import MaintenanceTicketSearchPanel from "../../components/maintenance/MaintenanceTicketSearchPanel.vue";
import { useMaintenanceDataStore } from "../../stores/maintenanceData";
import {
  addMaintenanceNotifyRecipients,
  completeMaintenanceTicket,
  deleteMaintenanceNotifyRecipient,
  fetchMaintenanceNotifyRecipients,
  lookupMaintenanceNotifyRecipient,
  type MaintenanceNotifyLookup,
  type MaintenanceChannel,
  type MaintenanceNotifyRecipient,
  type MaintenanceTicket
} from "../../api/maintenance";
import { formatDateTimeAsiaShanghai, formatHttpError } from "../../utils/format";
import { filterMaintenanceTicketsBySearch } from "../../utils/maintenanceTicketSearch";

const maintenanceStore = useMaintenanceDataStore();
const route = useRoute();

const channel = computed<MaintenanceChannel>(() =>
  route.meta.maintenanceChannel === "daily" ? "daily" : "it"
);

const ui = computed(() => {
  if (channel.value === "daily") {
    return {
      notifyCardTitle: "维修钉钉通知人",
      notifyCardSub:
        "与 DINGTALK_REPAIR_NOTIFY_USERID_DAILY（.env）合并；「环境配置」须改服务器配置后重启。「管理员追加」可删除。"
    };
  }
  return {
    notifyCardTitle: "维修钉钉通知人",
    notifyCardSub:
      "与 DINGTALK_REPAIR_NOTIFY_USERID_IT（.env）合并；「环境配置」须改服务器配置后重启。「管理员追加」可删除。"
  };
});

const showToast =
  inject<(title: string, message?: string, type?: "success" | "warning" | "error") => void>("maintenanceShowToast") ??
  (() => {});

const tab = ref<"pending" | "done">("pending");
const loading = ref(false);
const all = ref<MaintenanceTicket[]>([]);

/** 已处理 Tab：查询表单与已应用条件（与「我的工单」一致，点「搜索」生效） */
const doneFilterFault = ref("");
const doneFilterResult = ref("");
const doneFilterTimeField = ref<"created" | "expected" | "handled">("created");
const doneFilterTimeStart = ref("");
const doneFilterTimeEnd = ref("");
const doneAppliedFault = ref("");
const doneAppliedResult = ref("");
const doneAppliedTimeField = ref<"created" | "expected" | "handled">("created");
const doneAppliedTimeStart = ref("");
const doneAppliedTimeEnd = ref("");

const completeModal = ref({
  show: false,
  ticket: null as MaintenanceTicket | null,
  text: ""
});
const completeBusy = ref(false);

const notifyRecipients = ref<MaintenanceNotifyRecipient[]>([]);
const notifyLoading = ref(false);
const notifyRecipientsError = ref("");
const notifyDingInput = ref("");
const notifyLookupLoading = ref(false);
const notifySubmitting = ref(false);
const notifyDeleting = ref<string | null>(null);
const notifyPendingCart = ref<MaintenanceNotifyLookup[]>([]);
const notifyPickModal = reactive<{ show: boolean; detail: MaintenanceNotifyLookup | null }>({
  show: false,
  detail: null
});

function notifySourceLabel(source: string): string {
  if (source === "env") return "环境配置";
  if (source === "database") return "管理员追加";
  return source;
}

const tabBaseList = computed(() => {
  if (tab.value === "pending") return all.value.filter((t) => t.status === "open");
  return all.value.filter((t) => t.status === "awaiting_rating" || t.status === "closed");
});

const displayedTickets = computed(() => {
  if (tab.value === "pending") {
    return tabBaseList.value;
  }
  return filterMaintenanceTicketsBySearch(tabBaseList.value, {
    fault: doneAppliedFault.value,
    result: doneAppliedResult.value,
    timeField: doneAppliedTimeField.value,
    timeStart: doneAppliedTimeStart.value,
    timeEnd: doneAppliedTimeEnd.value
  });
});

function runDoneTicketSearch() {
  doneAppliedFault.value = doneFilterFault.value.trim();
  doneAppliedResult.value = doneFilterResult.value.trim();
  doneAppliedTimeField.value = doneFilterTimeField.value;
  doneAppliedTimeStart.value = doneFilterTimeStart.value.trim();
  doneAppliedTimeEnd.value = doneFilterTimeEnd.value.trim();
}

function resetDoneTicketFilters() {
  doneFilterFault.value = "";
  doneFilterResult.value = "";
  doneFilterTimeField.value = "created";
  doneFilterTimeStart.value = "";
  doneFilterTimeEnd.value = "";
  doneAppliedFault.value = "";
  doneAppliedResult.value = "";
  doneAppliedTimeField.value = "created";
  doneAppliedTimeStart.value = "";
  doneAppliedTimeEnd.value = "";
}

function statusLabel(t: MaintenanceTicket) {
  if (t.status === "open") return "待处理";
  if (t.status === "awaiting_rating") return "待用户评分";
  if (t.status === "closed") return "已完结";
  return t.status;
}

function statusClass(t: MaintenanceTicket) {
  if (t.status === "open") return "p-open";
  if (t.status === "awaiting_rating") return "p-wait";
  if (t.status === "closed") return "p-done";
  return "";
}

async function loadTickets() {
  loading.value = true;
  try {
    all.value = await maintenanceStore.ensureAllTickets(channel.value);
  } catch (e: unknown) {
    showToast("加载失败", formatHttpError(e), "error");
  } finally {
    loading.value = false;
  }
}

async function loadNotify() {
  notifyRecipientsError.value = "";
  notifyLoading.value = true;
  try {
    notifyRecipients.value = await fetchMaintenanceNotifyRecipients(channel.value);
  } catch (e: unknown) {
    notifyRecipients.value = [];
    notifyRecipientsError.value = formatHttpError(e);
  } finally {
    notifyLoading.value = false;
  }
}

onActivated(() => {
  void loadTickets();
  void loadNotify();
});

function openComplete(t: MaintenanceTicket) {
  completeModal.value = { show: true, ticket: t, text: "" };
}

async function submitComplete() {
  const t = completeModal.value.ticket;
  if (!t || !completeModal.value.text) return;
  completeBusy.value = true;
  try {
    await completeMaintenanceTicket(t.id, completeModal.value.text);
    showToast("已提交", "等待提报人评价后完结");
    completeModal.value.show = false;
    maintenanceStore.invalidateLists();
    await loadTickets();
  } catch (e: unknown) {
    showToast("提交失败", formatHttpError(e), "error");
  } finally {
    completeBusy.value = false;
  }
}

async function runNotifyLookup() {
  const q = notifyDingInput.value.trim();
  if (!q) {
    showToast("请输入 ding_userid", "", "warning");
    return;
  }
  notifyLookupLoading.value = true;
  try {
    const d = await lookupMaintenanceNotifyRecipient(q);
    showToast("已找到", `${d.name || d.ding_userid}`, "success");
  } catch (e: unknown) {
    showToast("未找到", formatHttpError(e), "error");
  } finally {
    notifyLookupLoading.value = false;
  }
}

async function runNotifyLookupThenPrompt() {
  const q = notifyDingInput.value.trim();
  if (!q) {
    showToast("请输入 ding_userid", "", "warning");
    return;
  }
  notifyLookupLoading.value = true;
  try {
    const d = await lookupMaintenanceNotifyRecipient(q);
    notifyPickModal.detail = d;
    notifyPickModal.show = true;
  } catch (e: unknown) {
    showToast("未找到", formatHttpError(e), "error");
  } finally {
    notifyLookupLoading.value = false;
  }
}

function confirmNotifyAddToPending() {
  const d = notifyPickModal.detail;
  notifyPickModal.show = false;
  if (!d) return;
  if (notifyPendingCart.value.some((x) => x.ding_userid === d.ding_userid)) {
    showToast("已在待选", "该人员已在待选列表中", "warning");
    return;
  }
  if (notifyRecipients.value.some((x) => x.ding_userid === d.ding_userid)) {
    showToast("无需添加", "该 ding_userid 已在当前通知名单中", "warning");
    return;
  }
  notifyPendingCart.value = [...notifyPendingCart.value, { ...d }];
  showToast("已加入待选", "可继续检索添加，最后点击「提交至通知名单」", "success");
}

function removeNotifyPending(idx: number) {
  notifyPendingCart.value.splice(idx, 1);
}

async function submitNotifyPending() {
  if (!notifyPendingCart.value.length) return;
  notifySubmitting.value = true;
  try {
    await addMaintenanceNotifyRecipients(notifyPendingCart.value.map((p) => p.ding_userid));
    showToast("已更新通知名单", "新增人员将参与后续维修工单钉钉通知", "success");
    notifyPendingCart.value = [];
    await loadNotify();
  } catch (e: unknown) {
    showToast("提交未生效", formatHttpError(e), "error");
  } finally {
    notifySubmitting.value = false;
  }
}

async function confirmRemoveNotifyRecipient(r: MaintenanceNotifyRecipient) {
  if (r.source !== "database") return;
  const label = r.name?.trim() || r.ding_userid;
  if (
    !window.confirm(
      `确定从通知名单中删除「${label}」？删除后对方不再收到维修工单钉钉通知（若仍在环境变量名单中仍会收到，需改 .env）。`
    )
  ) {
    return;
  }
  notifyDeleting.value = r.ding_userid;
  try {
    await deleteMaintenanceNotifyRecipient(r.ding_userid);
    showToast("已删除", "已从追加通知名单中移除", "success");
    notifyPendingCart.value = notifyPendingCart.value.filter((p) => p.ding_userid !== r.ding_userid);
    await loadNotify();
  } catch (e: unknown) {
    showToast("删除失败", formatHttpError(e), "error");
  } finally {
    notifyDeleting.value = null;
  }
}
</script>

<style scoped>
.stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.seg {
  display: flex;
  gap: 8px;
  background: #fff;
  padding: 6px;
  border-radius: 16px;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
}

.seg-btn {
  flex: 1;
  border: none;
  border-radius: 12px;
  padding: 10px;
  font-size: 14px;
  font-weight: 600;
  color: #64748b;
  background: transparent;
}

.seg-btn.on {
  background: linear-gradient(135deg, #059669, #0d9488);
  color: #fff;
}

.card {
  background: #fff;
  border-radius: 18px;
  padding: 16px;
  box-shadow: 0 12px 32px rgba(15, 23, 42, 0.06);
}

.card-title {
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.card-sub {
  margin: 6px 0 12px;
  font-size: 12px;
  color: #64748b;
  line-height: 1.5;
}

.muted {
  color: #94a3b8;
  font-size: 14px;
}

.filter-empty {
  padding: 12px 0 4px;
}

.ticket-list-scroll {
  max-height: min(75vh, 46rem);
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior: contain;
  padding-right: 6px;
  margin-right: -2px;
  scrollbar-gutter: stable;
}

.ticket {
  padding: 14px 0;
  border-top: 1px solid #f1f5f9;
}

.ticket:first-child {
  border-top: none;
  padding-top: 4px;
}

.ticket-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.mono {
  font-family: ui-monospace, monospace;
  font-size: 13px;
  font-weight: 600;
  color: #0f172a;
}

.mini {
  font-size: 12px;
}

.pill {
  font-size: 12px;
  font-weight: 600;
  padding: 4px 10px;
  border-radius: 999px;
}

.p-open {
  background: #fef3c7;
  color: #92400e;
}

.p-wait {
  background: #dbeafe;
  color: #1e40af;
}

.p-done {
  background: #d1fae5;
  color: #065f46;
}

.who {
  margin-top: 6px;
  font-size: 13px;
  font-weight: 600;
  color: #334155;
}

.meta {
  margin-top: 4px;
  font-size: 12px;
  color: #64748b;
}

.meta.mini-line {
  margin-top: 2px;
  font-size: 11px;
  opacity: 0.9;
}

.fault {
  margin-top: 8px;
  font-size: 14px;
  color: #475569;
  line-height: 1.5;
}

.result {
  margin-top: 10px;
  font-size: 13px;
  color: #475569;
}

.stars-line {
  margin-top: 8px;
  font-size: 13px;
  color: #059669;
  font-weight: 600;
}

.rating-comment-line {
  margin-top: 6px;
  font-size: 13px;
  line-height: 1.5;
  color: #475569;
}

.row-actions {
  margin-top: 12px;
}

.primary-sm {
  border: none;
  border-radius: 12px;
  padding: 10px 14px;
  font-size: 14px;
  font-weight: 600;
  color: #fff;
  background: linear-gradient(135deg, #059669, #0d9488);
}

.notify-card {
  margin-top: 4px;
}

.empty-state {
  margin-top: 10px;
  padding: 14px;
  font-size: 14px;
  color: #64748b;
  line-height: 1.55;
}

.notify-load-error p {
  margin: 0 0 8px;
  font-size: 13px;
  color: #64748b;
  line-height: 1.5;
}

.notify-load-error strong {
  color: #b91c1c;
  font-size: 14px;
}

.notify-error-detail {
  font-size: 12px;
  color: #475569;
  word-break: break-word;
}

.notify-retry-btn {
  margin-top: 12px;
}

.notify-block-title {
  margin-top: 16px;
  font-size: 14px;
  font-weight: 700;
  color: #0f766e;
}

.notify-block-title-spaced {
  margin-top: 20px;
}

.notify-recipients-scroll {
  max-height: 240px;
  overflow-y: auto;
  margin-top: 10px;
  border-radius: 16px;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
}

.notify-recipient-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  border-bottom: 1px solid #e2e8f0;
}

.notify-recipient-row:last-child {
  border-bottom: none;
}

.notify-recipient-main {
  min-width: 0;
  flex: 1;
}

.notify-recipient-actions {
  flex-shrink: 0;
  padding-top: 2px;
}

.notify-source-pill {
  display: inline-block;
  margin-bottom: 6px;
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 700;
  background: #d1fae5;
  color: #047857;
}

.notify-ding {
  font-size: 13px;
  font-weight: 600;
  color: #0f172a;
  word-break: break-all;
}

.notify-meta-line {
  margin-top: 4px;
  font-size: 12px;
  color: #64748b;
  line-height: 1.5;
}

.notify-env-hint {
  font-size: 11px;
  color: #94a3b8;
  white-space: nowrap;
}

.notify-remove-btn {
  padding: 6px 12px;
  font-size: 12px;
  color: #b91c1c;
  background: #fef2f2;
}

.notify-remove-btn:disabled {
  opacity: 0.6;
}

.notify-add-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 10px;
  align-items: stretch;
}

.notify-ding-input {
  flex: 1;
  min-width: 160px;
  border: 1px solid #dbe4f0;
  border-radius: 16px;
  padding: 12px 14px;
  font-size: 14px;
  background: #fff;
}

/* 检索 / 加入待选：同高、同圆角、维修绿主题，描边 + 实心成对 */
.notify-action-btn {
  flex-shrink: 0;
  min-height: 44px;
  padding: 0 18px;
  border-radius: 14px;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.2;
  cursor: pointer;
  transition:
    transform 0.08s ease,
    background 0.15s ease,
    border-color 0.15s ease,
    box-shadow 0.15s ease,
    filter 0.15s ease,
    opacity 0.15s ease;
  -webkit-tap-highlight-color: transparent;
}

.notify-action-btn:active:not(:disabled) {
  transform: scale(0.97);
}

.notify-action-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
  transform: none;
}

.notify-action-btn-outline {
  border: 2px solid #5eead4;
  background: #fff;
  color: #0f766e;
  box-shadow: 0 1px 2px rgba(13, 148, 136, 0.12);
}

.notify-action-btn-outline:hover:not(:disabled) {
  background: #ecfdf5;
  border-color: #2dd4bf;
}

.notify-action-btn-primary {
  border: none;
  background: linear-gradient(135deg, #059669, #0d9488);
  color: #fff;
  box-shadow: 0 6px 18px rgba(5, 150, 105, 0.28);
}

.notify-action-btn-primary:hover:not(:disabled) {
  filter: brightness(1.05);
  box-shadow: 0 8px 22px rgba(5, 150, 105, 0.32);
}

.notify-pending-section {
  margin-top: 16px;
  padding: 14px;
  border-radius: 16px;
  background: #ecfdf5;
}

.cart-title {
  font-size: 13px;
  font-weight: 700;
  color: #334155;
  margin-bottom: 10px;
}

.notify-pending-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 12px;
}

.notify-pending-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px 8px 12px;
  background: #fff;
  border-radius: 12px;
}

.notify-pending-main {
  min-width: 0;
  flex: 1;
}

.notify-pending-ding {
  font-size: 12px;
  color: #0f172a;
}

.notify-pending-meta {
  margin-top: 4px;
  font-size: 11px;
  color: #64748b;
}

.notify-pending-remove {
  flex-shrink: 0;
  align-self: center;
  margin-left: auto;
  padding: 3px 8px;
  border: none;
  border-radius: 8px;
  font-size: 11px;
  font-weight: 600;
  line-height: 1.3;
  color: #64748b;
  background: #f1f5f9;
  cursor: pointer;
  transition:
    transform 0.08s ease,
    background 0.15s ease,
    color 0.15s ease;
  -webkit-tap-highlight-color: transparent;
}

.notify-pending-remove:hover {
  background: #e2e8f0;
  color: #475569;
}

.notify-pending-remove:active {
  transform: scale(0.96);
}

.notify-submit-btn {
  width: 100%;
  background: linear-gradient(135deg, #059669, #0d9488);
  border: none;
  border-radius: 18px;
  padding: 14px 16px;
  color: #fff;
  font-size: 15px;
  font-weight: 700;
}

.notify-submit-btn:disabled {
  opacity: 0.55;
}

.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
}

.modal-content {
  background: #fff;
  border-radius: 24px;
  padding: 24px;
  max-width: 420px;
  width: 90%;
  box-shadow: 0 24px 48px rgba(15, 23, 42, 0.2);
}

.modal-title {
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}

.modal-body {
  margin-top: 16px;
}

.notify-pick-modal {
  max-width: 400px;
}

.notify-pick-lead {
  font-size: 13px;
  color: #475569;
  line-height: 1.55;
}

.notify-pick-facts {
  list-style: none;
  margin: 14px 0 0;
  padding: 0;
}

.notify-pick-facts li {
  display: flex;
  gap: 10px;
  padding: 8px 0;
  border-bottom: 1px solid #f1f5f9;
  font-size: 14px;
  color: #334155;
}

.notify-pick-facts li span:first-child {
  flex: 0 0 5.5em;
  color: #94a3b8;
  font-size: 12px;
  font-weight: 600;
}

.modal-actions {
  display: flex;
  gap: 12px;
  margin-top: 20px;
}

.modal-actions button {
  flex: 1;
}

.notify-pick-confirm-btn {
  background: linear-gradient(135deg, #059669, #0d9488);
  border: none;
  color: #fff;
}

.modal-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  z-index: 80;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  padding: 16px;
  box-sizing: border-box;
}

.modal {
  width: 100%;
  max-width: 420px;
  background: #fff;
  border-radius: 18px;
  padding: 18px;
}

.modal-title {
  font-size: 17px;
  font-weight: 700;
}

.modal-sub {
  margin: 8px 0 12px;
  font-size: 13px;
  color: #64748b;
}

.textarea {
  width: 100%;
  box-sizing: border-box;
  border-radius: 12px;
  border: 1px solid #e2e8f0;
  padding: 10px;
  font-size: 14px;
  margin-bottom: 14px;
  min-height: 100px;
}

.modal-actions {
  display: flex;
  gap: 10px;
}

.ghost-btn,
.primary-btn {
  flex: 1;
  border-radius: 12px;
  padding: 12px;
  font-size: 15px;
  font-weight: 600;
  border: none;
}

.ghost-btn {
  background: #f1f5f9;
  color: #475569;
}

.primary-btn {
  background: linear-gradient(135deg, #059669, #0d9488);
  color: #fff;
}
</style>
