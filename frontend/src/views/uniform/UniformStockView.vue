<template>
  <div class="stack">
    <section class="card">
      <div class="head">
        <div>
          <div class="section-title">工衣库存</div>
          <div class="section-sub">男工衣 35–48 码；女工衣 34–45 码；规格分短袖 / 长袖。</div>
        </div>
        <div class="head-actions">
          <button type="button" class="refresh-btn" :disabled="stockExporting" @click="exportStockExcel">
            {{ stockExporting ? "导出中…" : "下载库存总表" }}
          </button>
          <button type="button" class="refresh-btn" @click="refreshList">刷新</button>
        </div>
      </div>
      <div class="filters">
        <select v-model="draftGender" class="filter-select">
          <option value="all">性别：全部</option>
          <option v-for="g in UNIFORM_GENDERS" :key="g.value" :value="g.value">
            性别：{{ g.label }}
          </option>
        </select>
        <select v-model="draftSize" class="filter-select">
          <option value="all">码数：全部</option>
          <option v-for="s in sizeOptions" :key="s" :value="String(s)">码数：{{ s }} 码</option>
        </select>
        <select v-model="draftStyle" class="filter-select">
          <option value="all">长短类别：全部</option>
          <option v-for="st in UNIFORM_STYLES" :key="st.value" :value="st.value">
            长短类别：{{ st.label }}
          </option>
        </select>
      </div>
      <div class="filter-actions">
        <button type="button" class="confirm-btn" @click="applyFilters">确认筛选</button>
        <button type="button" class="reset-btn" @click="resetFilters">重置</button>
      </div>
      <div v-if="!filtered.length" class="empty">暂无库存记录，请先在「工衣录入」入库。</div>
      <div v-else class="list list-scroll">
        <div v-for="row in filtered" :key="`${row.gender}-${row.size}-${row.style}`" class="row-card">
          <div class="row-top">
            <strong>{{ row.gender_label }} · {{ row.size }} 码 · {{ row.style_label }}</strong>
            <span class="qty">余 {{ row.current_stock }} 件</span>
          </div>
        </div>
      </div>
    </section>
  </div>
  <BaseToast :show="toast.show" :title="toast.title" :message="toast.message" :type="toast.type" />
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { storeToRefs } from "pinia";
import BaseToast from "../../components/BaseToast.vue";
import { downloadUniformStockExcel } from "../../api/uniform";
import { useUniformDataStore } from "../../stores/uniformData";
import { formatHttpError } from "../../utils/format";
import { UNIFORM_GENDERS, UNIFORM_STYLES } from "../../utils/uniformOptions";

const uniformDataStore = useUniformDataStore();
const { uniformStock } = storeToRefs(uniformDataStore);
const list = computed(() => uniformStock.value ?? []);
const stockExporting = ref(false);
const draftGender = ref("all");
const draftSize = ref("all");
const draftStyle = ref("all");
const selectedGender = ref("all");
const selectedSize = ref("all");
const selectedStyle = ref("all");

const toast = reactive({
  show: false,
  title: "",
  message: "",
  type: "success" as "success" | "warning" | "error"
});

const sizeOptions = computed(() =>
  Array.from(new Set(list.value.map((r) => r.size))).sort((a, b) => a - b)
);

const filtered = computed(() =>
  list.value.filter((r) => {
    const passGender = selectedGender.value === "all" || r.gender === selectedGender.value;
    const passSize = selectedSize.value === "all" || String(r.size) === selectedSize.value;
    const passStyle = selectedStyle.value === "all" || r.style === selectedStyle.value;
    return passGender && passSize && passStyle;
  })
);

function applyFilters() {
  selectedGender.value = draftGender.value;
  selectedSize.value = draftSize.value;
  selectedStyle.value = draftStyle.value;
}

function resetFilters() {
  draftGender.value = "all";
  draftSize.value = "all";
  draftStyle.value = "all";
  applyFilters();
}

async function load() {
  try {
    await uniformDataStore.ensureUniformStock();
  } catch {
    toast.show = true;
    toast.title = "无法加载库存";
    toast.message = "需要行政管理员权限；若无权限请联系系统管理员配置。";
    toast.type = "warning";
    window.setTimeout(() => {
      toast.show = false;
    }, 3200);
  }
}

