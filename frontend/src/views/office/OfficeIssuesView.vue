<template>
  <div class="stack">
    <section class="form-card">
      <div class="section-title">领用登记</div>
      <div class="section-sub">可一次选择多种物品，加入待选后统一提交。默认按当前登录人和部门登记。</div>

      <div class="receiver-card">
        <div class="receiver-name">{{ currentUser?.name || "当前用户" }}</div>
        <div class="receiver-meta">{{ currentUser?.department_full_name || currentUser?.department_name || "未设置部门" }}</div>
      </div>

      <div class="form">
        <label class="field">
          <span>选择物品</span>
          <input
            v-model="itemSearchText"
            class="search-input"
            placeholder="输入物品名称模糊搜索，或从下拉选择"
            @focus="showItemSuggestions = true"
            @blur="scheduleHideSuggestions"
          />
          <select v-model.number="addItemId" class="select-input">
            <option :value="0">从下拉选择物品</option>
            <option v-for="item in items" :key="item.id" :value="item.id">{{ item.name }}</option>
          </select>
        </label>

        <div v-if="filteredSuggestions.length && showItemSuggestions" class="suggestion-list">
          <button
            v-for="item in filteredSuggestions.slice(0, 8)"
            :key="item.id"
            class="suggestion-item"
            @click="selectSuggestion(item)"
          >
            {{ item.name }}（{{ item.unit }} / 库存 {{ stockByItem.get(item.id)?.current_stock ?? 0 }}）
          </button>
        </div>

        <div v-if="addItem">
          <label class="field">
            <span>领用数量</span>
            <input v-model.number="addQty" type="number" min="1" placeholder="数量" />
          </label>
        </div>
        <div v-if="addItem" class="add-actions">
          <button class="secondary-btn" :disabled="!addItemId || addQty < 1" @click="addToCart">加入待选</button>
        </div>

        <div v-if="cart.length" class="cart-section">
          <div class="cart-title">待选领用明细（{{ cart.length }} 种）</div>
          <div class="cart-list">
            <div v-for="(c, i) in cart" :key="`${c.item_id}-${i}`" class="cart-row">
              <span>{{ itemNameMap.get(c.item_id) || "?" }} × {{ c.quantity }}</span>
              <button class="ghost-btn small" @click="removeFromCart(i)">移除</button>
            </div>
          </div>
        </div>

        <label class="field">
          <span>领用时间</span>
          <input v-model="form.issue_date" type="datetime-local" class="datetime-input" />
        </label>
        <label class="field">
          <span>备注</span>
          <input v-model="form.note" placeholder="如：项目补充用纸、会议材料等" />
        </label>
        <button class="primary-btn" :disabled="submitting || !cart.length" @click="openConfirmModal">
          {{ submitting ? "提交中..." : "提交领用" }}
        </button>
      </div>
    </section>

    <section class="query-card">
      <div class="section-title">查询领用明细</div>
      <div class="section-sub">下方默认展示最近30条所有人员记录，滑动查看。可按领用人、部门、时间段查询。管理员可查看金额。</div>
      <div class="query-form">
        <input v-model="queryCreatorName" placeholder="领用人姓名" class="query-input" />
        <input v-model="queryDepartmentName" placeholder="领用部门" class="query-input" />
        <input v-model="queryStartDate" type="date" class="query-input query-date" />
        <input v-model="queryEndDate" type="date" class="query-input query-date" />
        <button class="primary-btn small" @click="searchRecords">查询</button>
      </div>
      <div v-if="isOfficeAdmin" class="record-export-actions">
        <button
          type="button"
          class="secondary-btn export-btn"
          :disabled="exportingOfficeIssuesAll"
          title="无筛选条件，导出当前库中全部领用记录（数据量大时可能稍慢）"
          @click="exportOfficeIssuesAll"
        >
          {{ exportingOfficeIssuesAll ? "导出中…" : "下载所有办公领用明细" }}
        </button>
        <button
          type="button"
          class="primary-btn export-btn"
          :disabled="exportingOfficeIssuesFiltered"
          title="导出当前列表：未点「查询」时为最近记录；点查询后为筛选结果"
          @click="exportOfficeIssuesFiltered"
        >
          {{ exportingOfficeIssuesFiltered ? "导出中…" : `下载筛选后办公领用明细（${queryRecords.length}）` }}
        </button>
      </div>
      <div class="records-scroll" v-if="queryRecords.length">
        <div v-for="rec in queryRecords" :key="rec.id" class="record-card">
          <div class="record-top">
            <div class="record-title">{{ rec.item_name }}</div>
            <span class="record-badge">{{ rec.quantity }} 件</span>
          </div>
          <div v-if="isOfficeAdmin" class="record-sub">金额 {{ formatMoney(rec.amount) }} 元</div>
          <div class="record-sub">
            {{ rec.created_by_name || "未知" }} · 部门：{{ rec.receiver_department_name?.trim() || "—" }} ·
            {{ formatDateTime(rec.issue_date) }}
          </div>
        </div>
      </div>
      <div v-else-if="querySearched" class="empty-state">暂无领用记录</div>
    </section>

    <section v-if="isOfficeAdmin" class="notify-admin-card">
      <div class="section-title">领用钉钉通知人</div>
      <div class="section-sub">
        仅行政管理员与系统管理员可见。下列为当前会收到「领用登记」钉钉工作通知的人员（含服务器环境变量配置与已追加名单）。「管理员追加」可在列表中删除；「环境配置」需在服务器 .env 修改 DINGTALK_ISSUE_NOTIFY_USERID 并重启后端。
      </div>

      <div class="notify-block-title">当前通知对象</div>
      <div v-if="notifyRecipientsLoading" class="empty-state">加载中…</div>
      <div v-else-if="notifyRecipientsError" class="empty-state notify-load-error">
        <p><strong>无法加载当前通知人</strong></p>
        <p class="notify-error-detail">{{ notifyRecipientsError }}</p>
        <button type="button" class="secondary-btn notify-retry-btn" @click="loadNotifyRecipients">重试</button>
      </div>
      <div v-else-if="!notifyRecipients.length" class="empty-state">
        暂无通知对象。请在服务器 .env 配置 DINGTALK_ISSUE_NOTIFY_USERID（逗号分隔 ding_userid），或使用下方功能追加已在系统中同步的员工。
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
              :disabled="notifyDeletingDing === r.ding_userid"
              @click="confirmRemoveNotifyRecipient(r)"
            >
              {{ notifyDeletingDing === r.ding_userid ? "删除中…" : "删除" }}
            </button>
            <span v-else class="notify-env-hint">环境配置</span>
          </div>
        </div>
      </div>

      <div class="notify-block-title notify-block-title-spaced">追加通知人</div>
      <div class="notify-add-row">
        <input
          v-model="notifyDingInput"
          type="text"
          class="notify-ding-input"
          placeholder="输入 ding_userid 检索"
          autocomplete="off"
        />
        <button type="button" class="secondary-btn notify-search-btn" :disabled="notifyLookupLoading" @click="runNotifyLookup">
          {{ notifyLookupLoading ? "检索中…" : "检索" }}
        </button>
        <button
          type="button"
          class="secondary-btn notify-add-pick-btn"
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
            <div>
              <div class="mono notify-pending-ding">{{ p.ding_userid }}</div>
              <div class="notify-pending-meta">{{ p.name || "—" }} · {{ p.department_name || "—" }} · {{ p.position || "—" }}</div>
            </div>
            <button type="button" class="ghost-btn small" @click="removeNotifyPending(idx)">移除</button>
          </div>
        </div>
        <button type="button" class="primary-btn notify-submit-btn" :disabled="notifySubmitting" @click="submitNotifyPending">
          {{ notifySubmitting ? "提交中…" : "提交至通知名单" }}
        </button>
      </div>
    </section>
  </div>

  <teleport to="body">
    <div v-if="confirmModal.show" class="modal-overlay" @click.self="confirmModal.show = false">
      <div class="modal-content">
        <div class="modal-title">确认提交领用</div>
        <div class="modal-body">
          <p>请确认以下领用明细是否正确：</p>
          <div class="modal-list">
            <div v-for="c in cart" :key="c.item_id" class="modal-row">
              {{ itemNameMap.get(c.item_id) || "?" }} × {{ c.quantity }}
            </div>
          </div>
        </div>
        <div class="modal-actions">
          <button class="ghost-btn" @click="confirmModal.show = false">取消</button>
          <button class="primary-btn" @click="doSubmit">确认提交</button>
        </div>
      </div>
    </div>
  </teleport>

  <teleport to="body">
    <div v-if="notifyPickModal.show" class="modal-overlay" @click.self="notifyPickModal.show = false">
      <div class="modal-content notify-pick-modal">
        <div class="modal-title">加入待选通知人</div>
        <div class="modal-body" v-if="notifyPickModal.detail">
          <p class="notify-pick-lead">是否将以下人员加入待选？提交至通知名单后，领用钉钉通知将一并发送给该人员。</p>
          <ul class="notify-pick-facts">
            <li><span>姓名</span>{{ notifyPickModal.detail.name || "—" }}</li>
            <li><span>部门</span>{{ notifyPickModal.detail.department_name || "—" }}</li>
            <li><span>岗位</span>{{ notifyPickModal.detail.position || "—" }}</li>
            <li><span>ding_userid</span><span class="mono">{{ notifyPickModal.detail.ding_userid }}</span></li>
          </ul>
        </div>
        <div class="modal-actions">
          <button type="button" class="ghost-btn" @click="notifyPickModal.show = false">取消</button>
          <button type="button" class="primary-btn" @click="confirmNotifyAddToPending">加入待选</button>
        </div>
      </div>
    </div>
  </teleport>

  <BaseToast :show="toast.show" :title="toast.title" :message="toast.message" :type="toast.type" />
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import BaseToast from "../../components/BaseToast.vue";
import {
  addIssueNotifyRecipients,
  deleteIssueNotifyRecipient,
  createOfficeIssue,
  createOfficeIssueBatch,
  fetchIssueNotifyRecipients,
  fetchIssueRecordsQuery,
  lookupIssueNotifyRecipient,
  type IssueNotifyLookup,
  type IssueNotifyRecipient,
  type OfficeItem,
  type OfficeIssueRecordWithNames
} from "../../api/office";
import { fetchCurrentUser, type CurrentUser } from "../../api/user";
import { useOfficeMessageSyncAfterChange } from "../../composables/useOfficeMessageSyncAfterChange";
import { storeToRefs } from "pinia";
import { useAuthStore } from "../../stores/auth";
import { useOfficeDataStore } from "../../stores/officeData";
import { formatDateTime, formatHttpError, formatMoney, nowLocalInputValue } from "../../utils/format";

