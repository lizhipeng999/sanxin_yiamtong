<template>
  <div class="stack">
    <section class="form-card">
      <div class="section-title">新建预约</div>
      <p class="section-sub">
        与电子工位图会议名称一致：<strong>11F</strong> 会议室；<strong>10F</strong> 1号会议室、2号会议室、3号会议室。借用人为当前登录用户，部门与姓名不可修改；时段以半小时为最小单位。
      </p>

      <label class="field">
        <span class="label">会议室</span>
        <select v-model.number="form.roomId" class="input">
          <optgroup label="11F">
            <option v-for="r in rooms11F" :key="r.id" :value="r.id">{{ r.fullLabel }}</option>
          </optgroup>
          <optgroup label="10F">
            <option v-for="r in rooms10F" :key="r.id" :value="r.id">{{ r.fullLabel }}</option>
          </optgroup>
        </select>
      </label>

      <div class="field">
        <span class="label">借用人</span>
        <div class="readonly">{{ currentUser?.name || "—" }}</div>
      </div>
      <div class="field">
        <span class="label">部门</span>
        <div class="readonly">{{ departmentDisplay }}</div>
      </div>

      <label class="field">
        <span class="label">日期</span>
        <input v-model="form.bookingDate" type="date" class="input" />
      </label>
      <div class="row2">
        <label class="field grow">
          <span class="label">开始时间</span>
          <select v-model="form.startSlot" class="input">
            <option v-for="t in timeSlots" :key="'s' + t" :value="t">{{ t }}</option>
          </select>
        </label>
        <label class="field grow">
          <span class="label">结束时间</span>
          <select v-model="form.endSlot" class="input">
            <option v-for="t in endTimeOptions" :key="'e' + t" :value="t">{{ t }}</option>
          </select>
        </label>
      </div>
      <p v-if="formScheduleLoading" class="hint">正在核对该会议室当日预约…</p>
      <p v-else-if="formConflictHint" class="warn">{{ formConflictHint }}</p>
      <p class="hint">提交后将记录「提交时间」与上述「借用时间段」。若与他人时段重叠，请先更换会议室或调整时间。</p>
      <button type="button" class="primary-btn" :disabled="submitting || !!formConflictHint" @click="onSubmit">
        {{ submitting ? "提交中…" : "提交预约" }}
      </button>
      <p v-if="formError" class="error">{{ formError }}</p>
    </section>

    <section class="query-card">
      <div class="section-title">查询会议预约</div>
      <div class="section-sub">
        默认展示最近记录，卡片列表便于手机滑动查看。可按部门、姓名、提交/借用时间筛选；本人或行政管理员可取消有效预约。
      </div>
      <div class="query-form">
        <input v-model="query.department_name" class="query-input" placeholder="部门（模糊）" />
        <input v-model="query.borrower_name" class="query-input" placeholder="借用人姓名" />

        <div class="query-field-group query-full">
          <div class="query-group-label">提交时间</div>
          <p class="query-group-hint">按您发起预约时系统记录的提交时间筛选；「止」为不包含该时刻。</p>
          <div class="query-datetime-row">
            <label class="query-datetime-cell">
              <span class="query-sublabel">起</span>
              <input v-model="query.submitted_from" type="datetime-local" step="60" class="query-input" />
            </label>
            <label class="query-datetime-cell">
              <span class="query-sublabel">止</span>
              <input v-model="query.submitted_to" type="datetime-local" step="60" class="query-input" />
            </label>
          </div>
        </div>

        <div class="query-field-group query-full">
          <div class="query-group-label">借用时间</div>
          <p class="query-group-hint">按会议室实际占用时段筛选；与列表中「借用」一行对应；「止」为不包含该时刻；步长半小时。</p>
          <div class="query-datetime-row">
            <label class="query-datetime-cell">
              <span class="query-sublabel">起</span>
              <input v-model="query.booking_from" type="datetime-local" step="1800" class="query-input" />
            </label>
            <label class="query-datetime-cell">
              <span class="query-sublabel">止</span>
              <input v-model="query.booking_to" type="datetime-local" step="1800" class="query-input" />
            </label>
          </div>
        </div>

        <label class="query-field-group query-full query-select-label">
          <span class="query-group-label">会议室</span>
          <select v-model.number="query.room_id" class="query-input query-select">
          <option :value="0">全部会议室</option>
          <optgroup label="11F">
            <option v-for="r in rooms11F" :key="'q11-' + r.id" :value="r.id">{{ r.fullLabel }}</option>
          </optgroup>
          <optgroup label="10F">
            <option v-for="r in rooms10F" :key="'q10-' + r.id" :value="r.id">{{ r.fullLabel }}</option>
          </optgroup>
          </select>
        </label>
        <label class="query-check">
          <input v-model="query.include_cancelled" type="checkbox" />
          包含已取消
        </label>
        <button type="button" class="primary-btn small" :disabled="queryLoading" @click="runQuery">
          {{ queryLoading ? "查询中…" : "查询" }}
        </button>
      </div>
      <p v-if="queryError" class="error">{{ queryError }}</p>

      <p class="records-scroll-hint">预约记录较多时，在下方区域内上下滑动查看全部。</p>
      <div v-if="bookings.length" class="records-scroll">
        <div v-for="b in bookings" :key="b.id" class="record-card">
          <div class="record-top">
            <div class="record-title">{{ b.room_name }}</div>
            <span class="record-badge" :class="b.status === 'active' ? 'badge-on' : 'badge-off'">
              {{ b.status === "active" ? "有效" : "已取消" }}
            </span>
          </div>
          <div class="record-sub">借用 {{ formatRange(b.start_at, b.end_at) }}</div>
          <div class="record-sub">
            {{ b.borrower_name || "—" }} · 部门：{{ b.department_name?.trim() || "—" }} · 提交 {{ formatSubmitted(b.submitted_at) }}
          </div>
          <div v-if="b.status === 'active'" class="record-actions">
            <button
              v-if="canCancelBooking(b)"
              type="button"
              class="ghost-btn small"
              @click="onCancel(b.id)"
            >
              取消预约
            </button>
            <span v-else class="record-action-muted">仅预约人或行政管理员可取消</span>
          </div>
        </div>
      </div>
      <div v-else-if="queryTouched && !queryLoading" class="empty-state">暂无会议预约记录</div>
    </section>

    <section class="query-card gantt-section">
      <div class="section-title">单日会议室占用（甘特图）</div>
      <div class="section-sub">选择日期与会议室，查看当天各预约在时间轴上的分布。</div>
      <div class="row2">
        <label class="field grow">
          <span class="label">日期</span>
          <input v-model="gantt.day" type="date" class="input" />
        </label>
        <label class="field grow">
          <span class="label">会议室</span>
          <select v-model.number="gantt.roomId" class="input">
            <optgroup label="11F">
              <option v-for="r in rooms11F" :key="'g11-' + r.id" :value="r.id">{{ r.fullLabel }}</option>
            </optgroup>
            <optgroup label="10F">
              <option v-for="r in rooms10F" :key="'g10-' + r.id" :value="r.id">{{ r.fullLabel }}</option>
            </optgroup>
          </select>
        </label>
      </div>
      <label class="check">
        <input v-model="gantt.include_cancelled" type="checkbox" />
        甘特图中包含已取消（斜线样式）
      </label>
      <button type="button" class="primary-btn small gantt-refresh" :disabled="ganttLoading" @click="loadGantt">
        {{ ganttLoading ? "加载中…" : "刷新甘特图" }}
      </button>
      <p v-if="ganttError" class="error">{{ ganttError }}</p>

      <p class="gantt-scroll-hint">
        时间轴宽度随屏幕变宽（最宽约 1680px，最小 1024px）；窄屏请左右滑动查看 0:00–24:00。点击色块查看预约详情。
      </p>
      <div class="gantt-scroll" role="region" aria-label="会议室占用甘特图，可横向滚动">
        <div class="gantt-scale">
          <div class="gantt-ruler">
            <span v-for="h in rulerHours" :key="h" class="gantt-tick" :style="{ left: hourLeftPct(h) + '%' }">{{ h }}:00</span>
          </div>
          <div class="gantt-track" :style="{ minHeight: ganttTrackMinHeight + 'px' }">
            <div v-for="item in ganttItemsWithLayout" :key="item.id" class="gantt-bar-wrap" :style="{ top: item.top + 'px' }">
              <button
                type="button"
                class="gantt-bar"
                :class="{ cancelled: item.status === 'cancelled' }"
                :style="{ left: item.left + '%', width: item.width + '%' }"
                :title="item.title"
                :aria-label="`预约详情：${item.title}`"
                @click.stop="openGanttDetail(item)"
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
        <li><span class="swatch cancelled" /> 已取消（仅勾选「包含已取消」时显示）</li>
      </ul>
    </section>
  </div>

  <teleport to="body">
    <div v-if="submitSuccessOpen" class="gantt-detail-overlay" @click.self="submitSuccessOpen = false">
      <div
        class="gantt-detail-sheet"
        role="dialog"
        aria-modal="true"
        aria-labelledby="meeting-submit-success-title"
        @click.stop
      >
        <div id="meeting-submit-success-title" class="gantt-detail-title">预约成功</div>
        <p class="submit-success-msg">
          您的会议室预约已提交成功。可在本页下方「查询会议预约」查看最新记录。
        </p>
        <p class="submit-success-detail">
          {{ meetingRoomLabelById(form.roomId) }} · {{ form.bookingDate }}
          {{ form.startSlot }} — {{ form.endSlot }}
        </p>
        <button type="button" class="gantt-detail-close primary-btn small" @click="submitSuccessOpen = false">
          确定
        </button>
      </div>
    </div>
  </teleport>

  <teleport to="body">
    <div v-if="ganttDetailItem" class="gantt-detail-overlay" @click.self="closeGanttDetail">
      <div class="gantt-detail-sheet" role="dialog" aria-modal="true" aria-labelledby="gantt-detail-title">
        <div id="gantt-detail-title" class="gantt-detail-title">预约详情</div>
        <dl class="gantt-detail-dl">
          <div class="gantt-detail-row">
            <dt>会议室</dt>
            <dd>{{ ganttDetailRoomLabel }}</dd>
          </div>
          <div class="gantt-detail-row">
            <dt>借用人</dt>
            <dd>{{ ganttDetailItem.borrower_name || "—" }}</dd>
          </div>
          <div class="gantt-detail-row">
            <dt>部门</dt>
            <dd>{{ ganttDetailItem.department_name?.trim() || "—" }}</dd>
          </div>
          <div class="gantt-detail-row">
            <dt>借用时段</dt>
            <dd>{{ formatRange(ganttDetailItem.start_at, ganttDetailItem.end_at) }}</dd>
          </div>
          <div class="gantt-detail-row">
            <dt>提交时间</dt>
            <dd>{{ formatSubmitted(ganttDetailItem.submitted_at) }}</dd>
          </div>
          <div class="gantt-detail-row">
            <dt>状态</dt>
            <dd>{{ ganttDetailItem.status === "active" ? "有效" : "已取消" }}</dd>
          </div>
        </dl>
        <button type="button" class="gantt-detail-close primary-btn small" @click="closeGanttDetail">关闭</button>
      </div>
    </div>
  </teleport>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import {
  cancelMeetingRoomBooking,
  createMeetingRoomBooking,
  fetchMeetingDaySchedule,
  queryMeetingRoomBookings,
  type MeetingDayScheduleItem,
  type MeetingRoomBooking
} from "../../api/meetingRoom";
import { MEETING_ROOM_OPTIONS, meetingRoomLabelById } from "../../data/meetingRooms";
import { fetchCurrentUser, type CurrentUser } from "../../api/user";
import { isOfficeModuleAdmin } from "../../utils/officeAccess";
import { useAuthStore } from "../../stores/auth";

