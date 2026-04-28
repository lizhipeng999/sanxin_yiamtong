<template>
  <div class="stack">
    <section class="card">
      <div class="section-title">工衣领用</div>
      <div class="section-sub">
        选择规格与数量后可点「加入待选」凑齐多种再统一提交；确认弹窗会展示明细。提交后将向行政钉钉发送工作通知。男 35–48 码，女 34–45 码。
      </div>

      <div class="form">
        <label class="field">
          <span>领用日期</span>
          <input v-model="form.issue_date" type="datetime-local" class="input" />
        </label>
        <label class="field">
          <span>领用人姓名</span>
          <div class="readonly-text">{{ form.receiver_name || "—" }}</div>
        </label>
        <label class="field">
          <span>领用部门</span>
          <div class="readonly-text">{{ form.receiver_department_name || "—" }}</div>
        </label>
        <label class="field">
          <span>性别</span>
          <select v-model="form.gender" class="input">
            <option v-for="g in UNIFORM_GENDERS" :key="g.value" :value="g.value">{{ g.label }}</option>
          </select>
        </label>
        <label class="field">
          <span>码数</span>
          <select v-model.number="form.size" class="input">
            <option v-for="s in sizeOptions" :key="s" :value="s">{{ s }} 码</option>
          </select>
        </label>
        <label class="field">
          <span>规格</span>
          <select v-model="form.style" class="input">
            <option v-for="st in UNIFORM_STYLES" :key="st.value" :value="st.value">{{ st.label }}</option>
          </select>
        </label>
        <label class="field">
          <span>数量</span>
          <input v-model.number="form.quantity" type="number" min="1" class="input" />
        </label>
        <div class="add-actions">
          <button type="button" class="secondary-btn" :disabled="addLineQtyInvalid" @click="addToCart">加入待选</button>
        </div>
        <div v-if="issueCart.length" class="cart-section">
          <div class="cart-title">待选领用明细（{{ issueCart.length }} 条）</div>
          <div class="cart-list">
            <div v-for="(c, i) in issueCart" :key="i" class="cart-row">
              <span>{{ genderLabel(c.gender) }} {{ c.size }}码 {{ styleLabel(c.style) }} × {{ c.quantity }}</span>
              <button type="button" class="ghost-btn small" @click="removeFromCart(i)">移除</button>
            </div>
          </div>
        </div>
        <label class="field">
          <span>备注</span>
          <input v-model="form.note" class="input" placeholder="可选，对整批领用生效" />
        </label>
        <div class="submit-actions">
          <button type="button" class="primary-btn" :disabled="submitting || !issueCart.length" @click="openConfirmModal">
            {{ submitting ? "提交中…" : "提交领用" }}
          </button>
          <button
            type="button"
            class="secondary-btn refresh-stock-btn"
            :disabled="stockRefreshing"
            title="入库后若仍提示库存不足，可点此拉取最新库存"
            @click="refreshStock"
          >
            {{ stockRefreshing ? "刷新中…" : "刷新库存" }}
          </button>
        </div>
      </div>
    </section>

    <section class="card">
      <div class="section-title">查询领用记录</div>
      <div class="section-sub">按领用人、部门、领用日期段查询。</div>
      <div class="query-block">
        <div class="query-line query-line--people">
          <input v-model="qName" class="input query-field" placeholder="领用人姓名" aria-label="领用人姓名" />
          <input v-model="qDept" class="input query-field" placeholder="领用部门" aria-label="领用部门" />
        </div>
        <div class="query-line query-line--dates">
          <input v-model="qStart" type="date" class="input query-field" aria-label="开始日期" />
          <input v-model="qEnd" type="date" class="input query-field" aria-label="结束日期" />
          <button type="button" class="secondary-btn query-submit" @click="searchRecords">查询</button>
        </div>
      </div>
      <div v-if="isNotifyAdmin" class="record-export-actions">
        <button
          type="button"
          class="secondary-btn export-btn"
          :disabled="exportingUniformAll"
          title="无筛选条件，导出当前库中全部领用记录（数据量大时可能稍慢）"
          @click="exportUniformIssuesAll"
        >
          {{ exportingUniformAll ? "导出中…" : "下载所有工衣领用明细" }}
        </button>
        <button
          type="button"
          class="primary-btn export-btn"
          :disabled="exportingUniformFiltered"
          title="导出当前列表：未点「查询」时为最近记录；点查询后为筛选结果"
          @click="exportUniformIssuesFiltered"
        >
          {{ exportingUniformFiltered ? "导出中…" : `下载筛选后工衣明细（${records.length}）` }}
        </button>
      </div>
      <div v-if="records.length" class="records" :class="{ 'records--scroll': records.length > 5 }">
        <div v-for="r in records" :key="r.id" class="rec">
          <div class="rec-title">{{ r.receiver_name }} · {{ genderLabel(r.gender) }} {{ r.size }}码 {{ styleLabel(r.style) }} × {{ r.quantity }}</div>
          <div class="rec-meta">{{ r.receiver_department_name || "—" }} · {{ formatDt(r.issue_date) }}</div>
        </div>
      </div>
      <div v-else-if="searched" class="empty">暂无记录</div>
    </section>

    <section v-if="isNotifyAdmin" class="card notify-card">
      <div class="section-title">工衣领用钉钉通知人</div>
      <div class="section-sub notify-sub">
        仅行政管理员与系统管理员可见。以下人员会收到工衣领用工作通知（含环境变量
        <span class="mono-inline">DINGTALK_UNIFORM_DEFAULT_NOTIFY_USERID</span>
        或兼容项
        <span class="mono-inline">DINGTALK_UNIFORM_ISSUE_NOTIFY_USERID</span>
        与管理员追加名单）。「环境配置」需在服务器 .env 修改并重启；「管理员追加」可在列表中删除。
      </div>

      <div v-if="notifyLoading" class="empty">加载通知名单…</div>
      <div v-else-if="notifyError" class="notify-error-block">
        <p><strong>无法加载通知人</strong></p>
        <p class="notify-error-detail">{{ notifyError }}</p>
        <button type="button" class="secondary-btn" @click="loadUniformNotifyRecipients">重试</button>
      </div>
      <template v-else>
        <div v-if="!notifyRecipients.length" class="empty notify-hint">
          暂无通知对象。请在 .env 配置 DINGTALK_UNIFORM_ISSUE_NOTIFY_USERID，或使用下方追加。
        </div>
        <div v-else class="notify-list">
          <div v-for="r in notifyRecipients" :key="r.ding_userid" class="notify-row">
            <div class="notify-row-main">
              <span class="notify-pill">{{ notifySourceLabel(r.source) }}</span>
              <div class="notify-ding mono">{{ r.ding_userid }}</div>
              <div class="notify-meta-line">
                {{ r.name || "—" }} · {{ r.department_name || "—" }} · {{ r.position || "—" }}
              </div>
            </div>
            <div class="notify-row-actions">
              <button
                v-if="r.source === 'database'"
                type="button"
                class="ghost-btn small"
                :disabled="notifyDeletingDing === r.ding_userid"
                @click="removeNotifyRecipient(r)"
              >
                {{ notifyDeletingDing === r.ding_userid ? "删除中…" : "删除" }}
              </button>
              <span v-else class="notify-env-hint">环境配置</span>
            </div>
          </div>
        </div>

        <div class="notify-add-title">追加通知人</div>
        <div class="notify-add-row">
          <input
            v-model="notifyDingInput"
            type="text"
            class="input notify-ding-input"
            placeholder="输入 ding_userid 检索"
            autocomplete="off"
          />
          <button type="button" class="secondary-btn" :disabled="notifyLookupLoading" @click="runNotifyLookup">
            {{ notifyLookupLoading ? "检索中…" : "检索" }}
          </button>
          <button
            type="button"
            class="secondary-btn"
            :disabled="notifyLookupLoading || !notifyDingInput.trim()"
            @click="runNotifyLookupToPending"
          >
            加入待选
          </button>
        </div>

        <div v-if="notifyPendingCart.length" class="notify-pending">
          <div class="cart-title">待选通知人（{{ notifyPendingCart.length }}）</div>
          <div v-for="(p, idx) in notifyPendingCart" :key="p.ding_userid" class="notify-pending-row">
            <div>
              <div class="mono notify-pending-ding">{{ p.ding_userid }}</div>
              <div class="notify-pending-meta">{{ p.name || "—" }} · {{ p.department_name || "—" }}</div>
            </div>
            <button type="button" class="ghost-btn small" @click="notifyPendingCart.splice(idx, 1)">移除</button>
          </div>
          <button type="button" class="primary-btn notify-submit" :disabled="notifySubmitting" @click="submitNotifyPending">
            {{ notifySubmitting ? "提交中…" : "提交至通知名单" }}
          </button>
        </div>
      </template>
    </section>
  </div>

  <teleport to="body">
    <div v-if="shortageModal.show" class="modal-bg" @click.self="shortageModal.show = false">
      <div class="modal">
        <div class="modal-title">{{ shortageModal.title }}</div>
        <p class="modal-hint">{{ shortageModal.message }}</p>
        <button type="button" class="primary-btn modal-ok" @click="shortageModal.show = false">我知道了</button>
      </div>
    </div>
  </teleport>

  <DetailConfirmDialog
    v-model="confirmModal.show"
    title="确认提交领用"
    lead="请核对领用人信息与明细，确认后提交并通知行政："
    :meta-items="issueConfirmMetaItems"
    :detail-lines="issueConfirmDetailLines"
    :submitting="submitting"
    confirm-text="确认提交"
    @confirm="doSubmit"
  />

  <BaseToast :show="toast.show" :title="toast.title" :message="toast.message" :type="toast.type" />