const officeData = useOfficeDataStore();
const { officeItems, officeStock } = storeToRefs(officeData);
const authStore = useAuthStore();
const requestOfficeMessageSync = useOfficeMessageSyncAfterChange();

const currentUser = ref<CurrentUser | null>(null);
const items = computed(() => officeItems.value ?? []);
const stockList = computed(() => officeStock.value ?? []);
const cart = ref<{ item_id: number; quantity: number; unit_price: number }[]>([]);
const addItemId = ref(0);
const addQty = ref(1);
const addUnitPrice = ref(0);
const itemSearchText = ref("");
const showItemSuggestions = ref(false);
const submitting = ref(false);
const queryRecords = ref<OfficeIssueRecordWithNames[]>([]);
const querySearched = ref(false);
const queryCreatorName = ref("");
const queryDepartmentName = ref("");
const queryStartDate = ref("");
const queryEndDate = ref("");
const confirmModal = reactive({ show: false });

/** 与 Pinia 合并：在布局里「临时赋权」后仅更新了 authStore 时，也能看到通知人配置并带上权限请求接口 */
const isOfficeAdmin = computed(() => {
  const a = currentUser.value?.roles ?? [];
  const b = authStore.user?.roles ?? [];
  const codes = new Set([...a, ...b]);
  return codes.has("office_admin") || codes.has("system_admin");
});