const rooms11F = MEETING_ROOM_OPTIONS.filter((r) => r.floorLabel === "11F");
const rooms10F = MEETING_ROOM_OPTIONS.filter((r) => r.floorLabel === "10F");

function genHalfHourSlots(): string[] {
  const out: string[] = [];
  for (let h = 7; h <= 22; h++) {
    for (const m of [0, 30]) {
      if (h === 22 && m === 30) break;
      out.push(`${String(h).padStart(2, "0")}:${m === 0 ? "00" : "30"}`);
    }
  }
  return out;
}

const timeSlots = genHalfHourSlots();

const currentUser = ref<CurrentUser | null>(null);
const authStore = useAuthStore();

const departmentDisplay = computed(() => {
  const u = currentUser.value;
  if (!u) return "—";
  return u.department_full_name || u.department_name || (u.department_names?.length ? u.department_names.join("、") : "") || "—";
});

const form = reactive({
  roomId: 1,
  bookingDate: todayDateStr(),
  startSlot: "09:00",
  endSlot: "10:00"
});

const endTimeOptions = computed(() => {
  const idx = timeSlots.indexOf(form.startSlot);
  if (idx < 0) return timeSlots;
  return timeSlots.slice(idx + 1);
});

const submitting = ref(false);
const formError = ref("");
const submitSuccessOpen = ref(false);

