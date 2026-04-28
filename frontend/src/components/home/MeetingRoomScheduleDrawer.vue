<template>
  <transition name="drawer-up">
    <section v-if="show" class="drawer">
      <div class="grabber"></div>
      <div class="drawer-head">
        <div>
          <div class="drawer-kicker">会议室占用</div>
          <h3>{{ roomTitle }}</h3>
          <p>以下为所选日期的预约分布，可横向滑动查看全天。</p>
        </div>
        <button type="button" class="close-btn" @click="emit('close')">关闭</button>
      </div>

      <div class="controls">
        <label class="field">
          <span class="label">日期</span>
          <input v-model="day" type="date" class="input" />
        </label>
        <label class="check">
          <input v-model="includeCancelled" type="checkbox" />
          包含已取消
        </label>
        <button type="button" class="primary-btn" :disabled="loading" @click="loadSchedule">
          {{ loading ? "加载中…" : "刷新" }}
        </button>
      </div>
      <p v-if="error" class="error">{{ error }}</p>

      <p class="gantt-scroll-hint">窄屏可左右滑动查看 0:00–24:00；点击色块查看详情。</p>
      <div class="gantt-scroll" role="region" aria-label="会议室占用甘特图，可横向滚动">
        <div class="gantt-scale">
          <div class="gantt-ruler">
            <span v-for="h in rulerHours" :key="h" class="gantt-tick" :style="{ left: hourLeftPct(h) + '%' }">{{ h }}:00</span>
          </div>
          <div class="gantt-track" :style="{ minHeight: trackMinHeight + 'px' }">
            <div v-for="item in itemsWithLayout" :key="item.id" class="gantt-bar-wrap" :style="{ top: item.top + 'px' }">
              <button
                type="button"
                class="gantt-bar"
                :class="{ cancelled: item.status === 'cancelled' }"
                :style="{ left: item.left + '%', width: item.width + '%' }"
                :title="item.title"
                @click.stop="detailItem = item"
              >
                <div class="gantt-bar-stack">
                  <span class="gantt-line gantt-name">{{ item.borrower_name || "—" }}</span>
                  <span class="gantt-line gantt-dept">{{ item.department_name || "—" }}</span>
                </div>
              </button>
            </div>
          </div>
        </div>
      </div>
      <ul class="legend">
        <li><span class="swatch active" /> 有效预约</li>
        <li><span class="swatch cancelled" /> 已取消（勾选「包含已取消」时显示）</li>
      </ul>
    </section>
  </transition>

  <teleport to="body">
    <div v-if="detailItem" class="mr-gantt-detail-overlay" @click.self="detailItem = null">
      <div class="mr-gantt-detail-sheet" role="dialog" aria-modal="true" aria-labelledby="mr-gantt-detail-title">
        <div id="mr-gantt-detail-title" class="mr-gantt-detail-title">预约详情</div>
        <dl class="mr-gantt-detail-dl">
          <div class="mr-gantt-detail-row">
            <dt>会议室</dt>
            <dd>{{ roomTitle }}</dd>
          </div>
          <div class="mr-gantt-detail-row">
            <dt>借用人</dt>
            <dd>{{ detailItem.borrower_name || "—" }}</dd>
          </div>
          <div class="mr-gantt-detail-row">
            <dt>部门</dt>
            <dd>{{ detailItem.department_name?.trim() || "—" }}</dd>
          </div>
          <div class="mr-gantt-detail-row">
            <dt>借用时段</dt>
            <dd>{{ formatRange(detailItem.start_at, detailItem.end_at) }}</dd>
          </div>
          <div class="mr-gantt-detail-row">
            <dt>提交时间</dt>
            <dd>{{ formatSubmitted(detailItem.submitted_at) }}</dd>
          </div>
          <div class="mr-gantt-detail-row">
            <dt>状态</dt>
            <dd>{{ detailItem.status === "active" ? "有效" : "已取消" }}</dd>
          </div>
        </dl>
        <button type="button" class="mr-gantt-detail-close" @click="detailItem = null">关闭</button>
      </div>
    </div>
  </teleport>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { fetchMeetingDaySchedule, type MeetingDayScheduleItem } from "../../api/meetingRoom";
import { meetingRoomLabelById } from "../../data/meetingRooms";

const props = defineProps<{
  show: boolean;
  roomId: number;
}>();

const emit = defineEmits<{
  close: [];
}>();

const day = ref(todayDateStr());
const includeCancelled = ref(false);
const loading = ref(false);
const error = ref("");
const rows = ref<MeetingDayScheduleItem[]>([]);
const detailItem = ref<MeetingDayScheduleItem | null>(null);

const roomTitle = computed(() => meetingRoomLabelById(props.roomId));

const rulerHours = [0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22];
const rowStep = 40;

function hourLeftPct(h: number): number {
  return (h / 24) * 100;
}