const notifyRecipients = ref<IssueNotifyRecipient[]>([]);
const notifyRecipientsLoading = ref(false);
const notifyRecipientsError = ref("");
const notifyDeletingDing = ref("");
const notifyDingInput = ref("");
const notifyLookupLoading = ref(false);
const notifySubmitting = ref(false);
type NotifyPendingLine = IssueNotifyLookup;
const notifyPendingCart = ref<NotifyPendingLine[]>([]);
const notifyPickModal = reactive<{ show: boolean; detail: NotifyPendingLine | null }>({
  show: false,
  detail: null
});

function scheduleHideSuggestions() {
  window.setTimeout(() => {
    showItemSuggestions.value = false;
  }, 150);
}

function notifySourceLabel(source: string): string {
  if (source === "env") return "环境配置";
  if (source === "database") return "管理员追加";
  return source;
}

async function loadNotifyRecipients() {
  if (!isOfficeAdmin.value) return;
  notifyRecipientsError.value = "";
  notifyRecipientsLoading.value = true;
  try {
    notifyRecipients.value = await fetchIssueNotifyRecipients();
  } catch (e: unknown) {
    notifyRecipients.value = [];
    const status = (e as { response?: { status?: number } })?.response?.status;
    const msg = formatHttpError(e);
    notifyRecipientsError.value = msg;
    const hint403 =
      status === 403 || /Insufficient permissions|权限/i.test(msg)
        ? " 若刚完成赋权，请点「重试」；仍失败请重新登录后再进入本页。"
        : "";
    showToast("加载失败", msg + hint403, "error");
  } finally {
    notifyRecipientsLoading.value = false;
  }
}

