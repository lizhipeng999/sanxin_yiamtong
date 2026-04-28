<template>
  <div class="stack">
    <section class="card">
      <div class="section-title">批量出库</div>
      <div class="section-sub">仅下拉选择，出库前会校验库存。男 35–48 码，女 34–45 码。</div>

      <label class="field">
        <span>出库时间</span>
        <input v-model="outboundDate" type="datetime-local" class="input" />
      </label>
      <label class="field">
        <span>备注</span>
        <input v-model="note" class="input" placeholder="可选" />
      </label>

      <div class="picker">
        <select v-model="pickGender" class="input">
          <option v-for="g in UNIFORM_GENDERS" :key="g.value" :value="g.value">{{ g.label }}</option>
        </select>
        <select v-model.number="pickSize" class="input">
          <option v-for="s in pickSizes" :key="s" :value="s">{{ s }} 码</option>
        </select>
        <select v-model="pickStyle" class="input">
          <option v-for="st in UNIFORM_STYLES" :key="st.value" :value="st.value">{{ st.label }}</option>
        </select>
        <input v-model.number="pickQty" type="number" min="1" class="input narrow" />
        <button type="button" class="secondary-btn" @click="addLine">加入待出</button>
      </div>

      <div v-if="cart.length" class="cart">
        <div class="cart-title">待出库（{{ cart.length }} 种）</div>
        <div v-for="(c, i) in cart" :key="`${c.gender}-${c.size}-${c.style}`" class="cart-row">
          <span>{{ genderLabel(c.gender) }} {{ c.size }}码 {{ styleLabel(c.style) }} × {{ c.quantity }}</span>
          <button type="button" class="ghost" @click="cart.splice(i, 1)">移除</button>
        </div>
      </div>

      <div class="submit-actions">
        <button type="button" class="primary-btn" :disabled="submitting || !cart.length" @click="openManualSubmitConfirm">
          {{ submitting ? "提交中…" : "提交批量出库" }}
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
    </section>

    <section class="card">
      <div class="section-title">最近出库单</div>
      <div class="section-sub">按操作人姓名（模糊）、出库日期段查询；记录较多时列表区域内滚动查看。</div>
      <div class="batch-query-block">
        <div class="batch-query-line batch-query-line--name">
          <input
            v-model="batchCreatorName"
            class="input query-field"
            placeholder="操作人姓名"
            aria-label="操作人姓名"
            @keydown.enter.prevent="searchBatches"
          />
        </div>
        <div class="batch-query-line batch-query-line--dates">
          <input v-model="batchStart" type="date" class="input query-field" aria-label="开始日期" />
          <input v-model="batchEnd" type="date" class="input query-field" aria-label="结束日期" />
          <button type="button" class="secondary-btn query-submit" @click="searchBatches">查询</button>
          <button type="button" class="secondary-btn query-submit query-submit--ghost" @click="resetBatchQuery">重置</button>
        </div>
      </div>
      <div v-if="batchListLoading" class="batch-list-hint">加载中…</div>
      <div v-else-if="batches.length" class="batches-scroll">
        <div class="batches">
          <div v-for="b in batches" :key="b.id" class="batch">
            <div class="batch-head">{{ b.created_by_name || "—" }} · {{ formatDt(b.outbound_date) }}</div>
            <div v-if="b.note?.trim()" class="batch-note">备注：{{ b.note.trim() }}</div>
            <div v-for="(ln, i) in b.lines" :key="i" class="batch-line">
              {{ genderLabel(ln.gender) }} {{ ln.size }}码 {{ styleLabel(ln.style) }} × {{ ln.quantity }}
            </div>
          </div>
        </div>
      </div>
      <div v-else-if="batchQueryAttempted" class="batch-list-empty">暂无出库记录</div>
    </section>

    <section class="card">
      <div class="section-title">Excel 批量出库</div>
      <div class="section-sub">
        须下载模板填写：表头四列为性别、码数、规格、数量，不得增删列或夹杂其它符号；上传后将校验格式与当前库存，任一项不通过则整单不会出库，请按提示修改后重新上传。
      </div>
      <div class="excel-row">
        <button type="button" class="secondary-btn" @click="downloadBatchTemplate">下载模板</button>
        <label class="file-label">
          <input type="file" accept=".xlsx" @change="onExcel" />
          <span class="secondary-btn">{{ excelBusy ? "解析中…" : "选择 Excel" }}</span>
        </label>
        <button type="button" class="secondary-btn" :disabled="stockExporting" @click="exportStockExcel">
          {{ stockExporting ? "导出中…" : "下载库存总表" }}
        </button>
      </div>
    </section>

    <section class="card import-excel-records-card">
      <div class="section-title">Excel 出库导入记录</div>
      <div class="section-sub">
        查询历史上传并成功出库的工衣 Excel：可按「操作人」「明细关键词」（模糊，匹配摘要中如码数、男/女工衣、短袖/长袖）、「导入时间段」筛选；可下载当时系统生成的备份表。
      </div>
      <div class="uni-import-query-block">
        <div class="uni-import-query-line uni-import-query-line--names">
          <input
            v-model="excelImportQueryDetail"
            class="input uni-import-field"
            placeholder="明细关键词（模糊）"
            aria-label="明细关键词"
            @keydown.enter.prevent="searchExcelImportRecords"
          />
          <input
            v-model="excelImportQueryAdmin"
            class="input uni-import-field"
            placeholder="操作人姓名"
            aria-label="操作人姓名"
            @keydown.enter.prevent="searchExcelImportRecords"
          />
        </div>
        <div class="uni-import-query-line uni-import-query-line--dates">
          <input v-model="excelImportQueryStart" type="date" class="input uni-import-field" aria-label="开始日期" />
          <input v-model="excelImportQueryEnd" type="date" class="input uni-import-field" aria-label="结束日期" />
          <button type="button" class="secondary-btn uni-import-btn" @click="searchExcelImportRecords">查询</button>
          <button type="button" class="secondary-btn uni-import-btn uni-import-btn--reset" @click="resetExcelImportQuery">
            重置
          </button>
        </div>
      </div>
      <div v-if="excelImportListLoading" class="batch-list-hint">加载中…</div>
      <div v-else-if="excelImportRecords.length" class="uni-import-records-scroll">
        <div v-for="r in excelImportRecords" :key="r.id" class="uni-import-record-row">
          <div class="uni-import-record-info">
            <span class="uni-import-record-admin">{{ r.created_by_name || "—" }}</span>
            <span class="uni-import-record-time">{{ formatExcelImportTime(r.created_at) }}</span>
            <span class="uni-import-record-stat">明细 {{ r.success_count }} 行</span>
            <span v-if="r.items_summary?.trim()" class="uni-import-record-summary" :title="r.items_summary">{{ r.items_summary }}</span>
            <span v-else class="uni-import-record-summary uni-import-record-summary--muted">（无摘要）</span>
          </div>
          <button type="button" class="ghost" @click="downloadExcelImportBackup(r.id)">下载备份</button>
        </div>
      </div>
      <div v-else-if="excelImportSearched" class="batch-list-empty">暂无导入记录</div>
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
    v-model="manualConfirmShow"
    title="确认批量出库"
    lead="请核对出库时间与明细，确认后将扣减库存："
    :meta-items="batchManualMetaItems"
    :detail-lines="batchManualDetailLines"
    :submitting="submitting"
    confirm-text="确认出库"
    @confirm="performBatchSubmit"
  />

  <DetailConfirmDialog
    v-model="excelConfirm.show"
    title="确认 Excel 出库"
    lead="请核对解析出的明细与出库时间，确认后将按明细扣减库存："
    :meta-items="excelBatchMetaItems"
    :detail-lines="excelConfirmDetailLines"
    :submitting="excelSubmitting"
    confirm-text="确认出库"
    @confirm="commitExcel"
  />

  <BaseToast :show="toast.show" :title="toast.title" :message="toast.message" :type="toast.type" />
