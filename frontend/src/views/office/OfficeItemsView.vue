<template>
  <div class="stack">
    <section ref="formCardRef" class="form-card">
      <div class="section-title">{{ editingId ? "编辑物品" : "新增物品" }}</div>
      <div class="section-sub">{{ editingId ? "修改下方已填属性后点击保存。点击「取消编辑」可放弃修改。" : "维护办公用品基础资料和安全库存。" }}</div>

      <div class="form">
        <label class="field">
          <span>物品名称</span>
          <input v-model="form.name" placeholder="如：A4纸、签字笔、订书针" />
        </label>

        <div class="row2">
          <label class="field">
            <span>单位</span>
            <input v-model="form.unit" placeholder="包 / 支 / 盒" />
          </label>
          <label class="field">
            <span>型号</span>
            <input v-model="form.model" placeholder="可选" />
          </label>
        </div>

        <div class="row2">
          <label class="field">
            <span>采购单价</span>
            <input v-model.number="form.price" type="number" min="0" step="0.01" placeholder="采购单价" />
          </label>
          <label class="field">
            <span>核算单价</span>
            <input
              v-model.number="form.accounting_price"
              type="number"
              min="0"
              step="0.01"
              placeholder="统计单价"
            />
          </label>
        </div>

        <div class="row2">
          <label class="field">
            <span>安全库存</span>
            <input v-model.number="form.safety_stock" type="number" min="0" step="1" placeholder="安全库存" />
          </label>
          <label class="field">
            <span>备注</span>
            <input v-model="form.note" placeholder="可选" />
          </label>
        </div>

        <div v-if="editingId" class="row2">
          <label class="field checkbox-field">
            <span>启用状态</span>
            <label class="checkbox-wrap">
              <input v-model="form.enabled" type="checkbox" />
              <span>{{ form.enabled ? "启用" : "停用" }}</span>
            </label>
          </label>
        </div>

        <div class="form-actions">
          <button v-if="editingId" class="ghost-btn form-btn" @click="cancelEdit">取消编辑</button>
          <button v-if="editingId" class="danger-btn form-btn" @click="confirmDelete">删除物品</button>
          <button class="primary-btn form-btn" @click="submit">{{ editingId ? "保存修改" : "新增物品" }}</button>
        </div>
      </div>
    </section>

    <section class="add-records-card">
      <div class="section-title">新增物品记录查询</div>
      <div class="section-sub">下方默认展示最近30条所有人员记录，滑动查看。可按姓名、时间段查询。</div>
      <div class="query-form">
        <input v-model="createQueryCreatorName" placeholder="新增人姓名" class="query-input" />
        <input v-model="createQueryStartDate" type="date" class="query-input" />
        <input v-model="createQueryEndDate" type="date" class="query-input" />
        <button class="primary-btn small" @click="searchCreateRecords">查询</button>
      </div>
      <div v-if="createRecords.length" class="records-scroll">
        <div v-for="r in createRecords" :key="r.id" class="create-record-row">
          <div class="record-info">
            <span class="record-admin">{{ r.created_by_name || "未知" }}</span>
            <span class="record-time">{{ formatRecordTime(r.created_at) }}</span>
            <span class="record-detail">{{ r.item_name }} · {{ r.unit }} · {{ r.model || "通用" }} · 采购价 {{ formatMoney(r.price) }}</span>
          </div>
        </div>
      </div>
      <div v-else-if="createRecordsSearched" class="empty-state">暂无新增记录</div>
    </section>

    <section class="excel-card">
      <div class="section-title">Excel 批量导入</div>
      <div class="section-sub">
        表头：物品名称、单位、型号、采购单价、核算单价、安全库存、备注。仅支持 .xlsx。上传后校验：与物品库或表内（名称+型号）重复则无法导入；无重复则弹窗确认后再写入。
      </div>
      <div class="excel-actions">
        <button class="excel-btn secondary-btn" @click="downloadTemplate">下载模板</button>
        <label class="file-label excel-btn">
          <input ref="fileInput" type="file" accept=".xlsx" @change="onFileSelect" />
          <span class="secondary-btn">{{ importing ? "处理中..." : "选择 Excel 上传" }}</span>
        </label>
        <button class="excel-btn primary-btn" @click="exportExcel">导出物品总表</button>
      </div>
    </section>

    <section class="records-card">
      <div class="section-title">导入记录查询</div>
      <div class="section-sub">下方默认展示最近30条所有人员记录，滑动查看。可按管理员姓名、时间段查询。</div>
      <div class="query-form">
        <input v-model="queryAdminName" placeholder="管理员姓名" class="query-input" />
        <input v-model="queryStartDate" type="date" class="query-input" />
        <input v-model="queryEndDate" type="date" class="query-input" />
        <button class="primary-btn small" @click="searchRecords">查询</button>
      </div>
      <div v-if="importRecords.length" class="records-scroll">
        <div v-for="r in importRecords" :key="r.id" class="record-row">
          <div class="record-info">
            <span class="record-admin">{{ r.created_by_name || "未知" }}</span>
            <span class="record-time">{{ formatRecordTime(r.created_at) }}</span>
            <span class="record-stat">成功 {{ r.success_count }} / 共 {{ r.total_rows - 1 }} 行</span>
          </div>
          <button class="ghost-btn small" @click="downloadBackup(r.id)">下载备份</button>
        </div>
      </div>
      <div v-else-if="recordsSearched" class="empty-state">暂无导入记录</div>
    </section>

    <section class="list-card">
      <div class="section-title">物品列表</div>
      <div class="section-sub">点击「编辑」可修改物品名称、单位、型号、单价、安全库存等属性。</div>
      <input v-model="itemSearchKeyword" class="item-search-input" placeholder="搜索物品名称" />

      <div class="item-list-scroll">
        <div v-for="item in filteredItems" :key="item.id" class="item-card">
        <div class="item-top">
          <div>
            <div class="title">{{ item.name }}</div>
            <div class="sub">{{ item.unit }} / {{ item.model || "通用型号" }}</div>
          </div>
          <button class="ghost-btn" @click="editItem(item)">编辑</button>
        </div>

        <div class="meta-grid">
          <div class="meta-box">
            <span>采购价</span>
            <strong>{{ formatMoney(item.price) }}</strong>
          </div>
          <div class="meta-box">
            <span>核算价</span>
            <strong>{{ formatMoney(item.accounting_price) }}</strong>
          </div>
          <div class="meta-box">
            <span>安全库存</span>
            <strong>{{ item.safety_stock }}</strong>
          </div>
          <div class="meta-box">
            <span>状态</span>
            <strong>{{ item.enabled ? "启用" : "停用" }}</strong>
          </div>
        </div>
        </div>
      </div>
    </section>
  </div>

  <BaseToast :show="toast.show" :title="toast.title" :message="toast.message" :type="toast.type" />

  <teleport to="body">
    <div v-if="confirmAddModal.show" class="modal-overlay" @click.self="confirmAddModal.show = false">
      <div class="modal-content">
        <div class="modal-title">确认新增物品</div>
        <div class="modal-body">
          <p>请确认以下物品明细是否正确：</p>
          <div class="modal-list">
            <div class="modal-row">物品名称：{{ form.name || "—" }}</div>
            <div class="modal-row">单位：{{ form.unit || "—" }}</div>
            <div class="modal-row">型号：{{ form.model || "通用" }}</div>
            <div class="modal-row">采购单价：{{ formatMoney(form.price) }} 元</div>
            <div class="modal-row">核算单价：{{ formatMoney(form.accounting_price) }} 元</div>
            <div class="modal-row">安全库存：{{ form.safety_stock }}</div>
            <div class="modal-row">备注：{{ form.note || "—" }}</div>
          </div>
        </div>
        <div class="modal-actions">
          <button class="ghost-btn" @click="confirmAddModal.show = false">取消</button>
          <button class="primary-btn" @click="doCreate">确认新增</button>
        </div>
      </div>
    </div>
  </teleport>

  <teleport to="body">
    <div v-if="deleteModal.show" class="modal-overlay" @click.self="deleteModal.show = false">
      <div class="modal-content">
        <div class="modal-title">确认删除</div>
        <div class="modal-body">
          <p>确定要删除物品「{{ form.name }}」吗？删除后不可恢复。</p>
        </div>
        <div class="modal-actions">
          <button class="ghost-btn" @click="deleteModal.show = false">取消</button>
          <button class="danger-btn" @click="doDelete">确认删除</button>
        </div>
      </div>
    </div>
  </teleport>

  <teleport to="body">
    <div v-if="excelImportConfirmModal.show" class="modal-overlay" @click.self="excelImportConfirmModal.show = false">
      <div class="modal-content modal-content-wide">
        <div class="modal-title">确认批量导入新物品</div>
        <div class="modal-body">
          <p>请确认以下物品将新增到物品库：</p>
          <div class="modal-list modal-list-scroll">
            <div v-for="(line, i) in excelImportConfirmModal.lines" :key="i" class="modal-row">
              {{ line.name }} · {{ line.unit }} · {{ line.model && line.model !== "/" ? line.model : "通用" }} · 采购
              {{ formatMoney(line.price) }} · 核算 {{ formatMoney(line.accounting_price) }} · 安全库存 {{ line.safety_stock }}
            </div>
          </div>
        </div>
        <div class="modal-actions">
          <button class="ghost-btn" @click="excelImportConfirmModal.show = false">取消</button>
          <button class="primary-btn" @click="doExcelImportCommit">确认导入</button>
        </div>
      </div>
    </div>
  </teleport>

  <teleport to="body">
    <div v-if="excelDupModal.show" class="modal-overlay" @click.self="excelDupModal.show = false">
      <div class="modal-content">
        <div class="modal-title">无法导入</div>
        <div class="modal-body">
          <p class="import-dup-text">{{ excelDupModal.message }}</p>
          <p class="import-dup-hint">请修改 Excel 或物品库后，再批量增加新物品。</p>
        </div>
        <div class="modal-actions">
          <button class="primary-btn" @click="excelDupModal.show = false">知道了</button>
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
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { storeToRefs } from "pinia";
import BaseToast from "../../components/BaseToast.vue";
import {
  createOfficeItem,
  deleteOfficeItem,
  downloadImportBackupExcel,
  downloadOfficeItemsExcel,
  downloadOfficeItemsTemplate,
  fetchCreateRecords,
  fetchImportRecords,
  importOfficeItemsCommit,
  importOfficeItemsPreview,
  type ItemImportPreviewLine,
  type OfficeItem,
  type OfficeItemCreateRecord,
  type OfficeItemImportRecord,
  updateOfficeItem
} from "../../api/office";
import { apiUrl } from "../../api/http";
import { useOfficeDataStore } from "../../stores/officeData";
import { formatMoney } from "../../utils/format";

