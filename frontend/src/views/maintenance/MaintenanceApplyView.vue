<template>
  <div class="stack">
    <section class="card">
      <div class="card-title">{{ ui.newCardTitle }}</div>
      <div class="card-sub">{{ ui.newCardSub }}</div>

      <label class="field">
        <span class="label">姓名</span>
        <input class="input input-readonly" type="text" :value="authStore.user?.name || ''" readonly />
      </label>
      <label class="field">
        <span class="label">部门</span>
        <input class="input input-readonly" type="text" :value="deptLine" readonly />
      </label>
      <p v-if="prefillHint" class="prefill-hint">{{ prefillHint }}</p>
      <div v-if="linkedSeatSlotKey" class="prefill-actions">
        <button type="button" class="text-btn" @click="reapplyMySeat">重新填入本人卡位</button>
      </div>
      <p class="input-hint floor-seat-hint">
        <strong>填写说明：</strong>须与首页<strong>电子卡位图</strong>中已有工位一致。楼层请填
        <strong>10F</strong> 或 <strong>11F</strong>（也支持「10楼」「11楼」，将按 10F/11F 识别）。座位号与工位名称中「××工位」的编码一致，如
        <strong>A01</strong>、<strong>B02</strong>，不要加「工位」二字；字母一般用大写。
      </p>
      <label class="field">
        <span class="label">楼层 <em>*</em></span>
        <input
          v-model.trim="form.floor"
          class="input"
          type="text"
          placeholder="例如 10F、11F"
          @input="onSeatFieldInput"
          @blur="validateSeatLocation"
        />
      </label>
      <label class="field">
        <span class="label">座位号 <em>*</em></span>
        <input
          v-model.trim="form.seat_number"
          class="input"
          type="text"
          placeholder="例如 A01、B02（须为卡位图中已有编号）"
          @input="onSeatFieldInput"
          @blur="validateSeatLocation"
        />
      </label>
      <p v-if="seatLocationError" class="input-error" role="alert">{{ seatLocationError }}</p>
      <label class="field">
        <span class="label">故障描述 <em>*</em></span>
        <textarea v-model.trim="form.fault_description" class="textarea" rows="4" placeholder="请描述故障现象" />
      </label>
      <label class="field">
        <span class="label">维修期望时间（北京时间）<em>*</em></span>
        <input v-model="form.expected_local" class="input" type="datetime-local" />
      </label>

      <button type="button" class="submit-btn" :disabled="submitting" @click="submit">
        {{ submitting ? ui.submitBusy : ui.submitLabel }}
      </button>
    </section>

    <section class="card">
      <div class="card-head">
        <div class="card-title">我的工单</div>
        <button type="button" class="text-btn" @click="refresh">刷新</button>
      </div>
      <div v-if="loading && !tickets.length" class="muted">加载中…</div>
      <div v-else-if="!tickets.length" class="muted">{{ ui.myTicketsEmpty }}</div>
      <template v-else>
        <MaintenanceTicketSearchPanel
          v-model:fault="filterFault"
          v-model:result="filterResult"
          v-model:time-field="filterTimeField"
          v-model:time-start="filterTimeStart"
          v-model:time-end="filterTimeEnd"
          :total-count="tickets.length"
          :shown-count="filteredTickets.length"
          @search="runTicketSearch"
          @reset="resetTicketFilters"
        />
        <div v-if="!filteredTickets.length" class="muted filter-empty">
          没有符合当前检索条件的工单，可修改条件后点击「搜索」，或点击「清空条件」显示全部。
        </div>
        <div v-else class="ticket-list" :class="{ 'ticket-list-scroll': filteredTickets.length > 5 }">
          <div v-for="t in filteredTickets" :key="t.id" class="ticket">
            <div class="ticket-row">
              <span class="mono">#{{ t.id }}</span>
              <span class="pill" :class="statusClass(t.status)">{{ statusLabel(t.status) }}</span>
            </div>
            <div class="ticket-meta">
              {{ t.floor }} / {{ t.seat_number }} · 期望 {{ formatDateTimeAsiaShanghai(t.expected_repair_at) }}
            </div>
            <div class="ticket-meta subtle">提交 {{ formatDateTimeAsiaShanghai(t.created_at) }}</div>
            <div class="ticket-fault">{{ t.fault_description }}</div>
            <div v-if="t.handler_result" class="ticket-result">
              <strong>处理结果：</strong>{{ t.handler_result }}
            </div>
            <div v-if="t.status === 'awaiting_rating'" class="rate-row">
              <button type="button" class="rate-btn" @click="openRate(t)">去评价（1～5 星）</button>
            </div>
            <div v-if="t.status === 'closed' && t.rating != null" class="stars">已评分：{{ t.rating }} 星</div>
            <div v-if="t.status === 'closed' && t.rating_comment" class="ticket-rating-comment">
              <strong>评价备注：</strong>{{ t.rating_comment }}
            </div>
          </div>
        </div>
      </template>
    </section>

    <div v-if="rateModal.show" class="modal-mask" @click.self="rateModal.show = false">
      <div class="modal">
        <div class="modal-title">工单 #{{ rateModal.ticket?.id }} 满意度</div>
        <p class="modal-sub">请打分，完成后工单闭环归档。</p>
        <div class="star-row">
          <button
            v-for="n in 5"
            :key="n"
            type="button"
            class="star"
            :class="{ on: rateModal.pick >= n }"
            @click="rateModal.pick = n"
          >
            ★
          </button>
        </div>
        <label class="rate-comment-label" for="rate-comment-input">备注（选填）</label>
        <textarea
          id="rate-comment-input"
          v-model="rateModal.comment"
          class="rate-comment-input"
          rows="3"
          maxlength="2000"
          placeholder="可填写对本次维修服务的文字评价"
        />
        <div class="modal-actions">
          <button type="button" class="ghost-btn" @click="rateModal.show = false">取消</button>
          <button type="button" class="primary-btn" :disabled="rateModal.pick < 1 || ratingSubmitting" @click="submitRating">
            {{ ratingSubmitting ? "提交中…" : "提交评价" }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, inject, onActivated, ref } from "vue";