</template>

<script setup lang="ts">
import { computed, onActivated, onMounted, reactive, ref, watch } from "vue";
import { storeToRefs } from "pinia";
import BaseToast from "../../components/BaseToast.vue";
import DetailConfirmDialog from "../../components/DetailConfirmDialog.vue";
import {
  commitUniformBatchExcel,
  createUniformBatchOutbound,
  downloadUniformBatchExcelImportBackup,
  downloadUniformBatchTemplate,
  downloadUniformStockExcel,
  fetchUniformBatchExcelImportRecords,
  fetchUniformBatchOutbounds,
  previewUniformBatchExcel,
  type UniformBatchExcelImportRecord,
  type UniformBatchOutboundOut
} from "../../api/uniform";
import { useUniformDataStore } from "../../stores/uniformData";
import { formatDateTime, formatHttpError, nowLocalInputValue } from "../../utils/format";
import {
  detailLineFromUniformPreviewRow,
  formatUniformSkuLine,
  genderLabel,
  sizesForGender,
  styleLabel,
  UNIFORM_GENDERS,
  UNIFORM_STYLES
} from "../../utils/uniformOptions";

const outboundDate = ref(nowLocalInputValue());
const note = ref("");
const pickGender = ref("male");
const pickSize = ref(42);
const pickStyle = ref("short");
const pickQty = ref(1);
const cart = ref<{ gender: string; size: number; style: string; quantity: number }[]>([]);
const submitting = ref(false);
const batches = ref<UniformBatchOutboundOut[]>([]);
const batchCreatorName = ref("");
const batchStart = ref("");
const batchEnd = ref("");
const batchListLoading = ref(false);
const batchQueryAttempted = ref(false);
const excelBusy = ref(false);
const stockExporting = ref(false);
const BATCH_QUERY_LIMIT = 300;

