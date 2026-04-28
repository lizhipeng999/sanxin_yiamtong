<template>
  <div class="stack">
    <section class="form-card">
      <div class="section-title">批量出库</div>
      <div class="section-sub">可一次选择多种物品，加入待选后统一出库。支持文字模糊搜索或下拉选择。</div>

      <div class="form">
        <label class="field">
          <span>选择物品</span>
          <input
            v-model="itemSearchText"
            class="search-input"
            placeholder="输入物品名称模糊搜索，或从下拉选择"
            @focus="showItemSuggestions = true"
            @blur="setTimeout(() => (showItemSuggestions = false), 150)"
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

        <div v-if="addItem" class="row2">
          <label class="field">
            <span>数量</span>
            <input v-model.number="addQty" type="number" min="1" placeholder="数量" />
          </label>
          <div class="field add-btn-wrap">
            <span class="field-label">操作</span>
            <button class="secondary-btn" :disabled="!addItemId || addQty < 1" @click="addToCart">加入待选</button>
          </div>
        </div>

        <div v-if="cart.length" class="cart-section">
          <div class="cart-title">待选出库明细（{{ cart.length }} 种）</div>
          <div class="cart-list">
            <div v-for="(c, i) in cart" :key="`${c.item_id}-${i}`" class="cart-row">
              <span>{{ itemNameMap.get(c.item_id) || "?" }} × {{ c.quantity }}（{{ formatMoney(c.quantity * c.unit_price) }} 元）</span>
              <button class="ghost-btn small" @click="removeFromCart(i)">移除</button>
            </div>
          </div>
          <div class="cart-total">合计：{{ formatMoney(cartTotal) }} 元</div>
        </div>

        <label class="field">
          <span>出库时间</span>
          <input v-model="form.outbound_date" type="datetime-local" class="datetime-input" />
        </label>
        <label class="field">
          <span>备注</span>
          <input v-model="form.note" placeholder="如：年会活动、部门培训等" />
        </label>
        <button class="primary-btn" :disabled="submitting || !cart.length" @click="openConfirmModal">
          {{ submitting ? "提交中..." : "确认出库" }}
        </button>
      </div>
    </section>

    <teleport to="body">
      <div v-if="confirmModal.show" class="modal-overlay" @click.self="confirmModal.show = false">
        <div class="modal-content">
          <div class="modal-title">确认出库</div>
          <div class="modal-body">
            <p>请确认以下出库明细是否正确：</p>
            <div class="modal-list">
              <div v-for="c in cart" :key="c.item_id" class="modal-row">
                {{ itemNameMap.get(c.item_id) || "?" }} × {{ c.quantity }} = {{ formatMoney(c.quantity * c.unit_price) }} 元
              </div>
            </div>
            <p class="modal-total">合计：{{ formatMoney(cartTotal) }} 元</p>
          </div>
          <div class="modal-actions">
            <button class="ghost-btn" @click="confirmModal.show = false">取消</button>
            <button class="primary-btn" @click="doSubmit">确认出库</button>
          </div>
        </div>
      </div>
    </teleport>

    <section class="query-card">
      <div class="section-title">查询出库明细</div>
      <div class="section-sub">下方默认展示最近30条所有人员记录，滑动查看。可按姓名、时间段查询。</div>
      <div class="query-form">
        <input v-model="queryCreatorName" placeholder="出库人姓名" class="query-input" />
        <input v-model="queryStartDate" type="date" class="query-input query-date" />
        <input v-model="queryEndDate" type="date" class="query-input query-date" />
        <button class="primary-btn small" @click="searchRecords">查询</button>
      </div>
      <div class="records-scroll" v-if="batchRecords.length">
        <div v-for="batch in batchRecords" :key="batch.id" class="batch-card">
          <div class="batch-head">
            <span class="batch-meta">{{ batch.created_by_name || "未知" }} · {{ formatDateTime(batch.outbound_date) }}</span>
          </div>
          <div v-if="batch.note" class="batch-note">{{ batch.note }}</div>
          <div v-for="line in batch.lines" :key="line.item_id" class="batch-line">
            {{ line.item_name }} × {{ line.quantity }} {{ line.unit }} = {{ formatMoney(line.amount) }} 元
          </div>
        </div>
      </div>
      <div v-else-if="querySearched" class="empty-state">暂无出库记录</div>
    </section>

    <section class="excel-card">
      <div class="section-title">Excel 批量出库</div>
      <div class="section-sub">
        表头两列：物品名称、数量。型号与出库单价均以物品库为准，不在 Excel 中填写；出库时间为上传时间。数量为要扣减的正数。仅支持 .xlsx，物品须已在物品库中。
      </div>
      <div class="excel-actions">
        <button class="excel-btn secondary-btn" @click="downloadOutboundTemplate">下载模板</button>
        <label class="file-label excel-btn">
          <input ref="outboundFileInput" type="file" accept=".xlsx" @change="onOutboundFileSelect" />
          <span class="secondary-btn">{{ outboundImporting ? "处理中..." : "选择 Excel 上传" }}</span>
        </label>
        <button class="excel-btn primary-btn" @click="exportStockExcel">导出库存总表</button>
      </div>
    </section>

    <section class="import-records-card">
      <div class="section-title">Excel 导入记录查询</div>
      <div class="section-sub">下方默认展示最近30条，可按操作人姓名、时间段查询。</div>
      <div class="query-form">
        <input v-model="importQueryAdminName" placeholder="操作人姓名" class="query-input" />
        <input v-model="importQueryStartDate" type="date" class="query-input query-date" />
        <input v-model="importQueryEndDate" type="date" class="query-input query-date" />
        <button class="primary-btn small" @click="searchImportRecords">查询</button>
      </div>
      <div v-if="importRecords.length" class="records-scroll">
        <div v-for="r in importRecords" :key="r.id" class="record-row">
          <div class="record-info">
            <span class="record-admin">{{ r.created_by_name || "未知" }}</span>
            <span class="record-time">{{ formatRecordTime(r.created_at) }}</span>
            <span class="record-stat">成功 {{ r.success_count }} / 共 {{ r.total_rows - 1 }} 行</span>
          </div>
          <button class="ghost-btn small" @click="downloadImportBackup(r.id)">下载备份</button>
        </div>
      </div>
      <div v-else-if="importRecordsSearched" class="empty-state">暂无导入记录</div>
    </section>
  </div>

  <teleport to="body">
    <div v-if="importConfirmModal.show" class="modal-overlay" @click.self="importConfirmModal.show = false">
      <div class="modal-content modal-content-wide">
        <div class="modal-title">确认 Excel 批量出库</div>
        <div class="modal-body">
          <p>请确认以下出库明细，确认后将按正数从库存扣减：</p>
          <div class="modal-list modal-list-scroll">
            <div v-for="(line, i) in importConfirmModal.lines" :key="i" class="modal-row">
              {{ line.item_name }}{{ line.model && line.model !== "/" ? `（${line.model}）` : "" }} × {{ line.quantity }} {{ line.unit }} = {{ formatMoney(line.quantity * line.unit_price) }} 元
            </div>
          </div>
          <p class="modal-total">合计：{{ formatMoney(importConfirmTotal) }} 元</p>
        </div>
        <div class="modal-actions">
          <button class="ghost-btn" @click="importConfirmModal.show = false">取消</button>
          <button class="primary-btn" @click="doOutboundImportCommit">确认出库</button>
        </div>
      </div>
    </div>
  </teleport>

  <teleport to="body">
    <div v-if="importErrorModal.show" class="modal-overlay" @click.self="importErrorModal.show = false">
      <div class="modal-content">
        <div class="modal-title">无法出库</div>
        <div class="modal-body">
          <p class="import-error-text">{{ importErrorModal.message }}</p>
          <p class="import-error-hint">请添加新物品后再批量出库。</p>
        </div>
        <div class="modal-actions">
          <button class="primary-btn" @click="importErrorModal.show = false">知道了</button>
        </div>
      </div>
    </div>
  </teleport>

  <BaseToast :show="toast.show" :title="toast.title" :message="toast.message" :type="toast.type" />
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { storeToRefs } from "pinia";
import BaseToast from "../../components/BaseToast.vue";
import {
  createBatchOutbound,
  downloadBatchOutboundImportBackupExcel,
  downloadBatchOutboundTemplate,
  downloadStockExcel,
  fetchBatchOutboundImportRecords,
  fetchBatchOutbounds,
  importBatchOutboundCommit,
  importBatchOutboundPreview,
  type BatchOutboundOut,
  type OfficeItem,
  type OutboundImportPreviewLine
} from "../../api/office";
import { useOfficeMessageSyncAfterChange } from "../../composables/useOfficeMessageSyncAfterChange";
import { useOfficeDataStore } from "../../stores/officeData";
import { formatDateTime, formatMoney, nowLocalInputValue } from "../../utils/format";