const officeData = useOfficeDataStore();
const { officeItems } = storeToRefs(officeData);
const items = computed(() => officeItems.value ?? []);
const editingId = ref<number | null>(null);
const fileInput = ref<HTMLInputElement | null>(null);
const importing = ref(false);
const excelImportConfirmModal = reactive<{ show: boolean; lines: ItemImportPreviewLine[] }>({ show: false, lines: [] });
const excelDupModal = reactive<{ show: boolean; message: string }>({ show: false, message: "" });
const importRecords = ref<OfficeItemImportRecord[]>([]);
const recordsSearched = ref(false);
const queryAdminName = ref("");
const queryStartDate = ref("");
const queryEndDate = ref("");
const createRecords = ref<OfficeItemCreateRecord[]>([]);
const createRecordsSearched = ref(false);
const createQueryCreatorName = ref("");
const createQueryStartDate = ref("");
const createQueryEndDate = ref("");
const itemSearchKeyword = ref("");

const filteredItems = computed(() => {
  const kw = itemSearchKeyword.value.trim().toLowerCase();
  if (!kw) return items.value;
  return items.value.filter((i) => i.name.toLowerCase().includes(kw));
});

const downloadModal = reactive({
  show: false,
  title: "",
  url: ""
});

const deleteModal = reactive({ show: false });
const confirmAddModal = reactive({ show: false });

