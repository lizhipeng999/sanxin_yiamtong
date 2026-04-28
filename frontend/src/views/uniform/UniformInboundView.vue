<template>
  <div class="stack">
    <section class="card">
      <div class="section-title">工衣录入（入库）</div>
      <div class="section-sub">同一入库时间可添加多行规格。男 35–48 码，女 34–45 码。</div>

      <label class="field">
        <span>入库日期</span>
        <input v-model="inboundDate" type="datetime-local" class="input" />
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
        <button type="button" class="secondary-btn" @click="addLine">加入待选</button>
      </div>

      <div v-if="lines.length" class="lines">
        <div v-for="(c, i) in lines" :key="`${c.gender}-${c.size}-${c.style}`" class="line-row">
          <span>{{ genderLabel(c.gender) }} {{ c.size }}码 {{ styleLabel(c.style) }} × {{ c.quantity }}</span>
          <button type="button" class="ghost" @click="lines.splice(i, 1)">移除</button>
        </div>
      </div>

      <button type="button" class="primary-btn" :disabled="submitting || !lines.length" @click="openManualInboundConfirm">
        {{ submitting ? "提交中…" : "提交入库" }}
      </button>
    </section>

    <section class="card">
      <div class="section-title">最近入库单</div>
      <div class="section-sub">按操作人姓名（模糊）、入库日期段查询；记录较多时列表区域内滚动查看。</div>
      <div class="batch-query-block">
        <div class="batch-query-line batch-query-line--name">
          <input
            v-model="batchCreatorName"
            class="input query-field"
            placeholder="操作人姓名"
            aria-label="操作人姓名"
            @keydown.enter.prevent="searchInboundBatches"
          />
        </div>
        <div class="batch-query-line batch-query-line--dates">
          <input v-model="batchStart" type="date" class="input query-field" aria-label="开始日期" />
          <input v-model="batchEnd" type="date" class="input query-field" aria-label="结束日期" />
          <button type="button" class="secondary-btn query-submit" @click="searchInboundBatches">查询</button>
          <button type="button" class="secondary-btn query-submit query-submit--ghost" @click="resetInboundBatchQuery">
            重置
          </button>
        </div>
      </div>
      <div v-if="batchListLoading" class="batch-list-hint">加载中…</div>
      <div v-else-if="inboundBatches.length" class="batches-scroll">
        <div class="batches">
          <div v-for="b in inboundBatches" :key="b.id" class="batch">
            <div class="batch-head">{{ b.created_by_name || "—" }} · {{ formatDt(b.inbound_date) }}</div>
            <div v-for="(ln, i) in b.lines" :key="i" class="batch-line">
              {{ genderLabel(ln.gender) }} {{ ln.size }}码 {{ styleLabel(ln.style) }} × {{ ln.quantity }}
            </div>
          </div>
        </div>
      </div>
      <div v-else-if="inboundBatchQueryAttempted" class="batch-list-empty">暂无入库记录</div>
    </section>

    <section class="card">
      <div class="section-title">Excel 批量入库</div>
      <div class="section-sub">表头与批量出库模板一致：性别、码数、规格、数量；入库时间以确认提交时的系统时间为准。</div>
      <div class="excel-row">
        <button type="button" class="secondary-btn" @click="downloadInboundTemplate">下载模板</button>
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
      <div class="section-title">Excel 入库导入记录</div>
      <div class="section-sub">
        查询历史上传并成功入库的工衣 Excel：可按「操作人」「明细关键词」（模糊，匹配摘要中如码数、男/女工衣、短袖/长袖）、「导入时间段」筛选；可下载当时系统生成的备份表。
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

  <DetailConfirmDialog
    v-model="manualConfirmShow"
    title="确认提交入库"
    lead="请核对入库时间与下列明细，确认后写入库存："
    :meta-items="inboundManualMetaItems"
    :detail-lines="inboundManualDetailLines"
    :submitting="submitting"
    confirm-text="确认入库"
    @confirm="performInboundSubmit"
  />

  <DetailConfirmDialog
    v-model="excelConfirm.show"
    title="确认 Excel 入库"
    lead="请核对解析结果：确认后将以当前系统时间作为本批明细的统一入库时间写入库存。"
    :meta-items="excelInboundMetaItems"
    :detail-lines="excelInboundDetailLines"
    :submitting="excelSubmitting"
    confirm-text="确认入库"
    @confirm="commitExcel"
  />

  <BaseToast :show="toast.show" :title="toast.title" :message="toast.message" :type="toast.type" />
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import BaseToast from "../../components/BaseToast.vue";
import DetailConfirmDialog from "../../components/DetailConfirmDialog.vue";
import {
  commitUniformInboundExcel,
  createUniformInbound,
  downloadUniformInboundExcelImportBackup,
  downloadUniformInboundTemplate,
  downloadUniformStockExcel,
  fetchUniformInboundBatches,
  fetchUniformInboundExcelImportRecords,
  previewUniformInboundExcel,
  type UniformInboundBatchOut,
  type UniformInboundExcelImportRecord
} from "../../api/uniform";
import { formatDateTime, formatHttpError, nowLocalInputValue } from "../../utils/format";
import {
  detailLineFromInboundPreviewRow,
  formatUniformSkuLine,
  genderLabel,
  sizesForGender,
  styleLabel,
  UNIFORM_GENDERS,
  UNIFORM_STYLES
} from "../../utils/uniformOptions";