/** 当前「新建预约」所选会议室 + 日期下的有效预约（用于时段冲突检测） */
const formPeerDayBookings = ref<MeetingDayScheduleItem[]>([]);
const formScheduleLoading = ref(false);

function intervalOverlapMs(aStart: number, aEnd: number, bStart: number, bEnd: number): boolean {
  return aStart < bEnd && aEnd > bStart;
}

async function loadFormPeerDaySchedule() {
  if (!form.bookingDate || !form.roomId) {
    formPeerDayBookings.value = [];
    return;
  }
  formScheduleLoading.value = true;
  try {
    formPeerDayBookings.value = await fetchMeetingDaySchedule({
      day: form.bookingDate,
      room_id: form.roomId,
      include_cancelled: false
    });
  } catch {
    formPeerDayBookings.value = [];
  } finally {
    formScheduleLoading.value = false;
  }
}

/** 与所选 [开始, 结束) 重叠的有效预约（他人已约） */
const formSlotConflicts = computed(() => {
  if (!form.bookingDate || timeSlots.indexOf(form.endSlot) <= timeSlots.indexOf(form.startSlot)) {
    return [] as MeetingDayScheduleItem[];
  }
  const newStart = new Date(buildBookingIso(form.bookingDate, form.startSlot)).getTime();
  const newEnd = new Date(buildBookingIso(form.bookingDate, form.endSlot)).getTime();
  return formPeerDayBookings.value.filter((b) => {
    if (b.status !== "active") return false;
    const s = new Date(b.start_at).getTime();
    const e = new Date(b.end_at).getTime();
    return intervalOverlapMs(newStart, newEnd, s, e);
  });
});

