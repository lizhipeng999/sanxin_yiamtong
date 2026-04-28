<template>
  <div class="panel">
    <div class="panel-head">
      <h2>临期通知</h2>
      <p>仅显示质保期剩余 40 天内的消防物品，按楼层分组并支持已读管理。</p>
    </div>

    <section class="summary-box">
      <div class="summary-pill">
        <span>消息总数</span>
        <strong>{{ alerts.length }}</strong>
      </div>
      <div class="summary-pill unread" :class="{ hot: unreadCount > 0 }">
        <span>未读消息</span>
        <strong>{{ unreadCount }}</strong>
      </div>
      <button type="button" class="sync-btn" :disabled="syncing" @click="syncAlerts">
        {{ syncing ? "同步中..." : "同步消息" }}
      </button>
    </section>

    <div class="floor-tabs">
      <button
        v-for="f in floors"
        :key="f"
        type="button"
        class="tab-btn"
        :class="{ active: activeFloor === f, unread: unreadCountByFloor[f] > 0 }"
        @click="activeFloor = f"
      >
        <span>{{ f }}</span>
        <small v-if="unreadCountByFloor[f] > 0">未读 {{ unreadCountByFloor[f] }}</small>
      </button>
    </div>

    <section class="list-card">
      <div v-if="!filteredAlerts.length" class="empty">当前楼层暂无 40 天内临期消息。</div>
      <div v-else class="slider-list">
        <article v-for="item in filteredAlerts" :key="item.id" class="message-item" :class="{ unread: !isRead(item.id) }">
          <div class="row top">
            <strong>{{ item.marker_name }}</strong>
            <span class="tag" :class="{ read: isRead(item.id) }">{{ isRead(item.id) ? "已读" : "未读" }}</span>
          </div>
          <div class="meta">类型：{{ item.equipment_type }} / {{ item.item_label }}</div>
          <div class="meta">位置：{{ item.location }}</div>
          <div class="meta">生产：{{ item.production_date }} ｜ 质保到期：{{ item.warranty_until }}</div>
          <div class="warn">剩余 {{ item.days_left }} 天到期</div>
          <div class="actions">
            <button type="button" class="mark-btn" :disabled="isRead(item.id)" @click="markRead(item.id)">
              标记已读
            </button>
          </div>
        </article>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, inject, onMounted, ref } from "vue";
import { fetchCurrentUser } from "../../api/user";
import { fetchFireEquipments } from "../../api/fireEquipment";
import { buildFireExpiryAlerts, type FireExpiryAlert } from "../../utils/fireExpiryAlerts";

const floors = ["10F", "11F"] as const;
const activeFloor = ref<(typeof floors)[number]>("10F");
const alerts = ref<FireExpiryAlert[]>([]);
const syncing = ref(false);
const readSet = ref<Set<string>>(new Set());
const userId = ref<number | null>(null);

const syncUnreadCount = inject<(n: number) => void>("spaceSyncUnreadCount");

function storageKey(uid: number | null): string {
  return `space-fire-expiry-read-v1:${uid || 0}`;
}

function loadReadSet() {
  try {
    const raw = localStorage.getItem(storageKey(userId.value));
    if (!raw) {
      readSet.value = new Set();
      return;
    }
    const list = JSON.parse(raw) as string[];
    readSet.value = new Set(Array.isArray(list) ? list : []);
  } catch {
    readSet.value = new Set();
  }
}

function saveReadSet() {
  try {
    localStorage.setItem(storageKey(userId.value), JSON.stringify([...readSet.value]));
  } catch {
    // ignore
  }
}

function isRead(id: string): boolean {
  return readSet.value.has(id);
}

function markRead(id: string) {
  if (readSet.value.has(id)) return;
  readSet.value = new Set([...readSet.value, id]);
  saveReadSet();
  syncUnreadCount?.(unreadCount.value);
}

const unreadCount = computed(() => alerts.value.filter((x) => !isRead(x.id)).length);