function getDownloadUrl(path: string): string {
  return apiUrl(path);
}

function showDownloadModal(title: string, path: string) {
  downloadModal.title = title;
  downloadModal.url = getDownloadUrl(path);
  downloadModal.show = true;
}

const toast = reactive({
  show: false,
  title: "",
  message: "",
  type: "success" as "success" | "warning" | "error"
});

const formCardRef = ref<HTMLElement | null>(null);
const form = reactive({
  name: "",
  unit: "",
  model: "",
  price: 0,
  accounting_price: 0,
  safety_stock: 0,
  note: "",
  enabled: true
});

function showToast(title: string, message = "", type: "success" | "warning" | "error" = "success") {
  toast.show = true;
  toast.title = title;
  toast.message = message;
  toast.type = type;
  window.setTimeout(() => {
    toast.show = false;
  }, 2200);
}

async function loadItems() {
  await officeData.ensureOfficeItems();
}

function resetForm() {
  editingId.value = null;
  form.name = "";
  form.unit = "";
  form.model = "";
  form.price = 0;
  form.accounting_price = 0;
  form.safety_stock = 0;
  form.note = "";
  form.enabled = true;
}

function cancelEdit() {
  resetForm();
}

function editItem(item: OfficeItem) {
  editingId.value = item.id;
  form.name = item.name;
  form.unit = item.unit;
  form.model = item.model || "";
  form.price = item.price;
  form.accounting_price = item.accounting_price;
  form.safety_stock = item.safety_stock;
  form.note = item.note || "";
  form.enabled = item.enabled ?? true;
  formCardRef.value?.scrollIntoView({ behavior: "smooth", block: "start" });
}