function formatSlotRangeLabel(isoStart: string, isoEnd: string): string {
  try {
    const a = new Date(isoStart);
    const b = new Date(isoEnd);
    const h0 = String(a.getHours()).padStart(2, "0");
    const m0 = String(a.getMinutes()).padStart(2, "0");
    const h1 = String(b.getHours()).padStart(2, "0");
    const m1 = String(b.getMinutes()).padStart(2, "0");
    return `${h0}:${m0}—${h1}:${m1}`;
  } catch {
    return "";
  }
}

const formConflictHint = computed(() => {
  const list = formSlotConflicts.value;
  if (!list.length) return "";
  const parts = list.map((b) => {
    const who = b.borrower_name || "他人";
    const dept = b.department_name ? `（${b.department_name}）` : "";
    const slot = formatSlotRangeLabel(b.start_at, b.end_at);
    return `${who}${dept} ${slot}`;
  });
  return `该会议室在所选时段已有预约：${parts.join("；")}。请更换会议室或调整开始/结束时间后重试。`;
});

const query = reactive({
  department_name: "",
  borrower_name: "",
  submitted_from: "",
  submitted_to: "",
  booking_from: "",
  booking_to: "",
  room_id: 0,
  include_cancelled: false
});

const queryLoading = ref(false);
const queryError = ref("");
const queryTouched = ref(false);
const bookings = ref<MeetingRoomBooking[]>([]);