function todayDateStr(): string {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const dd = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${dd}`;
}

interface LayoutRow extends MeetingDayScheduleItem {
  left: number;
  width: number;
  top: number;
  title: string;
}

const trackMinHeight = computed(() => Math.max(120, rows.value.length * rowStep + 32));

const itemsWithLayout = computed<LayoutRow[]>(() => {
  const d = day.value;
  if (!d) return [];
  const parts = d.split("-").map(Number);
  const y = parts[0];
  const mo = parts[1];
  const dd = parts[2];
  const dayStart = new Date(y, mo - 1, dd, 0, 0, 0, 0).getTime();
  const dayEnd = dayStart + 24 * 60 * 60 * 1000;
  const dayMs = dayEnd - dayStart;

  return rows.value.map((item, index) => {
    const s = new Date(item.start_at).getTime();
    const e = new Date(item.end_at).getTime();
    const clipS = Math.max(s, dayStart);
    const clipE = Math.min(e, dayEnd);
    const left = ((clipS - dayStart) / dayMs) * 100;
    const width = Math.max(((clipE - clipS) / dayMs) * 100, 0.35);
    const who = item.borrower_name || "未命名";
    const dept = item.department_name || "未填部门";
    return {
      ...item,
      left,
      width,
      top: index * rowStep,
      title: `${who} · ${dept} · ${formatRange(item.start_at, item.end_at)}`
    };
  });
});

function formatRange(start: string, end: string): string {
  try {
    return `${fmtShort(new Date(start))} — ${fmtShort(new Date(end))}`;
  } catch {
    return `${start} — ${end}`;
  }
}

function formatSubmitted(s: string): string {
  try {
    return fmtShort(new Date(s));
  } catch {
    return s;
  }
}

function fmtShort(d: Date): string {
  const M = String(d.getMonth() + 1).padStart(2, "0");
  const D = String(d.getDate()).padStart(2, "0");
  const h = String(d.getHours()).padStart(2, "0");
  const m = String(d.getMinutes()).padStart(2, "0");
  return `${M}-${D} ${h}:${m}`;
}

async function loadSchedule() {
  error.value = "";
  loading.value = true;
  try {
    rows.value = await fetchMeetingDaySchedule({
      day: day.value,
      room_id: props.roomId,
      include_cancelled: includeCancelled.value
    });
  } catch {
    error.value = "加载失败";
    rows.value = [];
  } finally {
    loading.value = false;
  }
}

watch(
  () => [props.show, props.roomId] as const,
  ([open]) => {
    if (open) {
      day.value = todayDateStr();
      detailItem.value = null;
      void loadSchedule();
    } else {
      detailItem.value = null;
      rows.value = [];
      error.value = "";
    }
  }
);

watch([day, includeCancelled], () => {
  if (props.show) {
    void loadSchedule();
  }
});
</script>

<style scoped>
.drawer {
  position: fixed;
  left: 12px;
  right: 12px;
  bottom: 12px;
  z-index: 85;
  max-height: min(78vh, 640px);
  display: flex;
  flex-direction: column;
  border-radius: 24px;
  padding: 12px 16px 16px;
  background: rgba(255, 255, 255, 0.97);
  box-shadow: 0 22px 44px rgba(15, 23, 42, 0.22);
  backdrop-filter: blur(16px);
}

.grabber {
  width: 42px;
  height: 4px;
  margin: 0 auto 10px;
  border-radius: 999px;
  background: #cbd5e1;
  flex-shrink: 0;
}

.drawer-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  flex-shrink: 0;
}

.drawer-kicker {
  font-size: 11px;
  font-weight: 700;
  color: #64748b;
}

.drawer-head h3 {
  margin: 6px 0 4px;
  font-size: 18px;
  line-height: 1.25;
  color: #0f172a;
}

.drawer-head p {
  margin: 0;
  font-size: 12px;
  color: #64748b;
  line-height: 1.45;
}

.close-btn {
  border: none;
  border-radius: 999px;
  padding: 8px 12px;
  background: #e2e8f0;
  color: #334155;
  font-size: 12px;
  font-weight: 700;
  flex-shrink: 0;
}

.controls {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 10px;
  margin-top: 12px;
  flex-shrink: 0;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.label {
  font-size: 11px;
  font-weight: 600;
  color: #475569;
}

.input {
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 8px 10px;
  font-size: 14px;
  background: #fff;
}

.check {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #475569;
  padding-bottom: 2px;
}

.primary-btn {
  border: none;
  border-radius: 12px;
  padding: 8px 14px;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  font-size: 13px;
  font-weight: 700;
  margin-left: auto;
}

.primary-btn:disabled {
  opacity: 0.65;
}

.error {
  margin: 6px 0 0;
  font-size: 12px;
  color: #b91c1c;
  flex-shrink: 0;
}

.gantt-scroll-hint {
  margin: 8px 0 4px;
  font-size: 11px;
  color: #64748b;
  flex-shrink: 0;
}

.gantt-scroll {
  flex: 1;
  min-height: 140px;
  overflow: auto;
  overscroll-behavior: contain;
  border: 1px solid #e2e8f0;
  border-radius: 16px;
  background: #f8fafc;
}

.gantt-scroll::-webkit-scrollbar {
  width: 8px;
  height: 10px;
}

.gantt-scroll::-webkit-scrollbar-thumb {
  background: #cbd5e1;
  border-radius: 8px;
}

.gantt-scale {
  box-sizing: border-box;
  padding: 10px 8px 12px;
  width: max(1024px, min(1680px, 92vw));
  min-width: max(1024px, min(1680px, 92vw));
}

.gantt-ruler {
  position: relative;
  height: 22px;
  margin-bottom: 6px;
  border-bottom: 1px solid #cbd5e1;
}

.gantt-tick {
  position: absolute;
  transform: translateX(-50%);
  font-size: 10px;
  color: #64748b;
  white-space: nowrap;
}

.gantt-track {
  position: relative;
  padding-top: 4px;
}

.gantt-bar-wrap {
  position: absolute;
  left: 0;
  right: 0;
  height: 36px;
}

.gantt-bar {
  position: absolute;
  top: 2px;
  height: 32px;
  border-radius: 8px;
  border: none;
  margin: 0;
  padding: 2px 6px;
  background: linear-gradient(135deg, #38bdf8, #0284c7);
  color: #fff;
  font: inherit;
  font-size: 10px;
  font-weight: 700;
  display: flex;
  align-items: center;
  overflow: hidden;
  box-shadow: 0 2px 8px rgba(14, 165, 233, 0.35);
  cursor: pointer;
  text-align: left;
  -webkit-tap-highlight-color: transparent;
  appearance: none;
  box-sizing: border-box;
}

.gantt-bar.cancelled {
  background: repeating-linear-gradient(-45deg, #94a3b8, #94a3b8 6px, #cbd5e1 6px, #cbd5e1 12px);
  color: #0f172a;
  box-shadow: none;
}

.gantt-bar-stack {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
  width: 100%;
}

.gantt-line {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  line-height: 1.2;
}

.gantt-dept {
  font-weight: 600;
  opacity: 0.92;
  font-size: 9px;
}

.legend {
  margin: 8px 0 0;
  padding-left: 16px;
  font-size: 11px;
  color: #64748b;
  flex-shrink: 0;
}

.legend li {
  margin-bottom: 2px;
}

.swatch {
  display: inline-block;
  width: 10px;
  height: 10px;
  border-radius: 3px;
  margin-right: 5px;
  vertical-align: middle;
}

.swatch.active {
  background: linear-gradient(135deg, #38bdf8, #0284c7);
}

.swatch.cancelled {
  background: repeating-linear-gradient(-45deg, #94a3b8, #94a3b8 4px, #cbd5e1 4px, #cbd5e1 8px);
}

/* 与 SeatPointDrawer 一致：底部上滑 + 淡入淡出；仅过渡 transform/opacity 避免与 flex 子项一起用 all 发涩 */
.drawer-up-enter-active,
.drawer-up-leave-active {
  transition:
    opacity 0.22s ease,
    transform 0.22s ease;
}

.drawer-up-enter-from,
.drawer-up-leave-to {
  opacity: 0;
  transform: translateY(18px);
}

.drawer-up-enter-to,
.drawer-up-leave-from {
  opacity: 1;
  transform: translateY(0);
}
</style>

<style>
/* teleport 到 body，不受 drawer scoped 限制 */
.mr-gantt-detail-overlay {
  position: fixed;
  inset: 0;
  z-index: 10060;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: rgba(15, 23, 42, 0.5);
}

.mr-gantt-detail-sheet {
  width: 100%;
  max-width: 400px;
  max-height: min(85vh, 520px);
  overflow-y: auto;
  border-radius: 22px;
  padding: 20px 18px 18px;
  background: #fff;
  box-shadow: 0 24px 48px rgba(15, 23, 42, 0.22);
}

.mr-gantt-detail-title {
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}

.mr-gantt-detail-dl {
  margin: 14px 0 0;
  padding: 0;
}

.mr-gantt-detail-row {
  display: grid;
  grid-template-columns: 5.5em 1fr;
  gap: 8px 12px;
  padding: 10px 0;
  border-bottom: 1px solid #f1f5f9;
  font-size: 14px;
}

.mr-gantt-detail-row:last-of-type {
  border-bottom: none;
}

.mr-gantt-detail-row dt {
  margin: 0;
  color: #94a3b8;
  font-weight: 600;
  font-size: 12px;
}

.mr-gantt-detail-row dd {
  margin: 0;
  color: #334155;
  line-height: 1.5;
  word-break: break-word;
}

.mr-gantt-detail-close {
  width: 100%;
  margin-top: 16px;
  border: none;
  border-radius: 14px;
  padding: 10px 14px;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  font-size: 14px;
  font-weight: 700;
}
</style>