function submit() {
  const payload = {
    name: form.name,
    unit: form.unit,
    model: form.model || null,
    note: form.note || null,
    price: form.price,
    accounting_price: form.accounting_price,
    safety_stock: form.safety_stock,
    enabled: form.enabled
  };
  if (editingId.value) {
    doUpdate(payload);
  } else {
    confirmAddModal.show = true;
  }
}

async function doUpdate(payload: Record<string, unknown>) {
  if (!editingId.value) return;
  try {
    await updateOfficeItem(editingId.value, payload);
    showToast("物品已更新");
    resetForm();
    await officeData.refreshSharedLists();
  } catch (error: any) {
    showToast("保存失败", error?.response?.data?.detail || error?.response?.data?.message || error?.message || "请稍后重试", "error");
  }
}

async function doCreate() {
  try {
    const payload = {
      name: form.name,
      unit: form.unit,
      model: form.model || null,
      note: form.note || null,
      price: form.price,
      accounting_price: form.accounting_price,
      safety_stock: form.safety_stock,
      enabled: form.enabled
    };
    await createOfficeItem(payload);
    confirmAddModal.show = false;
    showToast("物品已新增");
    resetForm();
    await officeData.refreshSharedLists();
    await loadRecentCreateRecords();
  } catch (error: any) {
    showToast("保存失败", error?.response?.data?.detail || error?.response?.data?.message || error?.message || "请稍后重试", "error");
  }
}

function confirmDelete() {
  deleteModal.show = true;
}

async function doDelete() {
  if (!editingId.value) return;
  try {
    await deleteOfficeItem(editingId.value);
    deleteModal.show = false;
    resetForm();
    await officeData.refreshSharedLists();
    showToast("物品已删除");
  } catch (error: any) {
    showToast("删除失败", error?.response?.data?.detail || error?.response?.data?.message || error?.message || "请稍后重试", "error");
  }
}