import { useRoute } from "vue-router";
import MaintenanceTicketSearchPanel from "../../components/maintenance/MaintenanceTicketSearchPanel.vue";
import { useAuthStore } from "../../stores/auth";
import { useMaintenanceDataStore } from "../../stores/maintenanceData";
import {
  createMaintenanceTicket,
  rateMaintenanceTicket,
  type MaintenanceChannel,
  type MaintenanceTicket
} from "../../api/maintenance";
import { fetchSeatAssignments } from "../../api/seatAssignment";
import { filterMaintenanceTicketsBySearch } from "../../utils/maintenanceTicketSearch";
import {
  buildValidFloorSeatKeySet,
  findSeatSlotKeyForDingUserid,
  isKnownFloorSeat,
  resolveSeatSlotKeyForFloorSeat,
  seatSlotLabelsFromKey
} from "../../utils/seatMaintenanceSlot";
import {
  beijingWallTimeToUtcIso,
  formatDateTimeAsiaShanghai,
  nowBeijingInputValue
} from "../../utils/format";

const route = useRoute();
const authStore = useAuthStore();
authStore.loadFromStorage();
const maintenanceStore = useMaintenanceDataStore();

const channel = computed<MaintenanceChannel>(() =>
  route.meta.maintenanceChannel === "daily" ? "daily" : "it"
);

const ui = computed(() => {
  if (channel.value === "daily") {
    return {
      newCardTitle: "新建日常报修单",
      newCardSub: "姓名与部门为当前登录账号信息，不可修改。",
      submitLabel: "提交日常报修",
      submitBusy: "提交中…",
      myTicketsEmpty: "暂无日常维修工单，提交后钉钉将通知维修人员。",
      toastSubmittedTitle: "日常报修已提交",
      toastSubmittedSub: "维修人员将收到钉钉通知。"
    };
  }
  return {
    newCardTitle: "新建IT报修单",
    newCardSub: "姓名与部门为当前登录账号信息，不可修改。",
    submitLabel: "提交报修",
    submitBusy: "提交中…",
    myTicketsEmpty: "暂无工单，提交后钉钉将通知维修人员。",
    toastSubmittedTitle: "已提交",
    toastSubmittedSub: "维修人员将收到钉钉通知。"
  };
});

const showToast =
  inject<(title: string, message?: string, type?: "success" | "warning" | "error") => void>("maintenanceShowToast") ??
  (() => {});

const form = ref({
  floor: "",
  seat_number: "",
  fault_description: "",
  expected_local: nowBeijingInputValue()
});