const excelImportRecords = ref<UniformBatchExcelImportRecord[]>([]);
const excelImportQueryDetail = ref("");
const excelImportQueryAdmin = ref("");
const excelImportQueryStart = ref("");
const excelImportQueryEnd = ref("");
const excelImportSearched = ref(false);
const excelImportListLoading = ref(false);

const pickSizes = computed(() => sizesForGender(pickGender.value));

watch(pickGender, () => {
  const o = sizesForGender(pickGender.value);
  if (!o.includes(pickSize.value)) pickSize.value = o[Math.floor(o.length / 2)];
});

const manualConfirmShow = ref(false);
const excelConfirm = reactive({ show: false, lines: [] as Record<string, unknown>[] });
const excelSubmitting = ref(false);
const uniformDataStore = useUniformDataStore();
const { uniformStock } = storeToRefs(uniformDataStore);
const stockList = computed(() => uniformStock.value ?? []);
const stockRefreshing = ref(false);
const shortageModal = reactive({
  show: false,
  title: "无法出库",
  message: "无法出库，库存不足，请联系行政人员。"
});

const stockByKey = computed(() => {
  const m = new Map<string, number>();
  for (const r of stockList.value) {
    m.set(`${r.gender}-${r.size}-${r.style}`, r.current_stock);
  }
  return m;
});

const batchManualMetaItems = computed(() => {
  const items = [{ label: "出库时间", value: formatDateTime(outboundDate.value) }];
  if (note.value.trim()) items.push({ label: "备注", value: note.value.trim() });
  return items;
});

const batchManualDetailLines = computed(() => cart.value.map((c) => formatUniformSkuLine(c)));

const excelBatchMetaItems = computed(() => [{ label: "出库时间", value: formatDateTime(outboundDate.value) }]);

const excelConfirmDetailLines = computed(() => excelConfirm.lines.map((row) => detailLineFromUniformPreviewRow(row)));