const unreadCountByFloor = computed(() => {
  const map: Record<"10F" | "11F", number> = { "10F": 0, "11F": 0 };
  for (const a of alerts.value) {
    if (!isRead(a.id)) map[a.floor] += 1;
  }
  return map;
});

const filteredAlerts = computed(() => alerts.value.filter((x) => x.floor === activeFloor.value));

async function syncAlerts() {
  syncing.value = true;
  try {
    const rows = await fetchFireEquipments();
    alerts.value = buildFireExpiryAlerts(rows);
    if (activeFloor.value === "10F" && !alerts.value.some((x) => x.floor === "10F") && alerts.value.some((x) => x.floor === "11F")) {
      activeFloor.value = "11F";
    }
    syncUnreadCount?.(unreadCount.value);
  } finally {
    syncing.value = false;
  }
}

onMounted(async () => {
  try {
    const me = await fetchCurrentUser();
    userId.value = me.id ?? 0;
  } catch {
    userId.value = 0;
  }
  loadReadSet();
  await syncAlerts();
});
</script>

<style scoped>
.panel { border-radius: 22px; padding: 18px; background: #fff; box-shadow: 0 14px 36px rgba(15, 23, 42, 0.08); }
.panel-head h2 { margin: 0 0 8px; font-size: 20px; color: #0f172a; }
.panel-head p { margin: 0; font-size: 13px; line-height: 1.65; color: #64748b; }
.summary-box { margin-top: 14px; display: grid; grid-template-columns: 1fr 1fr auto; gap: 8px; align-items: stretch; }
.summary-pill { border: 1px solid #e2e8f0; border-radius: 14px; padding: 10px; background: #f8fafc; display: flex; flex-direction: column; gap: 4px; }
.summary-pill span { font-size: 12px; color: #64748b; }
.summary-pill strong { font-size: 18px; color: #0f172a; }
.summary-pill.unread.hot { border-color: #fb7185; background: #fff1f2; }
.sync-btn { border: none; border-radius: 12px; padding: 0 14px; background: #0ea5e9; color: #fff; font-size: 12px; font-weight: 700; }
.sync-btn:disabled { opacity: 0.6; }
.floor-tabs { margin-top: 12px; display: flex; gap: 8px; }
.tab-btn { border: 1px solid #e2e8f0; border-radius: 12px; padding: 8px 12px; background: #f8fafc; color: #334155; display: flex; flex-direction: column; align-items: flex-start; }
.tab-btn small { font-size: 11px; margin-top: 2px; color: #64748b; }
.tab-btn.active { background: #0ea5e9; border-color: #0ea5e9; color: #fff; }
.tab-btn.active small { color: rgba(255, 255, 255, 0.9); }
.tab-btn.unread { border-color: #fb7185; }
.list-card { margin-top: 12px; border: 1px solid #e2e8f0; border-radius: 14px; background: #fff; }
.empty { padding: 14px; font-size: 12px; color: #64748b; }
.slider-list { max-height: 520px; overflow-y: auto; padding: 8px; }
.message-item { border: 1px solid #e2e8f0; border-radius: 12px; padding: 10px; background: #f8fafc; }
.message-item + .message-item { margin-top: 8px; }
.message-item.unread { border-color: #fb7185; background: #fff1f2; }
.row.top { display: flex; justify-content: space-between; gap: 8px; align-items: center; }
.row.top strong { font-size: 13px; color: #0f172a; }
.tag { border-radius: 999px; padding: 2px 8px; font-size: 11px; background: #fee2e2; color: #be123c; }
.tag.read { background: #e2e8f0; color: #475569; }
.meta { margin-top: 4px; font-size: 12px; color: #475569; line-height: 1.5; }
.warn { margin-top: 6px; font-size: 12px; font-weight: 700; color: #b91c1c; }
.actions { margin-top: 8px; }
.mark-btn { border: none; border-radius: 10px; padding: 6px 10px; font-size: 12px; background: #e2e8f0; color: #334155; }
.mark-btn:disabled { opacity: 0.5; }
</style>