const gantt = reactive({
  day: todayDateStr(),
  roomId: 1,
  include_cancelled: false
});
const ganttLoading = ref(false);
const ganttError = ref("");
const ganttRows = ref<MeetingDayScheduleItem[]>([]);

/** 甘特图色块点击后的详情（手机点按、桌面点击，与 title 信息一致） */
const ganttDetailItem = ref<MeetingDayScheduleItem | null>(null);

const ganttDetailRoomLabel = computed(() => meetingRoomLabelById(gantt.roomId));

function openGanttDetail(item: MeetingDayScheduleItem) {
  ganttDetailItem.value = item;
}

function closeGanttDetail() {
  ganttDetailItem.value = null;
}

const rulerHours = [0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22];

function hourLeftPct(h: number): number {
  return (h / 24) * 100;
}

function todayDateStr(): string {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function toLocalDatetimeParam(value: string): string | undefined {
  if (!value || !value.trim()) return undefined;
  // datetime-local -> "YYYY-MM-DDTHH:mm" 补秒，便于后端解析
  const v = value.length === 16 ? `${value}:00` : value;
  return v;
}

function buildBookingIso(dateStr: string, slot: string): string {
  return `${dateStr}T${slot}:00`;
}

async function onSubmit() {
  formError.value = "";
  submitSuccessOpen.value = false;
  if (!form.bookingDate) {
    formError.value = "请选择日期";
    return;
  }
  if (timeSlots.indexOf(form.endSlot) <= timeSlots.indexOf(form.startSlot)) {
    formError.value = "结束时间须晚于开始时间，且至少间隔半小时";
    return;
  }
  if (formSlotConflicts.value.length) {
    formError.value = formConflictHint.value;
    return;
  }
  submitting.value = true;
  try {
    await createMeetingRoomBooking({
      room_id: form.roomId,
      start_at: buildBookingIso(form.bookingDate, form.startSlot),
      end_at: buildBookingIso(form.bookingDate, form.endSlot)
    });
    submitSuccessOpen.value = true;
    await loadFormPeerDaySchedule();
    await runQuery();
    await loadGantt();
  } catch (e: unknown) {
    const raw = extractApiError(e);
    if (raw && (raw.includes("已有他人预约") || raw.includes("冲突"))) {
      formError.value = raw.endsWith("。") || raw.endsWith("试。") ? raw : `${raw}请更换会议室或调整时间段后重试。`;
    } else {
      formError.value = raw || "提交失败，请检查网络或稍后重试。";
    }
    await loadFormPeerDaySchedule();
  } finally {
    submitting.value = false;
  }
}

async function runQuery() {
  queryError.value = "";
  queryLoading.value = true;
  queryTouched.value = true;
  try {
    const params: Parameters<typeof queryMeetingRoomBookings>[0] = {
      department_name: query.department_name || undefined,
      borrower_name: query.borrower_name || undefined,
      submitted_from: toLocalDatetimeParam(query.submitted_from),
      submitted_to: toLocalDatetimeParam(query.submitted_to),
      booking_from: toLocalDatetimeParam(query.booking_from),
      booking_to: toLocalDatetimeParam(query.booking_to),
      include_cancelled: query.include_cancelled,
      limit: 500
    };
    if (query.room_id > 0) params.room_id = query.room_id;
    bookings.value = await queryMeetingRoomBookings(params);
  } catch {
    queryError.value = "查询失败";
    bookings.value = [];
  } finally {
    queryLoading.value = false;
  }
}

function formatRange(start: string, end: string): string {
  try {
    const a = new Date(start);
    const b = new Date(end);
    return `${fmtShort(a)} — ${fmtShort(b)}`;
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

function canCancelBooking(b: MeetingRoomBooking): boolean {
  if (!currentUser.value) return false;
  if (b.user_id === currentUser.value.id) return true;
  return isOfficeModuleAdmin(authStore.user?.roles);
}

async function onCancel(id: number) {
  if (!window.confirm("确定取消该预约？")) return;
  try {
    await cancelMeetingRoomBooking(id);
    await loadFormPeerDaySchedule();
    await runQuery();
    await loadGantt();
  } catch (e: unknown) {
    window.alert(extractApiError(e) || "取消失败");
  }
}

interface GanttLayout extends MeetingDayScheduleItem {
  left: number;
  width: number;
  top: number;
  title: string;
}

const ganttRowStep = 40;

const ganttTrackMinHeight = computed(() => Math.max(120, ganttRows.value.length * ganttRowStep + 32));

const ganttItemsWithLayout = computed<GanttLayout[]>(() => {
  const day = gantt.day;
  if (!day) return [];
  const parts = day.split("-").map(Number);
  const y = parts[0];
  const mo = parts[1];
  const d = parts[2];
  const dayStart = new Date(y, mo - 1, d, 0, 0, 0, 0).getTime();
  const dayEnd = dayStart + 24 * 60 * 60 * 1000;
  const dayMs = dayEnd - dayStart;

  return ganttRows.value.map((item, index) => {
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
      top: index * ganttRowStep,
      title: `${who} · ${dept} · ${formatRange(item.start_at, item.end_at)}`
    };
  });
});

async function loadGantt() {
  ganttError.value = "";
  ganttLoading.value = true;
  try {
    ganttRows.value = await fetchMeetingDaySchedule({
      day: gantt.day,
      room_id: gantt.roomId,
      include_cancelled: gantt.include_cancelled
    });
  } catch {
    ganttError.value = "加载失败";
    ganttRows.value = [];
  } finally {
    ganttLoading.value = false;
  }
}

watch(
  () => form.startSlot,
  () => {
    const si = timeSlots.indexOf(form.startSlot);
    const ei = timeSlots.indexOf(form.endSlot);
    if (ei <= si && si >= 0) {
      form.endSlot = timeSlots[Math.min(si + 1, timeSlots.length - 1)];
    }
  }
);

watch(
  () => [form.roomId, form.bookingDate] as const,
  () => {
    void loadFormPeerDaySchedule();
  },
  { immediate: false }
);

function extractApiError(e: unknown): string | undefined {
  const r = e as { response?: { data?: { detail?: unknown } } };
  const d = r.response?.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => (typeof x === "object" && x && "msg" in x ? String((x as { msg: string }).msg) : JSON.stringify(x))).join("; ");
  return undefined;
}

onMounted(async () => {
  try {
    currentUser.value = await fetchCurrentUser();
  } catch {
    currentUser.value = null;
  }
  await loadFormPeerDaySchedule();
  await runQuery();
  await loadGantt();
});
</script>

<style scoped>
/* 布局与办公「领用登记」页一致：stack + form-card / query-card + 卡片式记录列表 */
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
  margin-bottom: 0;
  font-size: 12px;
  line-height: 1.55;
  color: #64748b;
}

