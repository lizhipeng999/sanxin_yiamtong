<template>
  <div class="stack">
    <section class="form-card">
      <div class="section-title">采购录入</div>
      <div class="section-sub">可一次选择多种物品，加入待选后统一提交。采购单价一律按物品库中的采购单价，不可在本页修改。</div>

      <div class="form">
        <label class="field">
          <span>选择物品</span>
          <input
            v-model="itemSearchText"
            class="search-input"
            placeholder="输入物品名称模糊搜索，或从下拉选择"
            @focus="showItemSuggestions = true"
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
            {{ item.name }}（{{ item.unit }} / {{ formatMoney(item.price) }} 元）
          </button>
        </div>

        <div v-if="addItem" class="field">
          <span>采购数量</span>
          <input v-model.number="addQty" type="number" min="1" placeholder="数量" />
          <small class="library-price-hint">
            库内采购单价 {{ formatMoney(Number(addItem.price || 0)) }} 元 / {{ addItem.unit }}（与物品库一致，不可在此修改）
          </small>
        </div>
        <div v-if="addItem" class="add-actions">
          <button class="secondary-btn" :disabled="!addItemId || addQty < 1" @click="addToCart">加入待选</button>
        </div>

        <div v-if="cart.length" class="cart-section">
          <div class="cart-title">待选采购明细（{{ cart.length }} 种）</div>
          <div class="cart-list">
            <div v-for="(c, i) in cart" :key="`${c.item_id}-${i}`" class="cart-row">
              <span>
                {{ itemNameMap.get(c.item_id) || "?" }} × {{ c.quantity }} · 库内单价 {{ formatMoney(c.unit_price) }} · 小计
                {{ formatMoney(c.quantity * c.unit_price) }} 元
              </span>
              <button class="ghost-btn small" @click="removeFromCart(i)">移除</button>
            </div>
          </div>
          <div class="cart-total">合计：{{ formatMoney(cartTotal) }} 元</div>
        </div>

        <label class="field">
          <span>采购时间</span>
          <input v-model="form.purchase_date" type="datetime-local" class="datetime-input" />
        </label>
        <label class="field">
          <span>备注</span>
          <input v-model="form.note" placeholder="如：月度补货、会议物资等" />
        </label>
        <button class="primary-btn" :disabled="submitting || !cart.length" @click="openConfirmModal">
          {{ submitting ? "提交中..." : "提交采购" }}
        </button>
      </div>
    </section>

    <section class="query-card">
      <div class="section-title">查询采购明细</div>
      <div class="section-sub">下方默认展示最近30条所有人员记录，滑动查看。可按姓名、时间段查询。</div>
      <div class="query-form">
        <input v-model="queryCreatorName" placeholder="采购人姓名" class="query-input" />
        <input v-model="queryStartDate" type="date" class="query-input query-date" />
        <input v-model="queryEndDate" type="date" class="query-input query-date" />
        <button class="primary-btn small" @click="searchRecords">查询</button>
      </div>
      <div class="records-scroll" v-if="queryRecords.length">
        <div v-for="rec in queryRecords" :key="rec.id" class="record-card">
          <div class="record-top">
            <div class="record-title">{{ rec.item_name }}</div>
            <span class="record-badge">{{ rec.quantity }} 件</span>
          </div>
          <div class="record-sub">单价 {{ formatMoney(rec.unit_price) }} 元，金额 {{ formatMoney(rec.amount) }} 元</div>
          <div class="record-sub">{{ rec.created_by_name || "未知" }} · {{ formatDateTime(rec.purchase_date) }}</div>
        </div>
      </div>
      <div v-else-if="querySearched" class="empty-state">暂无采购记录</div>
    </section>

    <section class="excel-card">
      <div class="section-title">Excel 批量采购入库</div>
      <div class="section-sub">
        表头两列：物品名称、数量。型号与采购单价以物品库为准；采购入库时间为上传时刻的北京时间。仅支持 .xlsx。若表中有不在物品库中的名称，将整单取消并提示补充物品后再导。
      </div>
      <div class="excel-actions">
        <button class="excel-btn secondary-btn" @click="downloadPurchaseTemplate">下载模板</button>
        <label class="file-label excel-btn">
          <input type="file" accept=".xlsx" @change="onPurchaseImportFile" />
          <span class="secondary-btn">{{ purchaseImporting ? "处理中..." : "选择 Excel 上传" }}</span>
        </label>
        <button class="excel-btn primary-btn" @click="exportStockExcel">导出库存总表</button>
      </div>
    </section>

    <section class="records-card">
      <div class="section-title">采购入库导入记录查询</div>
      <div class="section-sub">下方默认展示最近30条所有人员记录，滑动查看。可按管理员姓名、时间段查询。</div>
      <div class="query-form">
        <input v-model="purchaseImportQueryAdminName" placeholder="管理员姓名" class="query-input" />
        <input v-model="purchaseImportQueryStartDate" type="date" class="query-input query-date" />
        <input v-model="purchaseImportQueryEndDate" type="date" class="query-input query-date" />
        <button class="primary-btn small" @click="searchPurchaseImportRecords">查询</button>
      </div>
      <div v-if="purchaseImportRecords.length" class="records-scroll">
        <div v-for="r in purchaseImportRecords" :key="r.id" class="import-record-row">
          <div class="record-info">
            <span class="record-admin">{{ r.created_by_name || "未知" }}</span>
            <span class="record-time">{{ formatRecordTime(r.created_at) }}</span>
            <span class="record-stat">成功 {{ r.success_count }} / 共 {{ Math.max(0, r.total_rows - 1) }} 行</span>
          </div>
          <button class="ghost-btn small" @click="downloadPurchaseImportBackup(r.id)">下载备份</button>
        </div>
      </div>
      <div v-else-if="purchaseImportRecordsSearched" class="empty-state">暂无导入记录</div>
    </section>
  </div>

  <teleport to="body">
    <div v-if="confirmModal.show" class="modal-overlay" @click.self="confirmModal.show = false">
      <div class="modal-content">
        <div class="modal-title">确认提交采购</div>
        <div class="modal-body">
          <p>请确认以下采购明细是否正确：</p>
          <div class="modal-list">
            <div v-for="c in cart" :key="c.item_id" class="modal-row">
              {{ itemNameMap.get(c.item_id) || "?" }} × {{ c.quantity }} @ 库内单价 {{ formatMoney(c.unit_price) }} = {{ formatMoney(c.quantity * c.unit_price) }} 元
            </div>
          </div>
          <p class="modal-total">合计：{{ formatMoney(cartTotal) }} 元</p>
        </div>
        <div class="modal-actions">
          <button class="ghost-btn" @click="confirmModal.show = false">取消</button>
          <button class="primary-btn" @click="doSubmit">确认提交</button>
        </div>
      </div>
    </div>
  </teleport>

  <teleport to="body">
    <div
      v-if="purchaseImportConfirmModal.show"
      class="modal-overlay"
      @click.self="purchaseImportConfirmModal.show = false"
    >
      <div class="modal-content modal-content-wide">
        <div class="modal-title">确认 Excel 采购入库</div>
        <div class="modal-body">
          <p class="purchase-import-hint">
            以下明细将按物品库型号与采购单价入库；采购时间为当前上传时刻（北京时间）。请核对数量后确认。
          </p>
          <div class="modal-list purchase-import-modal-list">
            <div v-for="(line, i) in purchaseImportConfirmModal.lines" :key="i" class="modal-row">
              {{ line.item_name }} · {{ line.model && line.model !== '/' ? line.model : "通用" }} · {{ line.unit || "—" }} ×
              {{ line.quantity }} · 单价 {{ formatMoney(line.unit_price) }} · 小计
              {{ formatMoney(line.quantity * line.unit_price) }}
            </div>
          </div>
          <p class="modal-total">合计：{{ formatMoney(purchaseImportPreviewTotal) }} 元</p>
        </div>
        <div class="modal-actions">
          <button class="ghost-btn" @click="purchaseImportConfirmModal.show = false">取消</button>
          <button class="primary-btn" @click="doPurchaseImportCommit">确认入库</button>
        </div>
      </div>
    </div>
  </teleport>

  <teleport to="body">
    <div v-if="purchaseImportFailModal.show" class="modal-overlay" @click.self="purchaseImportFailModal.show = false">
      <div class="modal-content">
        <div class="modal-title">无法采购入库</div>
        <div class="modal-body">
          <p class="import-fail-text">{{ purchaseImportFailModal.message }}</p>
        </div>
        <div class="modal-actions">
          <button class="primary-btn" @click="purchaseImportFailModal.show = false">知道了</button>
        </div>
      </div>
    </div>
  </teleport>

  <teleport to="body">
    <transition name="modal-fade">
      <div v-if="downloadModal.show" class="download-modal-overlay" @click.self="downloadModal.show = false">
        <div class="download-modal">
          <div class="download-modal-title">{{ downloadModal.title }}</div>
          <div class="download-modal-hint">请在默认浏览器中打开以下地址下载：</div>
          <div class="download-modal-url">{{ downloadModal.url }}</div>
          <button class="primary-btn" @click="downloadModal.show = false">我知道了</button>
        </div>
      </div>
    </transition>
  </teleport>

  <BaseToast :show="toast.show" :title="toast.title" :message="toast.message" :type="toast.type" />
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { storeToRefs } from "pinia";
import BaseToast from "../../components/BaseToast.vue";
import {
  createOfficePurchase,
  createOfficePurchaseBatch,
  downloadPurchaseImportBackupExcel,
  downloadPurchaseImportTemplate,
  downloadPurchaseStockExcel,
  fetchPurchaseImportRecords,
  fetchPurchaseRecordsQuery,
  importPurchaseExcelCommit,
  importPurchaseExcelPreview,
  type OfficeItem,
  type OfficePurchaseImportRecord,
  type OfficePurchaseRecordWithNames,
  type PurchaseImportPreviewLine
} from "../../api/office";
import { fetchCurrentUser, type CurrentUser } from "../../api/user";
import { useOfficeMessageSyncAfterChange } from "../../composables/useOfficeMessageSyncAfterChange";
import { useOfficeDataStore } from "../../stores/officeData";
import { apiUrl } from "../../api/http";
import { formatDateTime, formatMoney, nowLocalInputValue } from "../../utils/format";