</template>

<script setup lang="ts">
import { computed, onActivated, onMounted, reactive, ref, watch } from "vue";
import { storeToRefs } from "pinia";
import BaseToast from "../../components/BaseToast.vue";
import DetailConfirmDialog from "../../components/DetailConfirmDialog.vue";
import {
  addUniformIssueNotifyRecipients,
  createUniformIssuesBatch,
  deleteUniformIssueNotifyRecipient,
  fetchUniformIssueNotifyRecipients,
  fetchUniformIssuesQuery,
  lookupUniformIssueNotifyRecipient,
  type UniformIssueNotifyRecipient,
  type UniformIssueOut
} from "../../api/uniform";
import { fetchCurrentUser } from "../../api/user";
import { useAuthStore } from "../../stores/auth";
import { useUniformDataStore } from "../../stores/uniformData";
import { formatDateTime, formatHttpError, nowLocalInputValue } from "../../utils/format";
import { isOfficeModuleAdmin } from "../../utils/officeAccess";
import {
  formatUniformSkuLine,
  genderLabel,
  sizesForGender,
  styleLabel,
  UNIFORM_GENDERS,
  UNIFORM_STYLES
} from "../../utils/uniformOptions";

const form = reactive({
  issue_date: nowLocalInputValue(),
  receiver_name: "",
  receiver_department_name: "",
  gender: "male" as string,
  size: 42,
  style: "short" as string,
  quantity: 1,
  note: ""
});