const officeData = useOfficeDataStore();
const { officeItems, officeStock } = storeToRefs(officeData);
const requestOfficeMessageSync = useOfficeMessageSyncAfterChange();

const items = computed(() => officeItems.value ?? []);
const stockList = computed(() => officeStock.value ?? []);
const cart = ref<{ item_id: number; quantity: number; unit_price: number }[]>([]);
const addItemId = ref(0);
const addQty = ref(1);
const itemSearchText = ref("");
const showItemSuggestions = ref(false);
const submitting = ref(false);
const confirmModal = reactive({ show: false });
const batchRecords = ref<BatchOutboundOut[]>([]);
const querySearched = ref(false);
const queryCreatorName = ref("");
const queryStartDate = ref("");
const queryEndDate = ref("");
const outboundFileInput = ref<HTMLInputElement | null>(null);
const outboundImporting = ref(false);
const importRecords = ref<
  Array<{
    id: number;
    created_by_name?: string | null;
    created_at: string;
    total_rows: number;
    success_count: number;
    fail_count: number;
  }>
>([]);
const importRecordsSearched = ref(false);
const importQueryAdminName = ref("");
const importQueryStartDate = ref("");
const importQueryEndDate = ref("");
const importConfirmModal = reactive<{ show: boolean; lines: OutboundImportPreviewLine[] }>({ show: false, lines: [] });
const importErrorModal = reactive<{ show: boolean; message: string }>({ show: false, message: "" });