const officeData = useOfficeDataStore();
const { officeItems } = storeToRefs(officeData);
const requestOfficeMessageSync = useOfficeMessageSyncAfterChange();

const currentUser = ref<CurrentUser | null>(null);
const items = computed(() => officeItems.value ?? []);
const cart = ref<{ item_id: number; quantity: number; unit_price: number }[]>([]);
const addItemId = ref(0);
const addQty = ref(1);
const itemSearchText = ref("");
const showItemSuggestions = ref(false);
const submitting = ref(false);
const queryRecords = ref<OfficePurchaseRecordWithNames[]>([]);
const querySearched = ref(false);
const queryCreatorName = ref("");
const queryStartDate = ref("");
const queryEndDate = ref("");
const confirmModal = reactive({ show: false });
const purchaseImporting = ref(false);
const purchaseImportConfirmModal = reactive<{ show: boolean; lines: PurchaseImportPreviewLine[] }>({
  show: false,
  lines: []
});
const purchaseImportFailModal = reactive({ show: false, message: "" });
const purchaseImportRecords = ref<OfficePurchaseImportRecord[]>([]);
const purchaseImportRecordsSearched = ref(false);
const purchaseImportQueryAdminName = ref("");
const purchaseImportQueryStartDate = ref("");
const purchaseImportQueryEndDate = ref("");
const downloadModal = reactive({ show: false, title: "", url: "" });