function formatRecordTime(iso?: string | null): string {
  return iso ? iso.replace("T", " ").slice(0, 19) : "-";
}

async function downloadTemplate() {
  try {
    await downloadOfficeItemsTemplate();
    showDownloadModal("模板已下载", "/v1/office-items/template-excel");
  } catch (e: any) {
    showToast("下载失败", e?.message, "error");
  }
}

async function exportExcel() {
  try {
    await downloadOfficeItemsExcel();
    showDownloadModal("物品总表已导出", "/v1/office-items/export-excel");
  } catch (e: any) {
    showToast("导出失败", e?.message, "error");
  }
}

async function onFileSelect(ev: Event) {
  const file = (ev.target as HTMLInputElement).files?.[0];
  if (!file) return;
  importing.value = true;
  try {
    const resp = await importOfficeItemsPreview(file);
    if (resp.success && resp.data?.lines?.length) {
      excelImportConfirmModal.lines = resp.data.lines;
      excelImportConfirmModal.show = true;
    } else if (!resp.success && resp.data?.duplicates?.length) {
      excelDupModal.message = resp.message || `${resp.data.duplicates.join("、")}为重复物品，请重新确认再批量增加新物品`;
      excelDupModal.show = true;
    } else if (!resp.success) {
      showToast("校验未通过", resp.message || "请检查表头与单元格格式", "warning");
    } else {
      showToast("校验未通过", "未解析到可新增的物品", "warning");
    }
  } catch (e: any) {
    showToast("上传失败", e?.response?.data?.message || e?.message, "error");
  } finally {
    importing.value = false;
    (ev.target as HTMLInputElement).value = "";
  }
}

async function doExcelImportCommit() {
  if (!excelImportConfirmModal.lines.length) return;
  excelImportConfirmModal.show = false;
  importing.value = true;
  try {
    const resp = await importOfficeItemsCommit(excelImportConfirmModal.lines);
    if (resp.success) {
      showToast(resp.message || "导入成功");
      await officeData.refreshSharedLists();
      await loadRecentCreateRecords();
      await loadRecentRecords();
    } else {
      if (resp.message?.includes("重复")) {
        excelDupModal.message = resp.message;
        excelDupModal.show = true;
      } else {
        showToast("导入失败", resp.message || "请稍后重试", "error");
      }
    }
  } catch (e: any) {
    showToast("导入失败", e?.response?.data?.message || e?.message, "error");
  } finally {
    importing.value = false;
    excelImportConfirmModal.lines = [];
  }
}

async function loadRecentCreateRecords() {
  createRecordsSearched.value = true;
  try {
    createRecords.value = await fetchCreateRecords({ limit: 30 });
  } catch (e: any) {
    showToast("加载失败", e?.message, "error");
  }
}

async function searchCreateRecords() {
  createRecordsSearched.value = true;
  try {
    createRecords.value = await fetchCreateRecords({
      creator_name: createQueryCreatorName.value || undefined,
      start_date: createQueryStartDate.value || undefined,
      end_date: createQueryEndDate.value || undefined,
      limit: 500
    });
  } catch (e: any) {
    showToast("查询失败", e?.message, "error");
  }
}

async function loadRecentRecords() {
  recordsSearched.value = true;
  try {
    importRecords.value = await fetchImportRecords({ limit: 30 });
  } catch (e: any) {
    showToast("加载失败", e?.message, "error");
  }
}

async function searchRecords() {
  recordsSearched.value = true;
  try {
    importRecords.value = await fetchImportRecords({
      admin_name: queryAdminName.value || undefined,
      start_date: queryStartDate.value || undefined,
      end_date: queryEndDate.value || undefined,
      limit: 500
    });
  } catch (e: any) {
    showToast("查询失败", e?.message, "error");
  }
}