watch(
  isOfficeAdmin,
  (v) => {
    if (v) void loadNotifyRecipients();
  },
  { immediate: true }
);

async function runNotifyLookup() {
  const q = notifyDingInput.value.trim();
  if (!q) {
    showToast("请输入 ding_userid", "", "warning");
    return;
  }
  notifyLookupLoading.value = true;
  try {
    const d = await lookupIssueNotifyRecipient(q);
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
    const d = await lookupIssueNotifyRecipient(q);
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
    await addIssueNotifyRecipients(notifyPendingCart.value.map((p) => p.ding_userid));
    showToast("已更新通知名单", "新增人员将参与后续领用钉钉通知", "success");
    notifyPendingCart.value = [];
    await loadNotifyRecipients();
  } catch (e: unknown) {
    const msg = formatHttpError(e);
    showToast("提交未生效", msg, "error");
  } finally {
    notifySubmitting.value = false;
  }
}

async function confirmRemoveNotifyRecipient(r: IssueNotifyRecipient) {
  if (r.source !== "database") return;
  const label = r.name?.trim() || r.ding_userid;
  if (
    !window.confirm(
      `确定从通知名单中删除「${label}」？删除后对方不再收到领用钉钉通知（若仍在环境变量名单中仍会收到，需改 .env）。`
    )
  ) {
    return;
  }
  notifyDeletingDing.value = r.ding_userid;
  try {
    await deleteIssueNotifyRecipient(r.ding_userid);
    showToast("已删除", "已从追加通知名单中移除", "success");
    notifyPendingCart.value = notifyPendingCart.value.filter((p) => p.ding_userid !== r.ding_userid);
    await loadNotifyRecipients();
  } catch (e: unknown) {
    showToast("删除失败", formatHttpError(e), "error");
  } finally {
    notifyDeletingDing.value = "";
  }
}

const toast = reactive({
  show: false,
  title: "",
  message: "",
  type: "success" as "success" | "warning" | "error"
});

const form = reactive({
  issue_date: nowLocalInputValue(),
  note: ""
});

const addItem = computed(() => items.value.find((i) => i.id === addItemId.value));
const itemNameMap = computed(() => new Map(items.value.map((i) => [i.id, i.name])));
const stockByItem = computed(() => new Map(stockList.value.map((s) => [s.item_id, s])));
const filteredSuggestions = computed(() => {
  const kw = itemSearchText.value.trim().toLowerCase();
  if (!kw) return items.value;
  return items.value.filter((i) => i.name.toLowerCase().includes(kw));
});

watch(addItemId, (id) => {
  const item = items.value.find((i) => i.id === id);
  if (item) {
    addUnitPrice.value = Number(item.price || item.accounting_price || 0);
    itemSearchText.value = item.name;
  }
});

watch(addItem, (item) => {
  if (item) addUnitPrice.value = Number(item.price || item.accounting_price || 0);
});