const toast = reactive({
  show: false,
  title: "",
  message: "",
  type: "success" as "success" | "warning" | "error"
});

const form = reactive({
  outbound_date: nowLocalInputValue(),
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
const cartTotal = computed(() =>
  cart.value.reduce((s, c) => s + c.quantity * c.unit_price, 0)
);
const importConfirmTotal = computed(() =>
  importConfirmModal.lines.reduce((s, l) => s + l.quantity * l.unit_price, 0)
);

watch(addItemId, (id) => {
  const item = items.value.find((i) => i.id === id);
  if (item) itemSearchText.value = item.name;
});

function selectSuggestion(item: OfficeItem) {
  addItemId.value = item.id;
  addQty.value = 1;
  itemSearchText.value = item.name;
  showItemSuggestions.value = false;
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

function addToCart() {
  if (!addItemId.value || addQty.value < 1) return;
  const item = addItem.value;
  const unitPrice = item ? Number(item.price || item.accounting_price || 0) : 0;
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
    cart.value.push({ item_id: addItemId.value, quantity: addQty.value, unit_price: unitPrice });
  }
  addItemId.value = 0;
  addQty.value = 1;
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
  const merged: { item_id: number; quantity: number }[] = [];
  const byItem = new Map<number, number>();
  for (const c of cart.value) {
    byItem.set(c.item_id, (byItem.get(c.item_id) || 0) + c.quantity);
  }
  byItem.forEach((qty, itemId) => merged.push({ item_id: itemId, quantity: qty }));

  submitting.value = true;
  try {
    await createBatchOutbound({
      lines: merged,
      outbound_date: form.outbound_date,
      note: form.note || undefined
    });
    showToast("批量出库成功");
    cart.value = [];
    form.outbound_date = nowLocalInputValue();
    form.note = "";
    await officeData.refreshSharedLists();
    requestOfficeMessageSync();
    if (querySearched.value) await loadRecentRecords();
  } catch (error: any) {
    showToast("出库失败", error?.response?.data?.detail || error?.message || "请稍后重试", "error");
  } finally {
    submitting.value = false;
  }
}

async function loadItems() {
  await Promise.all([officeData.ensureOfficeItems(), officeData.ensureOfficeStock()]);
}

async function loadRecentRecords() {
  querySearched.value = true;
  try {
    batchRecords.value = await fetchBatchOutbounds({ limit: 30 });
  } catch (e: any) {
    showToast("加载失败", e?.message, "error");
  }
}

async function searchRecords() {
  querySearched.value = true;
  try {
    batchRecords.value = await fetchBatchOutbounds({
      creator_name: queryCreatorName.value || undefined,
      start_date: queryStartDate.value || undefined,
      end_date: queryEndDate.value || undefined,
      limit: 500
    });
  } catch (e: any) {
    showToast("查询失败", e?.message, "error");
  }
}

function formatRecordTime(iso?: string | null): string {
  return iso ? iso.replace("T", " ").slice(0, 19) : "-";
}

async function downloadOutboundTemplate() {
  try {
    await downloadBatchOutboundTemplate();
    showToast("模板已下载");
  } catch (e: any) {
    showToast("下载失败", e?.message, "error");
  }
}

async function onOutboundFileSelect(ev: Event) {
  const file = (ev.target as HTMLInputElement).files?.[0];
  if (!file) return;
  outboundImporting.value = true;
  try {
    const resp = await importBatchOutboundPreview(file);
    if (resp.success && resp.data?.lines?.length) {
      importConfirmModal.lines = resp.data.lines;
      importConfirmModal.show = true;
    } else if (!resp.success && resp.data?.missing?.length) {
      importErrorModal.message =
        resp.message || `${resp.data.missing.join("、")} 不在库中，请添加新物品再批量出库`;
      importErrorModal.show = true;
    } else if (!resp.success) {
      showToast("校验未通过", resp.message || "请检查格式、库存或物品是否存在", "warning");
    } else {
      showToast("校验未通过", "未解析到有效数据", "warning");
    }
  } catch (e: any) {
    showToast("上传失败", e?.response?.data?.message || e?.message || "请检查文件格式", "error");
  } finally {
    outboundImporting.value = false;
    (ev.target as HTMLInputElement).value = "";
  }
}

async function doOutboundImportCommit() {
  if (!importConfirmModal.lines.length) return;
  importConfirmModal.show = false;
  outboundImporting.value = true;
  try {
    const resp = await importBatchOutboundCommit(importConfirmModal.lines);
    if (resp.success) {
      showToast(resp.message || "出库成功");
      await officeData.refreshSharedLists();
      requestOfficeMessageSync();
      await loadRecentImportRecords();
      if (querySearched.value) await loadRecentRecords();
    } else {
      showToast("出库失败", resp.message || "请稍后重试", "error");
    }
  } catch (e: any) {
    showToast("出库失败", e?.response?.data?.message || e?.message, "error");
  } finally {
    outboundImporting.value = false;
    importConfirmModal.lines = [];
  }
}

async function exportStockExcel() {
  try {
    await downloadStockExcel();
    showToast("库存总表已导出");
  } catch (e: any) {
    showToast("导出失败", e?.message, "error");
  }
}

async function loadRecentImportRecords() {
  importRecordsSearched.value = true;
  try {
    importRecords.value = await fetchBatchOutboundImportRecords({ limit: 30 });
  } catch (e: any) {
    showToast("加载失败", e?.message, "error");
  }
}

async function searchImportRecords() {
  importRecordsSearched.value = true;
  try {
    importRecords.value = await fetchBatchOutboundImportRecords({
      admin_name: importQueryAdminName.value || undefined,
      start_date: importQueryStartDate.value || undefined,
      end_date: importQueryEndDate.value || undefined,
      limit: 500
    });
  } catch (e: any) {
    showToast("查询失败", e?.message, "error");
  }
}

async function downloadImportBackup(recordId: number) {
  try {
    await downloadBatchOutboundImportBackupExcel(recordId);
    showToast("备份已下载");
  } catch (e: any) {
    showToast("下载失败", e?.message, "error");
  }
}

onMounted(async () => {
  await loadItems();
  await loadRecentRecords();
  await loadRecentImportRecords();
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
.excel-card,
.import-records-card {
  background: rgba(255, 255, 255, 0.9);
  border-radius: 24px;
  padding: 18px;
  box-shadow: 0 16px 34px rgba(15, 23, 42, 0.08);
}

.excel-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  margin-top: 14px;
}

.file-label {
  cursor: pointer;
}

.file-label input {
  display: none;
}

/**
 * Excel 区三个入口统一高度，仅随文字变宽；button 与 label 内 span 共用同一套盒模型，避免竖直方向不齐。
 */
.excel-actions .excel-btn {
  box-sizing: border-box;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  height: 44px;
  padding: 0 16px;
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.2;
  border-radius: 14px;
  vertical-align: middle;
}

.excel-actions button.excel-btn.secondary-btn {
  padding: 0 16px;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.2;
}

.excel-actions .excel-btn.primary-btn {
  padding: 0 16px;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.2;
  border-radius: 14px;
}

.file-label.excel-btn {
  align-items: stretch;
}

.file-label.excel-btn .secondary-btn {
  flex: 1 1 auto;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100%;
  width: 100%;
  padding: 0 16px;
  margin: 0;
  box-sizing: border-box;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.2;
  border-radius: 14px;
}

.record-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  background: #f8fafc;
  border-radius: 16px;
}

.record-row + .record-row {
  margin-top: 10px;
}

.record-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.record-admin {
  font-size: 15px;
  font-weight: 700;
  color: #0f172a;
}

.record-time,
.record-stat {
  font-size: 12px;
  color: #64748b;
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

.field span,
.field-label {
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
  grid-template-columns: 1fr auto;
  gap: 12px;
}

.add-btn-wrap {
  justify-content: flex-end;
}

.secondary-btn {
  border: 2px solid #2563eb;
  border-radius: 14px;
  padding: 10px 14px;
  background: transparent;
  color: #2563eb;
  font-size: 13px;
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

.cart-total {
  margin-top: 10px;
  font-size: 14px;
  font-weight: 700;
  color: #0f172a;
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

.modal-content-wide {
  max-width: 480px;
}

.modal-list-scroll {
  max-height: 280px;
  overflow-y: auto;
}

.import-error-text {
  font-size: 15px;
  color: #0f172a;
  margin: 0 0 8px !important;
}

.import-error-hint {
  font-size: 13px;
  color: #64748b;
  margin: 0 !important;
}

.modal-title {
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}

.modal-body {
  margin-top: 14px;
  font-size: 14px;
  color: #64748b;
}

.modal-body p {
  margin: 0;
}

.modal-list {
  margin-top: 12px;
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

.modal-total {
  font-weight: 700;
  color: #0f172a !important;
  margin-top: 12px;
}

.modal-actions {
  display: flex;
  gap: 12px;
  margin-top: 20px;
  justify-content: flex-end;
}

.modal-actions button {
  min-width: 80px;
}

.ghost-btn.small {
  padding: 6px 10px;
  font-size: 12px;
}

.ghost-btn {
  border: none;
  border-radius: 14px;
  background: #eff6ff;
  color: #1d4ed8;
  font-weight: 600;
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

.query-input {
  flex: 1;
  min-width: 100px;
}

.query-input.query-date {
  max-width: 140px;
  flex: 0 1 auto;
}

.records-scroll {
  max-height: 360px;
  overflow-y: auto;
  margin-top: 14px;
}

.batch-card {
  border-radius: 18px;
  padding: 14px;
  background: #f8fafc;
  margin-bottom: 10px;
}

.batch-head {
  margin-bottom: 8px;
}

.batch-meta {
  font-size: 13px;
  font-weight: 700;
  color: #0f172a;
}

.batch-note {
  font-size: 12px;
  color: #64748b;
  margin-bottom: 8px;
}

.batch-line {
  font-size: 13px;
  color: #475569;
  padding: 4px 0;
}

.empty-state {
  margin-top: 14px;
  padding: 16px;
  background: #f8fafc;
  border-radius: 16px;
  color: #64748b;
  font-size: 13px;
}
</style>