function skuKey(gender: string, size: number, style: string): string {
  return `${gender}-${size}-${style}`;
}

function openOutboundShortage(message?: string) {
  shortageModal.title = "无法出库";
  shortageModal.message = message?.trim() || "无法出库，库存不足，请联系行政人员。";
  shortageModal.show = true;
}

function qtyInCart(key: string): number {
  return cart.value.filter((c) => skuKey(c.gender, c.size, c.style) === key).reduce((s, c) => s + c.quantity, 0);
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

function formatExcelImportTime(iso?: string | null): string {
  if (!iso) return "—";
  return iso.replace("T", " ").slice(0, 19);
}

async function searchExcelImportRecords() {
  excelImportListLoading.value = true;
  excelImportSearched.value = true;
  try {
    excelImportRecords.value = await fetchUniformBatchExcelImportRecords({
      detail_keyword: excelImportQueryDetail.value.trim() || undefined,
      admin_name: excelImportQueryAdmin.value.trim() || undefined,
      start_date: excelImportQueryStart.value || undefined,
      end_date: excelImportQueryEnd.value || undefined,
      limit: 500
    });
  } catch (e: unknown) {
    showToast("加载失败", formatHttpError(e), "error");
    excelImportRecords.value = [];
  } finally {
    excelImportListLoading.value = false;
  }
}

async function downloadExcelImportBackup(recordId: number) {
  try {
    await downloadUniformBatchExcelImportBackup(recordId);
    showToast("备份已下载");
  } catch (e: unknown) {
    showToast("下载失败", formatHttpError(e), "error");
  }
}

function resetExcelImportQuery() {
  excelImportQueryDetail.value = "";
  excelImportQueryAdmin.value = "";
  excelImportQueryStart.value = "";
  excelImportQueryEnd.value = "";
  void searchExcelImportRecords();
}

function addLine() {
  if (pickQty.value < 1) return;
  const key = skuKey(pickGender.value, pickSize.value, pickStyle.value);
  const avail = stockByKey.value.get(key) ?? 0;
  const already = qtyInCart(key);
  if (already + pickQty.value > avail) {
    openOutboundShortage("无法出库，库存不足，请联系行政人员。");
    return;
  }
  const existing = cart.value.find(
    (l) => l.gender === pickGender.value && l.size === pickSize.value && l.style === pickStyle.value
  );
  if (existing) {
    existing.quantity += pickQty.value;
  } else {
    cart.value.push({
      gender: pickGender.value,
      size: pickSize.value,
      style: pickStyle.value,
      quantity: pickQty.value
    });
  }
  pickQty.value = 1;
}

function openManualSubmitConfirm() {
  if (!cart.value.length) return;
  const agg = new Map<string, number>();
  for (const c of cart.value) {
    const k = skuKey(c.gender, c.size, c.style);
    agg.set(k, (agg.get(k) ?? 0) + c.quantity);
  }
  for (const [k, q] of agg) {
    const avail = stockByKey.value.get(k) ?? 0;
    if (q > avail) {
      openOutboundShortage("无法出库，库存不足，请联系行政人员。");
      return;
    }
  }
  manualConfirmShow.value = true;
}

async function performBatchSubmit() {
  if (!cart.value.length) {
    manualConfirmShow.value = false;
    return;
  }
  submitting.value = true;
  try {
    await createUniformBatchOutbound({
      outbound_date: outboundDate.value,
      note: note.value.trim() || undefined,
      lines: cart.value.map((c) => ({ ...c }))
    });
    manualConfirmShow.value = false;
    showToast("出库成功");
    cart.value = [];
    await loadStock();
    await searchBatches();
  } catch (e: unknown) {
    const msg = formatHttpError(e);
    if (msg.includes("库存不足") || msg.includes("无法出库")) {
      openOutboundShortage(msg);
    } else {
      showToast("出库失败", msg, "error");
    }
  } finally {
    submitting.value = false;
  }
}

async function searchBatches() {
  batchListLoading.value = true;
  batchQueryAttempted.value = true;
  try {
    batches.value = await fetchUniformBatchOutbounds({
      creator_name: batchCreatorName.value.trim() || undefined,
      start_date: batchStart.value || undefined,
      end_date: batchEnd.value || undefined,
      limit: BATCH_QUERY_LIMIT
    });
  } catch (e: unknown) {
    showToast("加载失败", formatHttpError(e), "error");
    batches.value = [];
  } finally {
    batchListLoading.value = false;
  }
}

function resetBatchQuery() {
  batchCreatorName.value = "";
  batchStart.value = "";
  batchEnd.value = "";
  void searchBatches();
}

async function downloadBatchTemplate() {
  try {
    await downloadUniformBatchTemplate();
    showToast("模板已下载");
  } catch (e: unknown) {
    showToast("下载失败", formatHttpError(e), "error");
  }
}

async function exportStockExcel() {
  stockExporting.value = true;
  try {
    await downloadUniformStockExcel();
    showToast("库存总表已下载");
  } catch (e: unknown) {
    showToast("导出失败", formatHttpError(e), "error");
  } finally {
    stockExporting.value = false;
  }
}

async function onExcel(ev: Event) {
  const input = ev.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  excelBusy.value = true;
  try {
    const res = await previewUniformBatchExcel(file);
    const inner = res.data;
    if (!res.success || !inner?.valid) {
      showToast("校验未通过", res.message || inner?.message || "", "warning");
      return;
    }
    excelConfirm.lines = inner.lines || [];
    excelConfirm.show = true;
  } finally {
    excelBusy.value = false;
    input.value = "";
  }
}

async function commitExcel() {
  if (!excelConfirm.lines.length) return;
  excelSubmitting.value = true;
  try {
    await commitUniformBatchExcel(excelConfirm.lines, outboundDate.value);
    excelConfirm.show = false;
    excelConfirm.lines = [];
    showToast("Excel 出库已提交");
    await loadStock();
    await searchBatches();
    await searchExcelImportRecords();
  } catch (e: unknown) {
    const msg = formatHttpError(e);
    if (msg.includes("库存不足") || msg.includes("无法出库")) {
      openOutboundShortage(msg);
    } else {
      showToast("提交失败", msg, "error");
    }
  } finally {
    excelSubmitting.value = false;
  }
}

const isFirstBatchOutboundActivation = ref(true);

onMounted(async () => {
  await loadStock();
  await searchBatches();
  await searchExcelImportRecords();
});

onActivated(() => {
  if (isFirstBatchOutboundActivation.value) {
    isFirstBatchOutboundActivation.value = false;
    return;
  }
  void loadStock();
});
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
  margin: 4px 0 12px;
  font-size: 12px;
  color: #64748b;
  line-height: 1.5;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 10px;
}