.query-form {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 14px;
  align-items: stretch;
}

.query-input {
  flex: 1;
  min-width: 100px;
  box-sizing: border-box;
  border: 1px solid #dbe4f0;
  border-radius: 16px;
  padding: 12px 14px;
  font-size: 14px;
  background: #f8fafc;
}

.query-field-group {
  flex: 1 1 100%;
  width: 100%;
  min-width: 0;
}

.query-full {
  flex-basis: 100%;
}

.query-group-label {
  display: block;
  font-size: 13px;
  font-weight: 700;
  color: #0f172a;
}

.query-group-hint {
  margin: 4px 0 8px;
  font-size: 11px;
  line-height: 1.5;
  color: #64748b;
}

.query-datetime-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  align-items: end;
}

@media (max-width: 520px) {
  .query-datetime-row {
    grid-template-columns: 1fr;
  }
}

.query-datetime-cell {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.query-datetime-cell .query-input {
  width: 100%;
  flex: none;
}

.query-sublabel {
  font-size: 12px;
  font-weight: 600;
  color: #475569;
}

.query-select-label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex: 1 1 100%;
  width: 100%;
  min-width: 0;
}

.query-select-label .query-select {
  width: 100%;
}

.query-select {
  flex: 1 1 100%;
  min-width: 0;
}