/** 与卡位图 seat-assignments key 一致时随表单提交，用于首页工位「待维修」态 */
const linkedSeatSlotKey = ref<string | null>(null);
const prefillHint = ref("");
/** 最近一次拉取的工位分配，用于手填合法楼层/座位时反查 seat_slot_key */
const lastAssignments = ref<Record<string, string>>({});
/** 卡位图允许的 楼层|座位 规范键集合 */
const validFloorSeatKeys = ref<Set<string>>(new Set());
const seatLocationError = ref("");

const submitting = ref(false);
const loading = ref(false);
const tickets = ref<MaintenanceTicket[]>([]);

/** 查询表单（改后需点「搜索」才生效） */
const filterFault = ref("");
const filterResult = ref("");
const filterTimeField = ref<"created" | "expected" | "handled">("created");
const filterTimeStart = ref("");
const filterTimeEnd = ref("");

/** 最近一次「搜索」应用的快照 */
const appliedFault = ref("");
const appliedResult = ref("");
const appliedTimeField = ref<"created" | "expected" | "handled">("created");
const appliedTimeStart = ref("");
const appliedTimeEnd = ref("");

const filteredTickets = computed(() =>
  filterMaintenanceTicketsBySearch(tickets.value, {
    fault: appliedFault.value,
    result: appliedResult.value,
    timeField: appliedTimeField.value,
    timeStart: appliedTimeStart.value,
    timeEnd: appliedTimeEnd.value
  })
);

function runTicketSearch() {
  appliedFault.value = filterFault.value.trim();
  appliedResult.value = filterResult.value.trim();
  appliedTimeField.value = filterTimeField.value;
  appliedTimeStart.value = filterTimeStart.value.trim();
  appliedTimeEnd.value = filterTimeEnd.value.trim();
}

function resetTicketFilters() {
  filterFault.value = "";
  filterResult.value = "";
  filterTimeField.value = "created";
  filterTimeStart.value = "";
  filterTimeEnd.value = "";
  appliedFault.value = "";
  appliedResult.value = "";
  appliedTimeField.value = "created";
  appliedTimeStart.value = "";
  appliedTimeEnd.value = "";
}

const rateModal = ref({
  show: false,
  ticket: null as MaintenanceTicket | null,
  pick: 0,
  comment: ""
});
const ratingSubmitting = ref(false);

const deptLine = computed(
  () =>
    authStore.user?.department_full_name ||
    authStore.user?.department_name ||
    (authStore.user?.department_names?.length ? authStore.user!.department_names!.join("、") : "") ||
    "—"
);

function statusLabel(s: string) {
  if (s === "open") return "待处理";
  if (s === "awaiting_rating") return "待我评价";
  if (s === "closed") return "已完结";
  return s;
}

function statusClass(s: string) {
  if (s === "open") return "p-open";
  if (s === "awaiting_rating") return "p-wait";
  if (s === "closed") return "p-done";
  return "";
}

async function load() {
  loading.value = true;
  try {
    tickets.value = await maintenanceStore.ensureMyTickets(channel.value);
  } catch (e: unknown) {
    showToast("加载失败", String((e as Error)?.message || "请稍后重试"), "error");
  } finally {
    loading.value = false;
  }
}

async function refresh() {
  maintenanceStore.invalidateMyTickets(channel.value);
  await load();
}

function applyMySeatPrefill(assignments: Record<string, string>) {
  prefillHint.value = "";
  const ding = authStore.user?.ding_userid?.trim();
  if (!ding) {
    prefillHint.value = "当前账号无钉钉用户标识，无法从卡位图自动带出工位。";
    linkedSeatSlotKey.value = null;
    return;
  }
  const key = findSeatSlotKeyForDingUserid(assignments, ding);
  if (!key) {
    prefillHint.value = "未在卡位图中找到与当前账号绑定的工位，请从已有工位中选择并手填楼层和座位号（可为他人代报）。";
    linkedSeatSlotKey.value = null;
    return;
  }
  const labels = seatSlotLabelsFromKey(key);
  if (!labels) {
    prefillHint.value = "已找到工位绑定，但无法解析为表单格式，请按上方说明手填。";
    linkedSeatSlotKey.value = null;
    return;
  }
  form.value.floor = labels.floor;
  form.value.seat_number = labels.seat_number;
  linkedSeatSlotKey.value = key;
  seatLocationError.value = "";
  prefillHint.value =
    "已根据电子卡位图本人绑定的工位填入楼层与座位号；修改楼层或座位号后不再绑定卡位高亮（可为他人代报）。";
}