.field span {
  font-size: 13px;
  font-weight: 600;
}

.input {
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 10px 12px;
  font-size: 14px;
}

.input.narrow {
  max-width: 88px;
}

.picker {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin: 12px 0;
}

.cart {
  margin: 12px 0;
  padding: 12px;
  border-radius: 16px;
  background: #f8fafc;
}

.cart-title {
  font-weight: 700;
  margin-bottom: 8px;
  font-size: 14px;
}

.cart-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 13px;
  padding: 6px 0;
  border-bottom: 1px solid #e2e8f0;
}

.cart-row:last-child {
  border-bottom: none;
}

.ghost {
  border: none;
  background: transparent;
  color: #2563eb;
  font-size: 12px;
  font-weight: 600;
}

.submit-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: stretch;
  gap: 10px;
  margin-top: 10px;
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
  font-weight: 700;
}

.submit-actions .primary-btn {
  flex: 1 1 200px;
  min-width: 0;
  width: auto;
  margin-top: 0;
}

.primary-btn:disabled {
  opacity: 0.55;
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

.secondary-btn.small {
  margin-top: 8px;
}

.excel-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
  margin-top: 10px;
}

.file-label input {
  display: none;
}

.link {
  color: #0369a1;
  font-weight: 600;
  font-size: 14px;
}

