<template>
  <div class="stack">
    <section class="summary-card">
      <div class="summary-head">
        <div>
          <div class="section-title">消息预警</div>
          <div class="section-sub">
            费用预警和系统通知会汇总在这里，未读项会更醒目。领用、批量出库、采购入库成功后会自动同步，一般无需手动点同步。
          </div>
        </div>
        <button type="button" class="sync-btn" :disabled="syncingMessages" @click="syncAllMessages">
          {{ syncingMessages ? "同步中..." : "同步所有消息" }}
        </button>
      </div>

      <div class="summary-grid">
        <div class="metric">
          <span>消息总数</span>
          <strong>{{ messages.length }}</strong>
        </div>
        <div class="metric metric-warn">
          <span>未读消息</span>
          <strong>{{ unreadCount }}</strong>
        </div>
      </div>
    </section>

    <section class="list-card">
      <div v-if="!messages.length" class="empty-state">暂无消息，触发预警后会在这里展示。</div>

      <template v-else>
        <div class="message-search-row">
          <label class="search-label" for="message-search-input">检索</label>
          <div class="search-field">
            <input
              id="message-search-input"
              v-model="messageQuery"
              type="search"
              class="message-search-input"
              placeholder="标题、正文、类型、时间…"
              autocomplete="off"
              enterkeyhint="search"
            />
            <button
              v-if="messageQuery.trim()"
              type="button"
              class="search-clear-btn"
              @click="messageQuery = ''"
            >
              清除
            </button>
          </div>
        </div>
        <p v-if="messageQuery.trim()" class="search-hint">
          当前显示 <strong>{{ filteredMessages.length }}</strong> / {{ messages.length }} 条
        </p>

        <div v-if="!filteredMessages.length" class="empty-state filter-empty">无匹配消息，可更换关键词或点击「清除」。</div>

        <div
          v-else
          class="message-list-scroll"
          role="region"
          aria-label="消息列表，可上下滑动查看"
        >
          <div
            v-for="item in filteredMessages"
            :key="item.id"
            class="message-card"
            :class="{ unread: !item.is_read }"
          >
            <div class="title-row">
              <div class="title-wrap">
                <div class="title">{{ item.title }}</div>
                <div class="meta">{{ formatDateTime(item.created_at) }}</div>
              </div>
              <span class="tag" :class="{ read: item.is_read }">{{ item.is_read ? "已读" : "未读" }}</span>
            </div>

            <div class="content">{{ item.content }}</div>

            <div class="footer">
              <span class="type-tag">{{ typeLabel(item.message_type) }}</span>
              <button v-if="!item.is_read" type="button" class="ghost-btn" @click="readMessage(item.id)">标记已读</button>
            </div>
          </div>
        </div>
      </template>
    </section>
  </div>

  <BaseToast :show="toast.show" :title="toast.title" :message="toast.message" :type="toast.type" />
</template>

<script setup lang="ts">
import { computed, inject, onActivated, onMounted, reactive, ref } from "vue";
import BaseToast from "../../components/BaseToast.vue";
import { syncOfficeMessages } from "../../api/office";
import { fetchMyMessages, markMessageRead, type SystemMessage } from "../../api/message";
import { formatDateTime } from "../../utils/format";
import { isOfficeModuleAdmin } from "../../utils/officeAccess";
import { useAuthStore } from "../../stores/auth";
import { useOfficeOverviewStore } from "../../stores/officeOverview";

const messages = ref<SystemMessage[]>([]);
const messageQuery = ref("");
const syncingMessages = ref(false);
const authStore = useAuthStore();
const officeOverviewStore = useOfficeOverviewStore();

const syncUnreadCount = inject<(n: number) => void>("officeSyncUnreadCount", () => {});

const toast = reactive({
  show: false,
  title: "",
  message: "",
  type: "success" as "success" | "warning" | "error"
});

const unreadCount = computed(() => messages.value.filter((item) => !item.is_read).length);

function typeLabel(type: string): string {
  const map: Record<string, string> = {
    low_stock: "低库存预警",
    office_warning: "费用预警",
    system: "系统通知"
  };
  return map[type] || type;
}