function selectSuggestion(item: OfficeItem) {
  addItemId.value = item.id;
  addQty.value = 1;
  addUnitPrice.value = Number(item.price || item.accounting_price || 0);
  itemSearchText.value = item.name;
  showItemSuggestions.value = false;
}

function addToCart() {
  if (!addItemId.value || addQty.value < 1) return;
  const stock = stockByItem.value.get(addItemId.value);
  const available = stock ? stock.current_stock : 0;
  const inCart = cart.value.find((c) => c.item_id === addItemId.value);
  const total = (inCart?.quantity || 0) + addQty.value;
  if (total > available) {
    showToast("库存不足", `当前库存仅剩 ${available}`, "error");
    return;
  }
  if (inCart) {
    inCart.quantity += addQty.value;
  } else {
    cart.value.push({
      item_id: addItemId.value,
      quantity: addQty.value,
      unit_price: addUnitPrice.value
    });
  }
  addItemId.value = 0;
  addQty.value = 1;
  addUnitPrice.value = 0;
  itemSearchText.value = "";
}

function removeFromCart(idx: number) {
  cart.value.splice(idx, 1);
}

function openConfirmModal() {
  if (!cart.value.length) return;
  confirmModal.show = true;
}

async function doSubmit() {
  confirmModal.show = false;
  if (!cart.value.length) return;
  submitting.value = true;
  try {
    if (cart.value.length === 1) {
      await createOfficeIssue({
        item_id: cart.value[0].item_id,
        quantity: cart.value[0].quantity,
        unit_price: cart.value[0].unit_price,
        issue_date: form.issue_date,
        note: form.note || undefined
      });
    } else {
      await createOfficeIssueBatch({
        lines: cart.value.map((c) => ({
          item_id: c.item_id,
          quantity: c.quantity,
          unit_price: c.unit_price
        })),
        issue_date: form.issue_date,
        note: form.note || undefined
      });
    }
    showToast("领用已提交", "刷新后月度统计和库存会同步变化");
    cart.value = [];
    form.issue_date = nowLocalInputValue();
    form.note = "";
    await officeData.refreshSharedLists();
    requestOfficeMessageSync();
    if (querySearched.value) await loadRecentRecords();
  } catch (error: any) {
    const msg = error?.response?.data?.detail || error?.response?.data?.message || error?.message || "请稍后重试";
    showToast("提交失败", typeof msg === "string" ? msg : "请稍后重试", "error");
  } finally {
    submitting.value = false;
  }
}

function showToast(title: string, message = "", type: "success" | "warning" | "error" = "success") {
  toast.show = true;
  toast.title = title;
  toast.message = message;
  toast.type = type;
  window.setTimeout(() => {
    toast.show = false;
  }, 2200);
}

async function load() {
  currentUser.value = await fetchCurrentUser();
  if (currentUser.value?.roles?.length) {
    authStore.patchUser({ roles: currentUser.value.roles });
  }
  await Promise.all([officeData.ensureOfficeItems(), officeData.ensureOfficeStock()]);
}

const exportingOfficeIssuesAll = ref(false);
const exportingOfficeIssuesFiltered = ref(false);

function csvCell(v: unknown): string {
  const s = String(v ?? "");
  return `"${s.replace(/"/g, '""')}"`;
}