.query-check {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: #475569;
  flex: 1 1 auto;
}

.records-scroll-hint,
.gantt-scroll-hint {
  margin-top: 10px;
  margin-bottom: 0;
  font-size: 12px;
  line-height: 1.5;
  color: #64748b;
}

.records-scroll {
  margin-top: 8px;
  max-height: min(58vh, 520px);
  min-height: 160px;
  overflow-y: scroll;
  overflow-x: hidden;
  -webkit-overflow-scrolling: touch;
  scrollbar-gutter: stable;
  border: 1px solid #e2e8f0;
  border-radius: 16px;
  background: #fff;
  padding: 8px 6px 10px;
}

.records-scroll::-webkit-scrollbar {
  width: 8px;
}

.records-scroll::-webkit-scrollbar-thumb {
  background: #cbd5e1;
  border-radius: 8px;
}

.records-scroll::-webkit-scrollbar-track {
  background: #f1f5f9;
  border-radius: 8px;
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
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.record-title {
  font-size: 15px;
  font-weight: 700;
  color: #0f172a;
  line-height: 1.35;
  min-width: 0;
}

.record-badge {
  flex-shrink: 0;
  border-radius: 999px;
  padding: 5px 8px;
  font-size: 11px;
  font-weight: 700;
}

.record-badge.badge-on {
  background: #dbeafe;
  color: #1d4ed8;
}

.record-badge.badge-off {
  background: #e2e8f0;
  color: #64748b;
}

.record-sub {
  margin-top: 6px;
  font-size: 12px;
  color: #64748b;
  line-height: 1.5;
  word-break: break-word;
}

.record-actions {
  margin-top: 10px;
}

.record-action-muted {
  font-size: 12px;
  color: #94a3b8;
}

.empty-state {
  margin-top: 14px;
  padding: 16px;
  background: #f8fafc;
  border-radius: 16px;
  color: #64748b;
  font-size: 13px;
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

.primary-btn:disabled {
  opacity: 0.6;
}

.form-card > .primary-btn {
  width: 100%;
  margin-top: 4px;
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

.gantt-section .gantt-refresh {
  margin-top: 10px;
}

.gantt-section .row2 {
  margin-top: 12px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 12px;
}

.field.narrow {
  max-width: 220px;
}

.field.grow {
  flex: 1;
  min-width: 0;
}

.label {
  font-size: 12px;
  font-weight: 600;
  color: #475569;
}

.input {
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 10px 12px;
  font-size: 14px;
  background: #fff;
}

.readonly {
  border-radius: 14px;
  padding: 10px 12px;
  background: #f1f5f9;
  color: #334155;
  font-size: 14px;
}

.row2 {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.hint {
  margin: 0 0 10px;
  font-size: 12px;
  color: #64748b;
}

.check {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: #475569;
  margin: 10px 0 0;
}

.warn {
  margin: 0 0 10px;
  padding: 10px 12px;
  border-radius: 14px;
  background: #fff7ed;
  border: 1px solid #fdba74;
  font-size: 13px;
  line-height: 1.55;
  color: #9a3412;
}

.error {
  margin: 8px 0 0;
  font-size: 13px;
  color: #b91c1c;
}

.muted {
  margin: 10px 0 0;
  font-size: 13px;
  color: #94a3b8;
}

.gantt-scroll {
  margin-top: 8px;
  width: 100%;
  max-width: 100%;
  overflow-x: auto;
  overflow-y: hidden;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior-x: contain;
  border: 1px solid #e2e8f0;
  border-radius: 16px;
  background: #f8fafc;
}

.gantt-scroll::-webkit-scrollbar {
  height: 10px;
}

.gantt-scroll::-webkit-scrollbar-thumb {
  background: #cbd5e1;
  border-radius: 8px;
}

.gantt-scroll::-webkit-scrollbar-track {
  background: #e2e8f0;
  border-radius: 8px;
}

.gantt-scale {
  box-sizing: border-box;
  padding: 10px 8px 12px;
  /* 大屏拉长时间轴；小屏不低于 1024px，避免挤在一起，不足时横向滚动 */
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

.gantt-bar:active {
  filter: brightness(0.95);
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
  margin: 10px 0 0;
  padding-left: 18px;
  font-size: 12px;
  color: #64748b;
}

.legend li {
  margin-bottom: 4px;
}

.swatch {
  display: inline-block;
  width: 12px;
  height: 12px;
  border-radius: 4px;
  margin-right: 6px;
  vertical-align: middle;
}

.swatch.active {
  background: linear-gradient(135deg, #38bdf8, #0284c7);
}

.swatch.cancelled {
  background: repeating-linear-gradient(-45deg, #94a3b8, #94a3b8 4px, #cbd5e1 4px, #cbd5e1 8px);
}

/* 甘特图预约详情：点按色块打开，与桌面 title 信息一致 */
.gantt-detail-overlay {
  position: fixed;
  inset: 0;
  z-index: 10050;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: rgba(15, 23, 42, 0.5);
}

.gantt-detail-sheet {
  width: 100%;
  max-width: 400px;
  max-height: min(85vh, 520px);
  overflow-y: auto;
  border-radius: 22px;
  padding: 20px 18px 18px;
  background: #fff;
  box-shadow: 0 24px 48px rgba(15, 23, 42, 0.22);
}

.gantt-detail-title {
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}

.gantt-detail-dl {
  margin: 14px 0 0;
  padding: 0;
}

.gantt-detail-row {
  display: grid;
  grid-template-columns: 5.5em 1fr;
  gap: 8px 12px;
  padding: 10px 0;
  border-bottom: 1px solid #f1f5f9;
  font-size: 14px;
}

.gantt-detail-row:last-of-type {
  border-bottom: none;
}

.gantt-detail-row dt {
  margin: 0;
  color: #94a3b8;
  font-weight: 600;
  font-size: 12px;
}

.gantt-detail-row dd {
  margin: 0;
  color: #334155;
  line-height: 1.5;
  word-break: break-word;
}

.gantt-detail-close {
  width: 100%;
  margin-top: 16px;
}

.submit-success-msg {
  margin: 12px 0 0;
  font-size: 14px;
  line-height: 1.6;
  color: #334155;
}

.submit-success-detail {
  margin: 10px 0 0;
  font-size: 13px;
  line-height: 1.55;
  color: #64748b;
}
</style>