const filteredMessages = computed(() => {
  const list = messages.value;
  const q = messageQuery.value.trim();
  if (!q) return list;
  return list.filter((item) => {
    const typeZh = typeLabel(item.message_type);
    const blob = [
      item.title,
      item.content,
      typeZh,
      item.message_type,
      formatDateTime(item.created_at),
      item.is_read ? "已读" : "未读"
    ]
      .filter(Boolean)
      .join(" ");
    return blob.includes(q);
  });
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

async function loadMessages() {
  messages.value = await fetchMyMessages();
  syncUnreadCount(messages.value.filter((item) => !item.is_read).length);
  void officeOverviewStore.refreshRecentMessages(isOfficeModuleAdmin(authStore.user?.roles));
}

async function syncAllMessages() {
  syncingMessages.value = true;
  try {
    const data = await syncOfficeMessages();
    await loadMessages();
    const count = data?.low_stock_item_count ?? 0;
    const cleared = data?.orphan_messages_cleared ?? 0;
    const deptN = data?.dept_warning_count ?? 0;
    const parts: string[] = [];
    if (cleared > 0) {
      parts.push(`已清除 ${cleared} 条无效低库存预警（物品已不在库中）`);
    }
    if (count > 0) {
      parts.push(`已为 ${count} 种低库存物品同步预警`);
    }
    if (deptN > 0) {
      parts.push(`部门人均费用超标预警已处理 ${deptN} 条（含已存在记录的收件人补发）`);
    } else {
      parts.push("本月无新增部门人均超标预警");
    }
    if (!cleared && count === 0 && deptN === 0) {
      parts.length = 0;
      parts.push("低库存与部门超标均无新增；若统计页已超标，请确认仍为当月数据");
    }
    showToast("同步完成", parts.join("；"));
    void officeOverviewStore.refreshMonthlyMetrics();
  } catch (error: any) {
    showToast("同步失败", error?.response?.data?.message || error?.message || "请稍后重试", "error");
  } finally {
    syncingMessages.value = false;
  }
}

async function readMessage(messageId: number) {
  try {
    await markMessageRead(messageId);
    showToast("已标记已读");
    await loadMessages();
  } catch (error: any) {
    showToast("处理失败", error?.response?.data?.message || error?.message || "请稍后重试", "error");
  }
}

onMounted(loadMessages);
onActivated(loadMessages);
</script>

<style scoped>
.stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.summary-card,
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

.summary-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.sync-btn {
  flex-shrink: 0;
  border: none;
  border-radius: 14px;
  padding: 10px 12px;
  font-size: 13px;
  font-weight: 600;
  background: #e0f2fe;
  color: #0369a1;
}

.sync-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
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

.message-search-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.search-label {
  flex-shrink: 0;
  font-size: 13px;
  font-weight: 700;
  color: #475569;
}

.search-field {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;
}

.message-search-input {
  flex: 1;
  min-width: 0;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 10px 14px;
  font-size: 14px;
  color: #0f172a;
  background: #fff;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}

.message-search-input::placeholder {
  color: #94a3b8;
}

.message-search-input:focus {
  outline: none;
  border-color: #38bdf8;
  box-shadow: 0 0 0 3px rgba(14, 165, 233, 0.2);
}

.search-clear-btn {
  flex-shrink: 0;
  border: none;
  border-radius: 12px;
  padding: 8px 12px;
  font-size: 12px;
  font-weight: 700;
  background: #f1f5f9;
  color: #475569;
}

.search-clear-btn:active {
  background: #e2e8f0;
}

.search-hint {
  margin: 0 0 10px;
  font-size: 12px;
  color: #64748b;
}

.search-hint strong {
  color: #0f172a;
}

.empty-state.filter-empty {
  margin-top: 4px;
}

.empty-state {
  border-radius: 18px;
  padding: 16px;
  background: #f8fafc;
  color: #64748b;
  font-size: 13px;
}

.message-list-scroll {
  max-height: min(58vh, 520px);
  overflow-y: auto;
  overflow-x: hidden;
  padding-right: 6px;
  margin-right: -2px;
  scrollbar-gutter: stable;
  -webkit-overflow-scrolling: touch;
}

.message-list-scroll::-webkit-scrollbar {
  width: 8px;
}

.message-list-scroll::-webkit-scrollbar-track {
  background: #f1f5f9;
  border-radius: 999px;
}

.message-list-scroll::-webkit-scrollbar-thumb {
  background: #cbd5e1;
  border-radius: 999px;
}

.message-list-scroll::-webkit-scrollbar-thumb:hover {
  background: #94a3b8;
}

.message-card {
  border-radius: 20px;
  padding: 16px;
  background: #f8fafc;
}

.message-card + .message-card {
  margin-top: 12px;
}

.message-card.unread {
  background: linear-gradient(180deg, #fff7ed, #fff1f2);
  box-shadow: inset 0 0 0 1px rgba(249, 115, 22, 0.12);
}

.title-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.title-wrap {
  min-width: 0;
}

.title {
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.meta {
  margin-top: 6px;
  font-size: 11px;
  color: #94a3b8;
}

.tag {
  flex: 0 0 auto;
  border-radius: 999px;
  padding: 5px 10px;
  background: #fee2e2;
  color: #b91c1c;
  font-size: 11px;
  font-weight: 700;
}

.tag.read {
  background: #e2e8f0;
  color: #475569;
}

.content {
  margin-top: 10px;
  font-size: 13px;
  color: #475569;
  line-height: 1.7;
  white-space: pre-wrap;
}

.footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 12px;
}

.type-tag {
  border-radius: 999px;
  padding: 5px 10px;
  background: #e0f2fe;
  color: #0369a1;
  font-size: 11px;
  font-weight: 700;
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
</style>