const inboundDate = ref(nowLocalInputValue());
const pickGender = ref("male");
const pickSize = ref(42);
const pickStyle = ref("short");
const pickQty = ref(1);
const lines = ref<{ gender: string; size: number; style: string; quantity: number }[]>([]);
const submitting = ref(false);
const excelBusy = ref(false);
const stockExporting = ref(false);

const inboundBatches = ref<UniformInboundBatchOut[]>([]);
const batchCreatorName = ref("");
const batchStart = ref("");
const batchEnd = ref("");
const batchListLoading = ref(false);
const inboundBatchQueryAttempted = ref(false);
const INBOUND_BATCH_QUERY_LIMIT = 300;

const excelImportRecords = ref<UniformInboundExcelImportRecord[]>([]);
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

const inboundManualMetaItems = computed(() => [{ label: "入库时间", value: formatDateTime(inboundDate.value) }]);

const inboundManualDetailLines = computed(() => lines.value.map((c) => formatUniformSkuLine(c)));

const excelInboundMetaItems = computed(() => [
  { label: "行数", value: `${excelConfirm.lines.length} 行` },
  { label: "入库时间", value: "确认提交时系统时间（与上传提交时刻一致）" }
]);

const excelInboundDetailLines = computed(() => excelConfirm.lines.map((row) => detailLineFromInboundPreviewRow(row)));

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

async function searchInboundBatches() {
  batchListLoading.value = true;
  inboundBatchQueryAttempted.value = true;
  try {
    inboundBatches.value = await fetchUniformInboundBatches({
      creator_name: batchCreatorName.value.trim() || undefined,
      start_date: batchStart.value || undefined,
      end_date: batchEnd.value || undefined,
      limit: INBOUND_BATCH_QUERY_LIMIT
    });
  } catch (e: unknown) {
    showToast("加载失败", formatHttpError(e), "error");
    inboundBatches.value = [];
  } finally {
    batchListLoading.value = false;
  }
}

function resetInboundBatchQuery() {
  batchCreatorName.value = "";
  batchStart.value = "";
  batchEnd.value = "";
  void searchInboundBatches();
}

async function searchExcelImportRecords() {
  excelImportListLoading.value = true;
  excelImportSearched.value = true;
  try {
    excelImportRecords.value = await fetchUniformInboundExcelImportRecords({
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

function resetExcelImportQuery() {
  excelImportQueryDetail.value = "";
  excelImportQueryAdmin.value = "";
  excelImportQueryStart.value = "";
  excelImportQueryEnd.value = "";
  void searchExcelImportRecords();
}

async function downloadExcelImportBackup(recordId: number) {
  try {
    await downloadUniformInboundExcelImportBackup(recordId);
    showToast("备份已下载");
  } catch (e: unknown) {
    showToast("下载失败", formatHttpError(e), "error");
  }
}

function addLine() {
  if (pickQty.value < 1) return;
  const existing = lines.value.find(
    (l) => l.gender === pickGender.value && l.size === pickSize.value && l.style === pickStyle.value
  );
  if (existing) {
    existing.quantity += pickQty.value;
  } else {
    lines.value.push({
      gender: pickGender.value,
      size: pickSize.value,
      style: pickStyle.value,
      quantity: pickQty.value
    });
  }
  pickQty.value = 1;
}

function openManualInboundConfirm() {
  if (!lines.value.length) return;
  manualConfirmShow.value = true;
}

async function performInboundSubmit() {
  if (!lines.value.length) {
    manualConfirmShow.value = false;
    return;
  }
  submitting.value = true;
  try {
    await createUniformInbound({
      inbound_date: inboundDate.value,
      lines: lines.value.map((l) => ({ ...l }))
    });
    manualConfirmShow.value = false;
    showToast("入库成功");
    lines.value = [];
    await searchInboundBatches();
  } catch (e: unknown) {
    showToast("入库失败", formatHttpError(e), "error");
  } finally {
    submitting.value = false;
  }
}

async function downloadInboundTemplate() {
  try {
    await downloadUniformInboundTemplate();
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
    const res = await previewUniformInboundExcel(file);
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
    await commitUniformInboundExcel(excelConfirm.lines);
    excelConfirm.show = false;
    excelConfirm.lines = [];
    showToast("Excel 入库完成");
    await searchInboundBatches();
    await searchExcelImportRecords();
  } catch (e: unknown) {
    showToast("提交失败", formatHttpError(e), "error");
  } finally {
    excelSubmitting.value = false;
  }
}

onMounted(async () => {
  await searchInboundBatches();
  await searchExcelImportRecords();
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
  margin-bottom: 12px;
}

.lines {
  margin: 12px 0;
  padding: 12px;
  border-radius: 16px;
  background: #f8fafc;
}

.line-row {
  display: flex;
  justify-content: space-between;
  padding: 6px 0;
  font-size: 13px;
  border-bottom: 1px solid #e2e8f0;
}

.line-row:last-child {
  border-bottom: none;
}

.ghost {
  border: none;
  background: transparent;
  color: #2563eb;
  font-size: 12px;
  font-weight: 600;
}

.primary-btn {
  width: 100%;
  margin-top: 8px;
  border: none;
  border-radius: 16px;
  padding: 12px;
  background: linear-gradient(135deg, #0891b2, #2563eb);
  color: #fff;
  font-weight: 700;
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

.batch-line {
  font-size: 12px;
  color: #475569;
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