.batch-query-block {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 8px;
}

.batch-query-line {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: stretch;
}

.batch-query-line--name .query-field {
  flex: 1 1 100%;
  min-width: 0;
  box-sizing: border-box;
}

.batch-query-line--dates .query-field {
  flex: 1 1 140px;
  min-width: 132px;
  box-sizing: border-box;
}

.query-submit {
  flex: 0 0 auto;
  align-self: stretch;
  padding-left: 16px;
  padding-right: 16px;
}

.query-submit--ghost {
  background: #f1f5f9;
  color: #475569;
}

.batch-list-hint {
  margin-top: 14px;
  font-size: 13px;
  color: #64748b;
}

.batch-list-empty {
  margin-top: 14px;
  text-align: center;
  font-size: 13px;
  color: #64748b;
}

.batches-scroll {
  margin-top: 12px;
  max-height: min(55vh, 480px);
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  padding-right: 4px;
}

.batches {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.batch {
  padding: 12px;
  border-radius: 14px;
  background: #f8fafc;
}

.batch-head {
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 6px;
}

.batch-note {
  font-size: 12px;
  color: #64748b;
  margin-bottom: 6px;
  line-height: 1.45;
}

.batch-line {
  font-size: 12px;
  color: #475569;
}

@media (max-width: 420px) {
  .batch-query-line--dates .query-field {
    flex: 1 1 100%;
    min-width: 0;
    min-height: 44px;
  }

  .batch-query-line--name .query-field {
    min-height: 44px;
  }

  .query-submit {
    flex: 1 1 calc(50% - 5px);
    min-height: 44px;
  }
}

.modal-bg {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  z-index: 100;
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
}

.modal-hint {
  margin: 10px 0 16px;
  font-size: 13px;
  color: #64748b;
}

.modal-ok {
  width: 100%;
  margin-top: 0;
}

.uni-import-query-block {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 10px;
}

.uni-import-query-line {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: stretch;
}

.uni-import-query-line--names .uni-import-field {
  flex: 1 1 calc(50% - 5px);
  min-width: 120px;
  box-sizing: border-box;
}

.uni-import-query-line--dates .uni-import-field {
  flex: 1 1 140px;
  min-width: 132px;
  box-sizing: border-box;
}

.uni-import-btn {
  flex: 0 0 auto;
  align-self: stretch;
  padding-left: 16px;
  padding-right: 16px;
}

.uni-import-btn--reset {
  background: #f1f5f9;
  color: #475569;
}

.uni-import-records-scroll {
  margin-top: 12px;
  max-height: min(55vh, 480px);
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  padding-right: 4px;
}

.uni-import-record-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  background: #f8fafc;
  border-radius: 16px;
}

.uni-import-record-row + .uni-import-record-row {
  margin-top: 10px;
}

.uni-import-record-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.uni-import-record-admin {
  font-size: 15px;
  font-weight: 700;
  color: #0f172a;
}

.uni-import-record-time,
.uni-import-record-stat {
  font-size: 12px;
  color: #64748b;
}

.uni-import-record-summary {
  font-size: 12px;
  color: #475569;
  line-height: 1.45;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.uni-import-record-summary--muted {
  color: #94a3b8;
}

@media (max-width: 420px) {
  .uni-import-query-line--names {
    flex-direction: column;
  }

  .uni-import-query-line--names .uni-import-field {
    flex: 1 1 auto;
    width: 100%;
    min-height: 44px;
  }

  .uni-import-query-line--dates .uni-import-field {
    flex: 1 1 100%;
    min-width: 0;
    min-height: 44px;
  }

  .uni-import-btn {
    flex: 1 1 calc(50% - 5px);
    min-height: 44px;
  }
}
</style>