const sizeOptions = computed(() => sizesForGender(form.gender));

watch(
  () => form.gender,
  () => {
    const opts = sizesForGender(form.gender);
    if (!opts.includes(form.size)) {
      form.size = opts[Math.floor(opts.length / 2)];
    }
  },
  { immediate: true }
);

const authStore = useAuthStore();
authStore.loadFromStorage();

const isNotifyAdmin = computed(() => isOfficeModuleAdmin(authStore.user?.roles));

const notifyRecipients = ref<UniformIssueNotifyRecipient[]>([]);
const notifyLoading = ref(false);
const notifyError = ref("");
const notifyDingInput = ref("");
const notifyLookupLoading = ref(false);
const notifySubmitting = ref(false);
const notifyDeletingDing = ref<string | null>(null);
const notifyPendingCart = ref<UniformIssueNotifyRecipient[]>([]);

function notifySourceLabel(source: string) {
  return source === "env" ? "环境配置" : "管理员追加";
}

async function loadUniformNotifyRecipients() {
  if (!isNotifyAdmin.value) return;
  notifyLoading.value = true;
  notifyError.value = "";
  try {
    notifyRecipients.value = await fetchUniformIssueNotifyRecipients();
  } catch (e: unknown) {
    notifyError.value = formatHttpError(e);
    notifyRecipients.value = [];
  } finally {
    notifyLoading.value = false;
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
    const d = await lookupUniformIssueNotifyRecipient(q);
    showToast("已找到", d.name || d.ding_userid, "success");
  } catch (e: unknown) {
    showToast("检索失败", formatHttpError(e), "error");
  } finally {
    notifyLookupLoading.value = false;
  }
}