async function downloadBackup(recordId: number) {
  try {
    await downloadImportBackupExcel(recordId);
    showDownloadModal("导入备份已下载", `/v1/office-items/import-records/${recordId}/excel`);
  } catch (e: any) {
    showToast("下载失败", e?.message, "error");
  }
}

onMounted(async () => {
  await loadItems();
  await loadRecentCreateRecords();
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
.list-card {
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

input {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid #dbe4f0;
  border-radius: 16px;
  padding: 12px 14px;
  font-size: 14px;
  background: #f8fafc;
}

.row2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.checkbox-field .checkbox-wrap {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 8px;
}

.checkbox-field input[type="checkbox"] {
  width: auto;
}

.form-actions {
  display: flex;
  gap: 12px;
  margin-top: 4px;
}

.form-btn {
  flex: 1;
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

.secondary-btn {
  border: 2px solid #2563eb;
  border-radius: 18px;
  padding: 12px 14px;
  background: transparent;
  color: #2563eb;
  font-size: 14px;
  font-weight: 600;
}

.excel-card,
.records-card,
.add-records-card {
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
  max-width: 400px;
  width: 90%;
  box-shadow: 0 24px 48px rgba(15, 23, 42, 0.2);
}

.modal-content-wide {
  max-width: 520px;
}

.modal-list-scroll {
  max-height: 280px;
  overflow-y: auto;
}

.import-dup-text {
  font-size: 15px;
  color: #0f172a;
  margin: 0 0 8px !important;
}

.import-dup-hint {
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

.modal-actions {
  display: flex;
  gap: 12px;
  margin-top: 20px;
  justify-content: flex-end;
}

.modal-actions button {
  min-width: 80px;
}

.danger-btn {
  border: none;
  border-radius: 18px;
  padding: 14px 16px;
  background: linear-gradient(135deg, #dc2626, #b91c1c);
  color: #fff;
  font-size: 15px;
  font-weight: 700;
}

.danger-btn.form-btn {
  padding: 10px 14px;
  font-size: 13px;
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

.query-form {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 14px;
}

.query-input {
  flex: 1;
  min-width: 100px;
  border: 1px solid #dbe4f0;
  border-radius: 14px;
  padding: 10px 12px;
  font-size: 14px;
}

.records-scroll {
  max-height: 320px;
  overflow-y: auto;
  margin-top: 14px;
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

.record-row + .record-row,
.create-record-row + .create-record-row {
  margin-top: 10px;
}

.create-record-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  background: #f8fafc;
  border-radius: 16px;
}

.record-detail {
  font-size: 12px;
  color: #64748b;
  margin-top: 2px;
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

.ghost-btn.small {
  padding: 8px 12px;
  font-size: 12px;
}

.empty-state {
  margin-top: 14px;
  padding: 16px;
  background: #f8fafc;
  border-radius: 16px;
  color: #64748b;
  font-size: 13px;
}

.item-card {
  border-radius: 20px;
  padding: 16px;
  background: #f8fafc;
}

.item-search-input {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid #dbe4f0;
  border-radius: 14px;
  padding: 10px 14px;
  font-size: 14px;
  background: #f8fafc;
  margin-top: 12px;
}

.item-list-scroll {
  max-height: 360px;
  overflow-y: auto;
  margin-top: 12px;
}

.item-card + .item-card {
  margin-top: 12px;
}

.item-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.title {
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.sub {
  margin-top: 5px;
  font-size: 12px;
  color: #64748b;
}

.ghost-btn {
  border: none;
  border-radius: 14px;
  padding: 9px 12px;
  background: #eff6ff;
  color: #1d4ed8;
  font-size: 12px;
  font-weight: 700;
}

.meta-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin-top: 14px;
}

.meta-box {
  border-radius: 16px;
  padding: 12px;
  background: rgba(255, 255, 255, 0.84);
}

.meta-box span {
  display: block;
  font-size: 12px;
  color: #64748b;
}

.meta-box strong {
  display: block;
  margin-top: 6px;
  font-size: 20px;
  color: #0f172a;
}
</style>
