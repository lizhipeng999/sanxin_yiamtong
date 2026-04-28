<template>
  <div class="stack">
    <section class="summary-card">
      <div class="summary-head">
        <div>
          <div class="section-title">库存看板</div>
          <div class="section-sub">低库存会用红色标签直接标出来，适合手机快速巡检。</div>
        </div>
        <button type="button" class="refresh-btn" @click="refreshFromServer">刷新</button>
      </div>

      <div class="summary-grid">
        <div class="metric">
          <span>物品总数</span>
          <strong>{{ stockList.length }}</strong>
        </div>
        <div class="metric metric-warn">
          <span>低库存</span>
          <strong>{{ warningCount }}</strong>
        </div>
      </div>
    </section>

    <section class="filter-card">
      <input v-model="keyword" class="search-input" placeholder="搜索物品名称" />
      <button type="button" class="toggle-btn" :class="{ active: onlyWarning }" @click="onlyWarning = !onlyWarning">
        {{ onlyWarning ? "只看低库存中" : "查看全部" }}
      </button>
    </section>

    <section class="list-card">
      <div v-if="!filteredList.length" class="empty-state">当前没有符合条件的库存记录。</div>

      <div v-else class="item-list-scroll">
        <div v-for="item in filteredList" :key="item.item_id" class="item-card" :class="{ warning: item.needs_restock }">
        <div class="item-top">
          <div>
            <div class="title">{{ item.item_name }}</div>
            <div class="sub">{{ item.unit }} / {{ item.model || "通用型号" }}</div>
          </div>
          <span class="status-tag" :class="item.needs_restock ? 'tag-danger' : 'tag-safe'">
            {{ item.needs_restock ? "低库存" : "正常" }}
          </span>
        </div>

        <div class="stock-row">
          <div class="stock-box">
            <span>当前库存</span>
            <strong>{{ item.current_stock }}</strong>
          </div>
          <div class="stock-box">
            <span>安全库存</span>
            <strong>{{ item.safety_stock }}</strong>
          </div>
        </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { storeToRefs } from "pinia";
import { useOfficeDataStore } from "../../stores/officeData";

const officeData = useOfficeDataStore();
const { officeStock } = storeToRefs(officeData);

const keyword = ref("");
const onlyWarning = ref(false);

const stockList = computed(() => officeStock.value ?? []);

const warningCount = computed(() => stockList.value.filter((item) => item.needs_restock).length);

const filteredList = computed(() =>
  stockList.value.filter((item) => {
    const matchesKeyword = item.item_name.toLowerCase().includes(keyword.value.trim().toLowerCase());
    const matchesWarning = !onlyWarning.value || item.needs_restock;
    return matchesKeyword && matchesWarning;
  })
);

async function load() {
  await officeData.ensureOfficeStock();
}

/** 与领用/采购等页写操作后共享缓存一致，此处强制对齐服务端 */
async function refreshFromServer() {
  await officeData.refreshSharedLists();
}

onMounted(load);
</script>

<style scoped>
.stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.summary-card,
.filter-card,
.list-card {
  background: rgba(255, 255, 255, 0.9);
  border-radius: 24px;
  padding: 18px;
  box-shadow: 0 16px 34px rgba(15, 23, 42, 0.08);
}

.summary-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.section-title {
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}

.section-sub {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.5;
  color: #64748b;
}

.refresh-btn,
.toggle-btn {
  border: none;
  border-radius: 14px;
  padding: 10px 12px;
  font-size: 13px;
  font-weight: 600;
}

.refresh-btn {
  background: #e0f2fe;
  color: #0369a1;
}

.summary-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-top: 14px;
}

.metric {
  border-radius: 18px;
  padding: 14px;
  background: #f8fafc;
}

.metric span {
  display: block;
  font-size: 12px;
  color: #64748b;
}

.metric strong {
  display: block;
  margin-top: 8px;
  font-size: 28px;
  line-height: 1;
  color: #0f172a;
}

.metric-warn {
  background: #fff7ed;
}

.metric-warn strong {
  color: #c2410c;
}

.filter-card {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 10px;
}

.search-input {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid #dbe4f0;
  border-radius: 16px;
  padding: 12px 14px;
  font-size: 14px;
  background: #f8fafc;
}

.toggle-btn {
  background: #e2e8f0;
  color: #334155;
}

.toggle-btn.active {
  background: #fee2e2;
  color: #b91c1c;
}

.empty-state {
  border-radius: 18px;
  padding: 16px;
  background: #f8fafc;
  color: #64748b;
  font-size: 13px;
}

.item-card {
  border-radius: 20px;
  padding: 16px;
  background: #f8fafc;
}

.item-list-scroll {
  max-height: 440px;
  overflow-y: auto;
}

.item-card + .item-card {
  margin-top: 12px;
}

.item-card.warning {
  background: linear-gradient(180deg, #fff7ed, #fff1f2);
  box-shadow: inset 0 0 0 1px rgba(248, 113, 113, 0.15);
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

.status-tag {
  flex: 0 0 auto;
  border-radius: 999px;
  padding: 5px 10px;
  font-size: 11px;
  font-weight: 700;
}

.tag-safe {
  background: #dcfce7;
  color: #047857;
}

.tag-danger {
  background: #fee2e2;
  color: #b91c1c;
}

.stock-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin-top: 14px;
}

.stock-box {
  border-radius: 16px;
  padding: 12px;
  background: rgba(255, 255, 255, 0.84);
}

.stock-box span {
  display: block;
  font-size: 12px;
  color: #64748b;
}

.stock-box strong {
  display: block;
  margin-top: 6px;
  font-size: 24px;
  color: #0f172a;
}
</style>