async function runNotifyLookupToPending() {
  const q = notifyDingInput.value.trim();
  if (!q) {
    showToast("请输入 ding_userid", "", "warning");
    return;
  }
  notifyLookupLoading.value = true;
  try {
    const d = await lookupUniformIssueNotifyRecipient(q);
    const row: UniformIssueNotifyRecipient = {
      ding_userid: d.ding_userid,
      name: d.name,
      department_name: d.department_name,
      position: d.position,
      source: "database"
    };
    if (notifyPendingCart.value.some((x) => x.ding_userid === row.ding_userid)) {
      showToast("已在待选", "", "warning");
      return;
    }
    if (notifyRecipients.value.some((x) => x.ding_userid === row.ding_userid)) {
      showToast("已在当前名单", "", "warning");
      return;
    }
    notifyPendingCart.value.push(row);
    showToast("已加入待选", row.name || row.ding_userid, "success");
  } catch (e: unknown) {
    showToast("检索失败", formatHttpError(e), "error");
  } finally {
    notifyLookupLoading.value = false;
  }
}

async function submitNotifyPending() {
  if (!notifyPendingCart.value.length) return;
  notifySubmitting.value = true;
  try {
    await addUniformIssueNotifyRecipients(notifyPendingCart.value.map((p) => p.ding_userid));
    showToast("已更新通知名单", "");
    notifyPendingCart.value = [];
    await loadUniformNotifyRecipients();
  } catch (e: unknown) {
    showToast("提交失败", formatHttpError(e), "error");
  } finally {
    notifySubmitting.value = false;
  }
}

async function removeNotifyRecipient(r: UniformIssueNotifyRecipient) {
  if (r.source !== "database") return;
  if (!confirm("从追加名单中删除该通知人？")) return;
  notifyDeletingDing.value = r.ding_userid;
  try {
    await deleteUniformIssueNotifyRecipient(r.ding_userid);
    await loadUniformNotifyRecipients();
  } catch (e: unknown) {
    showToast("删除失败", formatHttpError(e), "error");
  } finally {
    notifyDeletingDing.value = null;
  }
}

const uniformDataStore = useUniformDataStore();
const { uniformStock } = storeToRefs(uniformDataStore);
const stockList = computed(() => uniformStock.value ?? []);
const stockRefreshing = ref(false);
const shortageModal = reactive({
  show: false,
  title: "无法领取",
  message: "无法领取，库存不足，请联系行政管理员。"
});

const confirmModal = reactive({ show: false });

type IssueCartLine = { gender: string; size: number; style: string; quantity: number };
const issueCart = ref<IssueCartLine[]>([]);