async function refreshSeatCatalogAndPrefill() {
  try {
    const assignments = await fetchSeatAssignments();
    lastAssignments.value = assignments;
    validFloorSeatKeys.value = buildValidFloorSeatKeySet(assignments);
    applyMySeatPrefill(assignments);
  } catch {
    lastAssignments.value = {};
    validFloorSeatKeys.value = buildValidFloorSeatKeySet({});
    prefillHint.value = "工位分配表暂无法加载，已仅按卡位图演示工位校验；请稍后刷新重试。";
    linkedSeatSlotKey.value = null;
  }
}

function validateSeatLocation() {
  seatLocationError.value = "";
  const f = form.value.floor.trim();
  const s = form.value.seat_number.trim();
  if (!f && !s) {
    return;
  }
  if (!f || !s) {
    seatLocationError.value = "请同时填写楼层与座位号。";
    return;
  }
  if (!validFloorSeatKeys.value.size || !isKnownFloorSeat(validFloorSeatKeys.value, f, s)) {
    seatLocationError.value = "当前组合不是电子卡位图中的已有工位，请按上方说明修改后重新输入。";
  }
}

function onSeatFieldInput() {
  linkedSeatSlotKey.value = null;
  seatLocationError.value = "";
}

function reapplyMySeat() {
  void refreshSeatCatalogAndPrefill();
}

onActivated(() => {
  void load();
  void refreshSeatCatalogAndPrefill();
});

async function submit() {
  if (!form.value.floor || !form.value.seat_number || !form.value.fault_description || !form.value.expected_local) {
    showToast("请填写完整", "楼层、座位、故障与期望时间均为必填", "warning");
    return;
  }
  if (!validFloorSeatKeys.value.size || !isKnownFloorSeat(validFloorSeatKeys.value, form.value.floor, form.value.seat_number)) {
    validateSeatLocation();
    showToast("楼层或座位号不正确", "请填写电子卡位图中已存在的楼层与工位编号，参见输入框上方说明。", "warning");
    return;
  }
  const slotForSubmit =
    linkedSeatSlotKey.value ||
    resolveSeatSlotKeyForFloorSeat(lastAssignments.value, form.value.floor, form.value.seat_number) ||
    undefined;
  const iso = beijingWallTimeToUtcIso(form.value.expected_local);
  submitting.value = true;
  try {
    await createMaintenanceTicket({
      floor: form.value.floor,
      seat_number: form.value.seat_number,
      fault_description: form.value.fault_description,
      expected_repair_at: iso,
      seat_slot_key: slotForSubmit,
      channel: channel.value
    });
    showToast(ui.value.toastSubmittedTitle, ui.value.toastSubmittedSub);
    form.value.floor = "";
    form.value.seat_number = "";
    form.value.fault_description = "";
    form.value.expected_local = nowBeijingInputValue();
    linkedSeatSlotKey.value = null;
    seatLocationError.value = "";
    maintenanceStore.invalidateLists();
    await load();
    await refreshSeatCatalogAndPrefill();
  } catch (e: unknown) {
    showToast("提交失败", String((e as Error)?.message || "请稍后重试"), "error");
  } finally {
    submitting.value = false;
  }
}

function openRate(t: MaintenanceTicket) {
  rateModal.value = { show: true, ticket: t, pick: 0, comment: "" };
}

async function submitRating() {
  const t = rateModal.value.ticket;
  if (!t || rateModal.value.pick < 1) return;
  ratingSubmitting.value = true;
  try {
    await rateMaintenanceTicket(t.id, rateModal.value.pick, rateModal.value.comment);
    showToast("感谢评价", "工单已完结归档");
    rateModal.value.show = false;
    maintenanceStore.invalidateLists();
    await load();
  } catch (e: unknown) {
    showToast("评价失败", String((e as Error)?.message || "请稍后重试"), "error");
  } finally {
    ratingSubmitting.value = false;
  }
}
</script>

<style scoped>
.stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.card {
  background: #fff;
  border-radius: 18px;
  padding: 18px 16px;
  box-shadow: 0 12px 32px rgba(15, 23, 42, 0.06);
}

.card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.card-title {
  font-size: 17px;
  font-weight: 700;
  color: #0f172a;
}

.card-sub {
  margin: 6px 0 14px;
  font-size: 13px;
  color: #64748b;
}