async function refreshList() {
  try {
    await uniformDataStore.refreshUniformStock();
  } catch {
    toast.show = true;
    toast.title = "无法加载库存";
    toast.message = "需要行政管理员权限；若无权限请联系系统管理员配置。";
    toast.type = "warning";
    window.setTimeout(() => {
      toast.show = false;
    }, 3200);
  }
}

function showToast(title: string, message = "", type: "success" | "warning" | "error" = "success") {
  toast.show = true;
  toast.title = title;
  toast.message = message;
  toast.type = type;
  window.setTimeout(() => {
    toast.show = false;
  }, 2400);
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

onMounted(load);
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

.head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 12px;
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
  line-height: 1.5;
}

.head-actions {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  flex-shrink: 0;
}

.refresh-btn {
  flex-shrink: 0;
  border: none;
  border-radius: 14px;
  padding: 8px 12px;
  background: #e0f2fe;
  color: #0369a1;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
  transition:
    transform 0.08s ease,
    background 0.08s ease,
    box-shadow 0.08s ease,
    filter 0.08s ease;
}

.refresh-btn:hover:not(:disabled) {
  background: #bae6fd;
  filter: brightness(0.98);
}

.refresh-btn:active:not(:disabled) {
  transform: scale(0.96);
  background: #7dd3fc;
  box-shadow: inset 0 2px 6px rgba(15, 23, 42, 0.12);
}

.refresh-btn:disabled {
  opacity: 0.65;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

.filters {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 12px;
}

.filter-select {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 10px 12px;
  font-size: 14px;
  background: #fff;
  cursor: pointer;
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
  transition:
    border-color 0.1s ease,
    background 0.1s ease,
    box-shadow 0.1s ease,
    transform 0.08s ease;
}

.filter-select:hover {
  border-color: #cbd5e1;
  background: #fafafa;
}

.filter-select:active {
  transform: scale(0.99);
  border-color: #0ea5e9;
  box-shadow: 0 0 0 2px rgba(14, 165, 233, 0.2);
}

.filter-select:focus {
  outline: none;
  border-color: #0ea5e9;
  box-shadow: 0 0 0 2px rgba(14, 165, 233, 0.25);
}

.filter-actions {
  display: flex;
  gap: 10px;
  margin-bottom: 12px;
}

.confirm-btn,
.reset-btn {
  border: none;
  border-radius: 12px;
  padding: 8px 12px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  touch-action: manipulation;
  -webkit-tap-highlight-color: transparent;
  transition:
    transform 0.08s ease,
    background 0.08s ease,
    box-shadow 0.08s ease,
    filter 0.08s ease;
}

.confirm-btn {
  background: #0ea5e9;
  color: #fff;
}

.confirm-btn:hover {
  background: #0284c7;
  filter: brightness(1.02);
}

.confirm-btn:active {
  transform: scale(0.96);
  background: #0369a1;
  box-shadow: inset 0 2px 8px rgba(15, 23, 42, 0.18);
}

.reset-btn {
  background: #e2e8f0;
  color: #334155;
}

.reset-btn:hover {
  background: #cbd5e1;
}

.reset-btn:active {
  transform: scale(0.96);
  background: #94a3b8;
  color: #0f172a;
  box-shadow: inset 0 2px 6px rgba(15, 23, 42, 0.12);
}

.empty {
  padding: 16px;
  text-align: center;
  color: #64748b;
  font-size: 13px;
}

.list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

/* 约 5 条可见高度，其余纵向滚动 */
.list-scroll {
  max-height: calc(5 * 3.75rem + 4 * 10px);
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  scrollbar-gutter: stable;
  padding-right: 4px;
}

.list-scroll::-webkit-scrollbar {
  width: 6px;
}

.list-scroll::-webkit-scrollbar-thumb {
  background: #cbd5e1;
  border-radius: 6px;
}

.list-scroll .row-card {
  flex-shrink: 0;
}

.row-card {
  border-radius: 16px;
  padding: 14px;
  background: #f8fafc;
}

.row-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  color: #0f172a;
}

.qty {
  font-weight: 700;
  color: #0891b2;
}
</style>