function nowDateStampForFile(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}_${pad(d.getHours())}${pad(d.getMinutes())}`;
}

function buildOfficeIssuesCsv(rows: OfficeIssueRecordWithNames[]): string {
  const headers = [
    "记录ID",
    "物品ID",
    "物品名称",
    "数量",
    "单价",
    "金额",
    "领用时间",
    "领用部门",
    "领用人",
    "创建时间"
  ];
  const lines = rows.map((r) =>
    [
      r.id,
      r.item_id,
      r.item_name || "",
      r.quantity,
      r.unit_price,
      r.amount,
      formatDateTime(r.issue_date),
      r.receiver_department_name?.trim() || "",
      r.created_by_name || "",
      formatDateTime(r.created_at)
    ]
      .map(csvCell)
      .join(",")
  );
  return `\uFEFF${headers.map(csvCell).join(",")}\n${lines.join("\n")}`;
}

async function downloadCsvToUserPath(content: string, fileName: string): Promise<void> {
  const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const anyWindow = window as any;
  if (typeof anyWindow.showSaveFilePicker === "function") {
    const handle = await anyWindow.showSaveFilePicker({
      suggestedName: fileName,
      types: [{ description: "CSV 文件", accept: { "text/csv": [".csv"] } }]
    });
    const writable = await handle.createWritable();
    await writable.write(blob);
    await writable.close();
    return;
  }
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(url);
}

async function exportOfficeIssuesRows(rows: OfficeIssueRecordWithNames[], modeLabel: string): Promise<void> {
  if (!rows.length) {
    showToast("暂无可导出记录", "请先查询或确认数据库中有领用数据", "warning");
    return;
  }
  const fileName = `office_issues_${modeLabel}_${nowDateStampForFile()}.csv`;
  await downloadCsvToUserPath(buildOfficeIssuesCsv(rows), fileName);
}

async function exportOfficeIssuesAll() {
  if (!isOfficeAdmin.value) return;
  exportingOfficeIssuesAll.value = true;
  try {
    const rows = await fetchIssueRecordsQuery({ all_rows: true });
    await exportOfficeIssuesRows(rows, "all");
    showToast("导出成功", `已下载 ${rows.length} 条办公领用明细（无筛选）`);
  } catch (e: unknown) {
    showToast("导出失败", formatHttpError(e) || "请稍后重试", "error");
  } finally {
    exportingOfficeIssuesAll.value = false;
  }
}

async function exportOfficeIssuesFiltered() {
  if (!isOfficeAdmin.value) return;
  exportingOfficeIssuesFiltered.value = true;
  try {
    await exportOfficeIssuesRows(queryRecords.value, "filtered");
    showToast("导出成功", `已下载当前列表 ${queryRecords.value.length} 条`);
  } catch (e: unknown) {
    showToast("导出失败", formatHttpError(e) || "请稍后重试", "error");
  } finally {
    exportingOfficeIssuesFiltered.value = false;
  }
}

async function loadRecentRecords() {
  querySearched.value = true;
  try {
    queryRecords.value = await fetchIssueRecordsQuery({ limit: 30 });
  } catch (e: any) {
    showToast("加载失败", e?.message, "error");
  }
}

async function searchRecords() {
  querySearched.value = true;
  try {
    queryRecords.value = await fetchIssueRecordsQuery({
      creator_name: queryCreatorName.value || undefined,
      department_name: queryDepartmentName.value || undefined,
      start_date: queryStartDate.value || undefined,
      end_date: queryEndDate.value || undefined,
      all_rows: true
    });
  } catch (e: any) {
    showToast("查询失败", e?.message, "error");
  }
}

onMounted(async () => {
  await load();
  await loadRecentRecords();
});
</script>

<style scoped>
.stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.form-card,
.query-card,
.notify-admin-card {
  background: rgba(255, 255, 255, 0.9);
  border-radius: 24px;
  padding: 18px;
  box-shadow: 0 16px 34px rgba(15, 23, 42, 0.08);
}

.notify-admin-card {
  border: 1px solid rgba(37, 99, 235, 0.12);
}

.notify-block-title {
  margin-top: 16px;
  font-size: 14px;
  font-weight: 700;
  color: #1e40af;
}

.notify-block-title-spaced {
  margin-top: 20px;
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

.notify-remove-btn {
  padding: 6px 12px;
  font-size: 12px;
  color: #b91c1c;
  background: #fef2f2;
}

.notify-remove-btn:disabled {
  opacity: 0.6;
}

.notify-env-hint {
  font-size: 11px;
  color: #94a3b8;
  white-space: nowrap;
}

.notify-source-pill {
  display: inline-block;
  margin-bottom: 6px;
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 700;
  background: #dbeafe;
  color: #1d4ed8;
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

.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}

.notify-add-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 10px;
  align-items: center;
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

.notify-search-btn,
.notify-add-pick-btn {
  flex-shrink: 0;
}

.notify-pending-section {
  margin-top: 16px;
  padding: 14px;
  border-radius: 16px;
  background: #f1f5f9;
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
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  background: #fff;
  border-radius: 12px;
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

.notify-submit-btn {
  width: 100%;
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

.section-title {
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}

.section-sub {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.55;
  color: #64748b;
}

.receiver-card {
  margin-top: 8px;
  border-radius: 20px;
  padding: 14px;
  background: linear-gradient(135deg, #eff6ff, #ecfeff);
}

.receiver-name {
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.receiver-meta {
  margin-top: 4px;
  font-size: 12px;
  color: #64748b;
}

.form {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 14px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field span {
  font-size: 13px;
  font-weight: 600;
  color: #334155;
}

input,
select {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid #dbe4f0;
  border-radius: 16px;
  padding: 12px 14px;
  font-size: 14px;
  background: #f8fafc;
}

.datetime-input {
  max-width: 220px;
}

.search-input {
  margin-bottom: 6px;
}

.select-input {
  font-size: 13px;
  padding: 10px 12px;
}

.suggestion-list {
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  max-height: 200px;
  overflow-y: auto;
}

.suggestion-item {
  display: block;
  width: 100%;
  text-align: left;
  border: none;
  padding: 12px 14px;
  font-size: 14px;
  background: #fff;
  color: #334155;
}

.suggestion-item:hover {
  background: #f1f5f9;
}

.row2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.add-actions {
  margin-top: 4px;
}

.secondary-btn {
  border: 2px solid #2563eb;
  border-radius: 14px;
  padding: 10px 14px;
  background: transparent;
  color: #2563eb;
  font-size: 14px;
  font-weight: 600;
}

.cart-section {
  border-radius: 16px;
  padding: 14px;
  background: #f8fafc;
}

.cart-title {
  font-size: 13px;
  font-weight: 700;
  color: #334155;
  margin-bottom: 10px;
}

.cart-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.cart-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  background: #fff;
  border-radius: 12px;
}

.ghost-btn {
  border: none;
  border-radius: 14px;
  background: #eff6ff;
  color: #1d4ed8;
  font-weight: 600;
}

.ghost-btn.small {
  padding: 6px 10px;
  font-size: 12px;
}

.primary-btn {
  border: none;
  border-radius: 18px;
  padding: 14px 16px;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  font-size: 15px;
  font-weight: 700;
}

.primary-btn.small {
  padding: 10px 14px;
  font-size: 13px;
}

.query-form {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 14px;
}

.record-export-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 12px;
}

.export-btn {
  min-height: 44px;
  padding-left: 14px;
  padding-right: 14px;
  font-size: 14px;
  font-weight: 600;
}

.secondary-btn.export-btn {
  border: 2px solid #0ea5e9;
  background: transparent;
  color: #0369a1;
}

.primary-btn.export-btn {
  background: linear-gradient(135deg, #059669, #0d9488);
  color: #fff;
}

.export-btn:disabled {
  opacity: 0.55;
}

.query-input {
  flex: 1;
  min-width: 100px;
}

.query-input.query-date {
  max-width: 140px;
  flex: 0 1 auto;
}

.records-scroll {
  max-height: 320px;
  overflow-y: auto;
  margin-top: 14px;
}

.record-card {
  border-radius: 18px;
  padding: 14px;
  background: #f8fafc;
}

.record-card + .record-card {
  margin-top: 10px;
}

.record-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.record-title {
  font-size: 15px;
  font-weight: 700;
  color: #0f172a;
}

.record-badge {
  border-radius: 999px;
  padding: 5px 8px;
  background: #dbeafe;
  color: #1d4ed8;
  font-size: 11px;
  font-weight: 700;
}

.record-sub {
  margin-top: 6px;
  font-size: 12px;
  color: #64748b;
}

.empty-state {
  margin-top: 14px;
  padding: 16px;
  background: #f8fafc;
  border-radius: 16px;
  color: #64748b;
  font-size: 13px;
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

.modal-body p {
  margin: 0 0 10px;
  font-size: 14px;
  color: #64748b;
}

.modal-list {
  margin: 12px 0;
  max-height: 200px;
  overflow-y: auto;
}

.modal-row {
  padding: 10px 12px;
  background: #f8fafc;
  border-radius: 12px;
  margin-bottom: 8px;
  font-size: 14px;
}

.modal-actions {
  display: flex;
  gap: 12px;
  margin-top: 20px;
}

.modal-actions button {
  flex: 1;
}
</style>