const stockByKey = computed(() => {
  const m = new Map<string, number>();
  for (const r of stockList.value) {
    m.set(`${r.gender}-${r.size}-${r.style}`, r.current_stock);
  }
  return m;
});

function currentSkuStock(): number {
  return stockByKey.value.get(`${form.gender}-${form.size}-${form.style}`) ?? 0;
}

function cartQtyForSku(gender: string, size: number, style: string): number {
  const key = `${gender}-${size}-${style}`;
  let n = 0;
  for (const c of issueCart.value) {
    if (`${c.gender}-${c.size}-${c.style}` === key) n += c.quantity;
  }
  return n;
}

/** 与工衣批量出库「加入待出」一致：不因库存禁用，点击后再校验并弹窗 */
const addLineQtyInvalid = computed(() => Number(form.quantity) < 1);

const issueConfirmMetaItems = computed(() => {
  const v = form.issue_date?.trim();
  const timeLabel = v ? formatDateTime(v) : "—";
  const items = [
    { label: "领用人", value: form.receiver_name.trim() || "—" },
    { label: "部门", value: form.receiver_department_name.trim() || "—" },
    { label: "领用时间", value: timeLabel }
  ];
  if (form.note.trim()) items.push({ label: "备注", value: form.note.trim() });
  return items;
});

const issueConfirmDetailLines = computed(() => issueCart.value.map((c) => formatUniformSkuLine(c)));

function openShortageModal(message?: string) {
  shortageModal.message = message?.trim() || "无法领取，库存不足，请联系行政管理员。";
  shortageModal.title = "无法领取";
  shortageModal.show = true;
}

async function loadStock() {
  try {
    await uniformDataStore.ensureUniformStock();
  } catch {
    /* ignore */
  }
}

async function refreshStock() {
  stockRefreshing.value = true;
  try {
    await uniformDataStore.refreshUniformStock();
    showToast("库存已更新", "已拉取最新在库数量", "success");
  } catch {
    showToast("刷新失败", "请检查网络后重试", "error");
  } finally {
    stockRefreshing.value = false;
  }
}

const submitting = ref(false);
const records = ref<UniformIssueOut[]>([]);
const searched = ref(false);
const qName = ref("");
const qDept = ref("");
const qStart = ref("");
const qEnd = ref("");

const exportingUniformAll = ref(false);
const exportingUniformFiltered = ref(false);

function csvCell(v: unknown): string {
  const s = String(v ?? "");
  return `"${s.replace(/"/g, '""')}"`;
}