.prefill-hint {
  margin: 0 0 10px;
  font-size: 12px;
  line-height: 1.55;
  color: #475569;
}

.prefill-actions {
  margin: -4px 0 12px;
}

.input-hint.floor-seat-hint {
  margin: 0 0 10px;
  font-size: 12px;
  line-height: 1.55;
  color: #64748b;
}

.input-hint.floor-seat-hint strong {
  color: #475569;
}

.input-error {
  margin: -4px 0 12px;
  font-size: 12px;
  line-height: 1.45;
  color: #b91c1c;
  font-weight: 600;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 12px;
}

.label {
  font-size: 13px;
  font-weight: 600;
  color: #475569;
}

.label em {
  color: #dc2626;
  font-style: normal;
}

.input,
.textarea {
  border-radius: 12px;
  border: 1px solid #e2e8f0;
  padding: 10px 12px;
  font-size: 15px;
  box-sizing: border-box;
  width: 100%;
}

.input-readonly {
  background: #f8fafc;
  color: #64748b;
}

.textarea {
  resize: vertical;
  min-height: 88px;
}

.submit-btn {
  width: 100%;
  margin-top: 8px;
  border: none;
  border-radius: 14px;
  padding: 12px;
  font-size: 15px;
  font-weight: 700;
  color: #fff;
  background: linear-gradient(135deg, #059669, #0d9488);
}

.submit-btn:disabled {
  opacity: 0.6;
}

.text-btn {
  border: none;
  background: none;
  color: #059669;
  font-size: 13px;
  font-weight: 600;
}

.filter-empty {
  padding: 12px 0 4px;
}

.muted {
  color: #94a3b8;
  font-size: 14px;
  padding: 8px 0;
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

.ticket:first-of-type {
  border-top: none;
  padding-top: 4px;
}

.ticket-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.mono {
  font-family: ui-monospace, monospace;
  font-size: 13px;
  color: #0f172a;
  font-weight: 600;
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

.ticket-meta {
  margin-top: 6px;
  font-size: 12px;
  color: #64748b;
}

.ticket-meta.subtle {
  margin-top: 4px;
  opacity: 0.85;
}

.ticket-fault {
  margin-top: 8px;
  font-size: 14px;
  color: #334155;
  line-height: 1.5;
}

.ticket-result {
  margin-top: 10px;
  font-size: 13px;
  color: #475569;
  line-height: 1.45;
}

.rate-row {
  margin-top: 10px;
}

.rate-btn {
  border: none;
  border-radius: 12px;
  padding: 10px 14px;
  font-size: 14px;
  font-weight: 600;
  color: #fff;
  background: linear-gradient(135deg, #2563eb, #0ea5e9);
}

.stars {
  margin-top: 8px;
  font-size: 13px;
  color: #059669;
  font-weight: 600;
}

.modal-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  z-index: 80;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  padding: 20px;
  box-sizing: border-box;
}

.modal {
  width: 100%;
  max-width: 400px;
  background: #fff;
  border-radius: 20px 20px 12px 12px;
  padding: 20px 18px;
  box-shadow: 0 -8px 40px rgba(0, 0, 0, 0.18);
}

.modal-title {
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}

.modal-sub {
  margin: 8px 0 14px;
  font-size: 13px;
  color: #64748b;
}

.star-row {
  display: flex;
  justify-content: center;
  gap: 8px;
  margin-bottom: 12px;
}

.rate-comment-label {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: #334155;
  margin-bottom: 6px;
}

.rate-comment-input {
  width: 100%;
  box-sizing: border-box;
  margin-bottom: 16px;
  padding: 10px 12px;
  border-radius: 12px;
  border: 1px solid #e2e8f0;
  font-size: 14px;
  line-height: 1.5;
  color: #0f172a;
  resize: vertical;
  min-height: 72px;
  font-family: inherit;
}

.rate-comment-input::placeholder {
  color: #94a3b8;
}

.ticket-rating-comment {
  margin-top: 6px;
  font-size: 13px;
  line-height: 1.5;
  color: #475569;
}

.star {
  border: none;
  background: none;
  font-size: 36px;
  line-height: 1;
  color: #e2e8f0;
  padding: 0;
  cursor: pointer;
}

.star.on {
  color: #f59e0b;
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

.primary-btn:disabled {
  opacity: 0.55;
}
</style>