const toast = reactive({
  show: false,
  title: "",
  message: "",
  type: "success" as "success" | "warning" | "error"
});

const form = reactive({
  purchase_date: nowLocalInputValue(),
  note: ""
});

const addItem = computed(() => items.value.find((i) => i.id === addItemId.value));
const itemNameMap = computed(() => new Map(items.value.map((i) => [i.id, i.name])));
const filteredSuggestions = computed(() => {
  const kw = itemSearchText.value.trim().toLowerCase();
  if (!kw) return items.value;
  return items.value.filter((i) => i.name.toLowerCase().includes(kw));
});
const cartTotal = computed(() =>
  cart.value.reduce((s, c) => s + c.quantity * c.unit_price, 0)
);

const purchaseImportPreviewTotal = computed(() =>
  purchaseImportConfirmModal.lines.reduce((s, l) => s + l.quantity * l.unit_price, 0)
);

function getDownloadUrl(path: string): string {
  return apiUrl(path);
}

function showDownloadModal(title: string, path: string) {
  downloadModal.title = title;
  downloadModal.url = getDownloadUrl(path);
  downloadModal.show = true;
}

function formatRecordTime(iso?: string | null): string {
  return iso ? iso.replace("T", " ").slice(0, 19) : "-";
}

watch(addItemId, (id) => {
  const item = items.value.find((i) => i.id === id);
  if (item) {
    itemSearchText.value = item.name;
  }
});