function nowDateStampForFile(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}_${pad(d.getHours())}${pad(d.getMinutes())}`;
}

function buildUniformIssuesCsv(rows: UniformIssueOut[]): string {
  const headers = [
    "记录ID",
    "领用时间",
    "领用人",
    "领用部门",
    "性别",
    "码数",
    "规格",
    "数量",
    "登记人",
    "备注",
    "创建时间"
  ];
  const lines = rows.map((r) =>
    [
      r.id,
      formatDt(r.issue_date),
      r.receiver_name || "",
      r.receiver_department_name || "",
      genderLabel(r.gender),
      r.size,
      styleLabel(r.style),
      r.quantity,
      r.created_by_name || "",
      r.note || "",
      formatDt(r.created_at)
    ]
      .map(csvCell)
      .join(",")
  );
  return `\uFEFF${headers.map(csvCell).join(",")}\n${lines.join("\n")}`;
}

async function downloadCsvToUserPath(content: string, fileName: string): Promise<void> {
  const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
  // 与「所有工单概览」导出一致：优先系统另存为对话框（Chromium）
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

async function exportUniformIssuesRows(rows: UniformIssueOut[], modeLabel: string): Promise<void> {
  if (!rows.length) {
    showToast("暂无可导出记录", "请先查询或确认数据库中有领用数据", "warning");
    return;
  }
  const fileName = `uniform_issues_${modeLabel}_${nowDateStampForFile()}.csv`;
  const csv = buildUniformIssuesCsv(rows);
  await downloadCsvToUserPath(csv, fileName);
}

async function exportUniformIssuesAll() {
  if (!isNotifyAdmin.value) return;
  exportingUniformAll.value = true;
  try {
    const rows = await fetchUniformIssuesQuery({ all_rows: true });
    await exportUniformIssuesRows(rows, "all");
    showToast("导出成功", `已下载 ${rows.length} 条工衣领用明细（无筛选）`);
  } catch (e: unknown) {
    const msg = e instanceof Error ? e.message : String(e || "");
    showToast("导出失败", formatHttpError(e) || msg || "请稍后重试", "error");
  } finally {
    exportingUniformAll.value = false;
  }
}

async function exportUniformIssuesFiltered() {
  if (!isNotifyAdmin.value) return;
  exportingUniformFiltered.value = true;
  try {
    await exportUniformIssuesRows(records.value, "filtered");
    showToast("导出成功", `已下载当前列表 ${records.value.length} 条`);
  } catch (e: unknown) {
    const msg = e instanceof Error ? e.message : String(e || "");
    showToast("导出失败", formatHttpError(e) || msg || "请稍后重试", "error");
  } finally {
    exportingUniformFiltered.value = false;
  }
}

const toast = reactive({
  show: false,
  title: "",
  message: "",
  type: "success" as "success" | "warning" | "error"
});

function showToast(title: string, message = "", type: "success" | "warning" | "error" = "success") {
  toast.show = true;
  toast.title = title;
  toast.message = message;
  toast.type = type;
  window.setTimeout(() => {
    toast.show = false;
  }, 2400);
}

function formatDt(iso: string) {
  return formatDateTime(iso);
}

const isFirstUniformIssueActivation = ref(true);

onMounted(async () => {
  try {
    const u = await fetchCurrentUser();
    authStore.patchUser({ roles: u.roles ?? [] });
    if (!form.receiver_name) form.receiver_name = u.name || "";
    if (!form.receiver_department_name) {
      form.receiver_department_name = u.department_full_name || u.department_name || "";
    }
    if (isOfficeModuleAdmin(u.roles)) {
      void loadUniformNotifyRecipients();
    }
  } catch {
    /* ignore */
  }
  await loadStock();
  await loadRecent();
});

onActivated(() => {
  if (isFirstUniformIssueActivation.value) {
    isFirstUniformIssueActivation.value = false;
    return;
  }
  void loadStock();
  if (isNotifyAdmin.value) {
    void loadUniformNotifyRecipients();
  }
});

async function loadRecent() {
  searched.value = true;
  records.value = await fetchUniformIssuesQuery({ limit: 30 });
}

async function searchRecords() {
  searched.value = true;
  records.value = await fetchUniformIssuesQuery({
    receiver_name: qName.value || undefined,
    department_name: qDept.value || undefined,
    start_date: qStart.value || undefined,
    end_date: qEnd.value || undefined,
    all_rows: true
  });
}

function addToCart() {
  const qty = Number(form.quantity);
  if (qty < 1) {
    showToast("数量须≥1", "", "warning");
    return;
  }
  const avail = currentSkuStock();
  const inCart = cartQtyForSku(form.gender, form.size, form.style);
  if (inCart + qty > avail) {
    openShortageModal("无法领取，库存不足，请联系行政管理员。");
    return;
  }
  const existing = issueCart.value.find(
    (c) => c.gender === form.gender && c.size === form.size && c.style === form.style
  );
  if (existing) existing.quantity += qty;
  else issueCart.value.push({ gender: form.gender, size: form.size, style: form.style, quantity: qty });
  form.quantity = 1;
}

function removeFromCart(idx: number) {
  issueCart.value.splice(idx, 1);
}

function openConfirmModal() {
  if (!form.receiver_name.trim()) {
    showToast("请填写领用人", "", "warning");
    return;
  }
  if (!issueCart.value.length) {
    showToast("请先加入待选", "至少添加一条领用明细后再提交", "warning");
    return;
  }
  confirmModal.show = true;
}

async function doSubmit() {
  if (!form.receiver_name.trim() || !issueCart.value.length) {
    confirmModal.show = false;
    return;
  }
  submitting.value = true;
  try {
    await createUniformIssuesBatch({
      issue_date: form.issue_date,
      receiver_name: form.receiver_name.trim(),
      receiver_department_name: form.receiver_department_name.trim() || undefined,
      note: form.note.trim() || undefined,
      lines: issueCart.value.map((c) => ({
        gender: c.gender,
        size: c.size,
        style: c.style,
        quantity: c.quantity
      }))
    });
    confirmModal.show = false;
    showToast("领用已登记", "已通知行政钉钉联系人");
    issueCart.value = [];
    form.issue_date = nowLocalInputValue();
    form.quantity = 1;
    form.note = "";
    await loadStock();
    await loadRecent();
  } catch (e: unknown) {
    const msg = formatHttpError(e);
    if (msg.includes("库存不足") || msg.includes("无法领取")) {
      openShortageModal(msg);
    } else {
      showToast("提交失败", msg, "error");
    }
  } finally {
    submitting.value = false;
  }
}
</script>

<style scoped>
.stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.card {
  background: rgba(255, 255, 255, 0.92);
  border-radius: 24px;
  padding: 18px;
  box-shadow: 0 16px 34px rgba(15, 23, 42, 0.08);
}

.section-title {
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}

.section-sub {
  margin-top: 4px;
  font-size: 12px;
  color: #64748b;
  line-height: 1.55;
  margin-bottom: 14px;
}

.form {
  display: flex;
  flex-direction: column;
  gap: 12px;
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

.input {
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 10px 12px;
  font-size: 14px;
}

.readonly-text {
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 10px 12px;
  font-size: 14px;
  color: #0f172a;
  background: #f8fafc;
}

.query-block {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 10px;
}

.query-line {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: stretch;
}

.query-line--people .query-field {
  flex: 1 1 calc(50% - 5px);
  min-width: 0;
  box-sizing: border-box;
}

.query-line--dates .query-field {
  flex: 1 1 140px;
  min-width: 132px;
  box-sizing: border-box;
}

.query-submit {
  flex: 0 0 auto;
  align-self: stretch;
  padding-left: 18px;
  padding-right: 18px;
}

@media (max-width: 420px) {
  .query-line--people {
    flex-direction: column;
  }

  .query-line--people .query-field {
    flex: 1 1 auto;
    width: 100%;
    min-height: 44px;
  }

  .query-line--dates .query-field {
    flex: 1 1 100%;
    min-width: 0;
    min-height: 44px;
  }

  .query-submit {
    flex: 1 1 100%;
    width: 100%;
  }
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

.submit-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: stretch;
  gap: 10px;
  margin-top: 6px;
}

.submit-actions .primary-btn {
  flex: 1 1 160px;
  min-width: 0;
  margin-top: 0;
}

.refresh-stock-btn {
  flex: 0 0 auto;
  align-self: stretch;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  white-space: nowrap;
}

.primary-btn {
  border: none;
  border-radius: 16px;
  padding: 12px;
  background: linear-gradient(135deg, #0891b2, #2563eb);
  color: #fff;
  font-size: 15px;
  font-weight: 700;
}

.primary-btn:disabled {
  opacity: 0.6;
}

.secondary-btn {
  border: none;
  border-radius: 14px;
  padding: 10px 14px;
  background: #e0f2fe;
  color: #0369a1;
  font-weight: 600;
  font-size: 13px;
}

.secondary-btn:disabled {
  opacity: 0.55;
}

.records {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

/* 超过 5 条时固定可视高度约 5 条，其余纵向滚动 */
.records--scroll {
  max-height: min(26rem, 55vh);
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  scrollbar-gutter: stable;
  padding-right: 2px;
}

.rec {
  padding: 12px;
  border-radius: 14px;
  background: #f8fafc;
}

.rec-title {
  font-size: 14px;
  font-weight: 600;
  color: #0f172a;
}

.rec-meta {
  margin-top: 4px;
  font-size: 12px;
  color: #64748b;
}

.empty {
  margin-top: 12px;
  text-align: center;
  color: #64748b;
  font-size: 13px;
}

.modal-bg {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  z-index: 120;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
}

.modal {
  width: 100%;
  max-width: 360px;
  background: #fff;
  border-radius: 20px;
  padding: 18px;
}

.modal-title {
  font-size: 17px;
  font-weight: 700;
  color: #0f172a;
}

.modal-hint {
  margin: 12px 0 16px;
  font-size: 14px;
  color: #475569;
  line-height: 1.55;
}

.modal-ok {
  width: 100%;
  margin-top: 0;
}

.add-actions {
  margin-top: -4px;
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
  gap: 10px;
  padding: 10px 12px;
  background: #fff;
  border-radius: 12px;
  font-size: 14px;
  color: #0f172a;
}

.ghost-btn {
  flex-shrink: 0;
  border: none;
  border-radius: 12px;
  background: #e0f2fe;
  color: #0369a1;
  font-weight: 600;
  cursor: pointer;
}

.ghost-btn.small {
  padding: 6px 10px;
  font-size: 12px;
}

.notify-card {
  border: 1px solid rgba(8, 145, 178, 0.2);
}

.notify-sub {
  font-size: 12px;
  line-height: 1.6;
}

.mono-inline {
  font-family: ui-monospace, monospace;
  font-size: 11px;
  word-break: break-all;
}

.notify-error-block {
  margin-top: 10px;
  padding: 12px;
  border-radius: 14px;
  background: #fef2f2;
  color: #991b1b;
  font-size: 13px;
}

.notify-error-detail {
  margin: 8px 0;
  font-size: 12px;
  opacity: 0.9;
}

.notify-hint {
  text-align: left;
}

.notify-list {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.notify-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
  padding: 12px;
  border-radius: 14px;
  background: #f0f9ff;
}

.notify-row-main {
  min-width: 0;
  flex: 1;
}

.notify-pill {
  display: inline-block;
  font-size: 11px;
  font-weight: 700;
  padding: 3px 8px;
  border-radius: 8px;
  background: #e0f2fe;
  color: #0369a1;
}

.notify-ding {
  margin-top: 6px;
  font-size: 13px;
  font-weight: 600;
  color: #0f172a;
  word-break: break-all;
}

.notify-meta-line {
  margin-top: 4px;
  font-size: 12px;
  color: #64748b;
}

.notify-row-actions {
  flex-shrink: 0;
}

.notify-env-hint {
  font-size: 12px;
  color: #94a3b8;
}

.notify-add-title {
  margin-top: 18px;
  font-size: 14px;
  font-weight: 700;
  color: #0f172a;
}

.notify-add-row {
  margin-top: 10px;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: stretch;
}

.notify-ding-input {
  flex: 1 1 160px;
  min-width: 0;
}

.notify-pending {
  margin-top: 14px;
  padding: 14px;
  border-radius: 16px;
  background: #f8fafc;
}

.notify-pending-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  margin-bottom: 8px;
  background: #fff;
  border-radius: 12px;
}

.notify-pending-ding {
  font-size: 13px;
  font-weight: 600;
  color: #0f172a;
}

.notify-pending-meta {
  margin-top: 4px;
  font-size: 12px;
  color: #64748b;
}

.notify-submit {
  width: 100%;
  margin-top: 8px;
}

.mono {
  font-family: ui-monospace, monospace;
}

</style>