function selectSuggestion(item: OfficeItem) {
  addItemId.value = item.id;
  addQty.value = 1;
  itemSearchText.value = item.name;
  showItemSuggestions.value = false;
}

function addToCart() {
  if (!addItemId.value || addQty.value < 1) return;
  const item = items.value.find((i) => i.id === addItemId.value);
  if (!item) return;
  const unitPrice = Number(item.price || 0);
  const existing = cart.value.find((c) => c.item_id === addItemId.value);
  if (existing) {
    existing.quantity += addQty.value;
    existing.unit_price = unitPrice;
  } else {
    cart.value.push({
      item_id: addItemId.value,
      quantity: addQty.value,
      unit_price: unitPrice
    });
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
  submitting.value = true;
  try {
    if (cart.value.length === 1) {
      await createOfficePurchase({
        item_id: cart.value[0].item_id,
        quantity: cart.value[0].quantity,
        unit_price: cart.value[0].unit_price,
        purchase_date: form.purchase_date,
        note: form.note || undefined
      });
    } else {
      await createOfficePurchaseBatch({
        lines: cart.value.map((c) => ({
          item_id: c.item_id,
          quantity: c.quantity,
          unit_price: c.unit_price
        })),
        purchase_date: form.purchase_date,
        note: form.note || undefined
      });
    }
    showToast("采购已登记", "库存与物品数据已同步到各 Tab");
    cart.value = [];
    form.purchase_date = nowLocalInputValue();
    form.note = "";
    await officeData.refreshSharedLists();
    requestOfficeMessageSync();
    if (querySearched.value) await loadRecentRecords();
  } catch (error: any) {
    showToast("提交失败", error?.response?.data?.detail || error?.response?.data?.message || error?.message || "请稍后重试", "error");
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
  await officeData.ensureOfficeItems();
}

async function loadRecentRecords() {
  querySearched.value = true;
  try {
    queryRecords.value = await fetchPurchaseRecordsQuery({ limit: 30 });
  } catch (e: any) {
    showToast("加载失败", e?.message, "error");
  }
}

async function searchRecords() {
  querySearched.value = true;
  try {
    queryRecords.value = await fetchPurchaseRecordsQuery({
      creator_name: queryCreatorName.value || undefined,
      start_date: queryStartDate.value || undefined,
      end_date: queryEndDate.value || undefined,
      limit: 500
    });
  } catch (e: any) {
    showToast("查询失败", e?.message, "error");
  }
}

async function downloadPurchaseTemplate() {
  try {
    await downloadPurchaseImportTemplate();
    showDownloadModal("采购导入模板已下载", "/v1/office-purchases/import-template-excel");
  } catch (e: any) {
    showToast("下载失败", e?.message, "error");
  }
}

async function exportStockExcel() {
  try {
    await downloadPurchaseStockExcel();
    showDownloadModal("库存总表已导出", "/v1/office-purchases/export-stock-excel");
  } catch (e: any) {
    showToast("导出失败", e?.message, "error");
  }
}

async function onPurchaseImportFile(ev: Event) {
  const file = (ev.target as HTMLInputElement).files?.[0];
  if (!file) return;
  purchaseImporting.value = true;
  try {
    const resp = await importPurchaseExcelPreview(file);
    if (resp.success && resp.data?.lines?.length) {
      purchaseImportConfirmModal.lines = resp.data.lines;
      purchaseImportConfirmModal.show = true;
    } else if (!resp.success && (resp.data?.missing?.length || resp.message?.includes("不在库中"))) {
      purchaseImportFailModal.message =
        resp.message || `${(resp.data?.missing || []).join("、")}不在库中，请添加新物品再采购入库`;
      purchaseImportFailModal.show = true;
    } else if (!resp.success) {
      showToast("校验未通过", resp.message || "请检查表头与单元格格式", "warning");
    } else {
      showToast("校验未通过", "未解析到有效采购行", "warning");
    }
  } catch (e: any) {
    showToast("上传失败", e?.response?.data?.message || e?.message, "error");
  } finally {
    purchaseImporting.value = false;
    (ev.target as HTMLInputElement).value = "";
  }
}

async function doPurchaseImportCommit() {
  if (!purchaseImportConfirmModal.lines.length) return;
  purchaseImportConfirmModal.show = false;
  purchaseImporting.value = true;
  try {
    const resp = await importPurchaseExcelCommit(purchaseImportConfirmModal.lines);
    if (resp.success) {
      showToast(resp.message || "采购入库成功");
      purchaseImportConfirmModal.lines = [];
      await officeData.refreshSharedLists();
      requestOfficeMessageSync();
      if (querySearched.value) await loadRecentRecords();
      await loadRecentPurchaseImportRecords();
    } else {
      showToast("导入失败", resp.message || "请稍后重试", "error");
    }
  } catch (e: any) {
    showToast("导入失败", e?.response?.data?.detail || e?.response?.data?.message || e?.message, "error");
  } finally {
    purchaseImporting.value = false;
    purchaseImportConfirmModal.lines = [];
  }
}

async function loadRecentPurchaseImportRecords() {
  purchaseImportRecordsSearched.value = true;
  try {
    purchaseImportRecords.value = await fetchPurchaseImportRecords({ limit: 30 });
  } catch (e: any) {
    showToast("加载导入记录失败", e?.message, "error");
  }
}

async function searchPurchaseImportRecords() {
  purchaseImportRecordsSearched.value = true;
  try {
    purchaseImportRecords.value = await fetchPurchaseImportRecords({
      admin_name: purchaseImportQueryAdminName.value || undefined,
      start_date: purchaseImportQueryStartDate.value || undefined,
      end_date: purchaseImportQueryEndDate.value || undefined,
      limit: 500
    });
  } catch (e: any) {
    showToast("查询失败", e?.message, "error");
  }
}

async function downloadPurchaseImportBackup(recordId: number) {
  try {
    await downloadPurchaseImportBackupExcel(recordId);
    showDownloadModal("导入备份已下载", `/v1/office-purchases/import-records/${recordId}/excel`);
  } catch (e: any) {
    showToast("下载失败", e?.message, "error");
  }
}

onMounted(async () => {
  await load();
  await loadRecentRecords();
  await loadRecentPurchaseImportRecords();
});
</script>

<style scoped>
.stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.form-card,
.query-card {
  background: rgba(255, 255, 255, 0.9);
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

.field span {
  font-size: 13px;
  font-weight: 600;
  color: #334155;
}

.library-price-hint {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.45;
  color: #64748b;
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

.cart-total {
  margin-top: 10px;
  font-size: 14px;
  font-weight: 700;
  color: #0f172a;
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
  background: #dcfce7;
  color: #047857;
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

.modal-total {
  font-weight: 700;
  color: #0f172a !important;
}

.modal-actions {
  display: flex;
  gap: 12px;
  margin-top: 20px;
}

.modal-actions button {
  flex: 1;
}

.excel-card,
.records-card {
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

.modal-content-wide {
  max-width: 520px;
}

.purchase-import-hint {
  font-size: 13px;
  line-height: 1.55;
  color: #64748b;
  margin: 0 0 8px !important;
}

.purchase-import-modal-list {
  max-height: min(52vh, 400px);
  overflow-y: auto;
  margin: 12px 0;
}

.import-fail-text {
  font-size: 15px;
  color: #0f172a;
  margin: 0 !important;
  line-height: 1.5;
}

.import-record-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  background: #f8fafc;
  border-radius: 16px;
}

.import-record-row + .import-record-row {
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

.download-modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
}

.download-modal {
  background: #fff;
  border-radius: 24px;
  padding: 24px;
  max-width: 420px;
  width: 90%;
  box-shadow: 0 24px 48px rgba(15, 23, 42, 0.2);
}

.download-modal-title {
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}

.download-modal-hint {
  margin-top: 12px;
  font-size: 14px;
  color: #64748b;
}

.download-modal-url {
  margin-top: 10px;
  padding: 12px 14px;
  background: #f1f5f9;
  border-radius: 12px;
  font-size: 12px;
  word-break: break-all;
  color: #334155;
}

.download-modal .primary-btn {
  margin-top: 18px;
  width: 100%;
}

.modal-fade-enter-active,
.modal-fade-leave-active {
  transition: opacity 0.2s ease;
}

.modal-fade-enter-from,
.modal-fade-leave-to {
  opacity: 0;
}
</style>
