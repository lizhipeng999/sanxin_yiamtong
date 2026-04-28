<template>
  <Teleport to="body">
    <transition name="desk-drawer-pop" @after-enter="scheduleLayout" @after-leave="onDeskPopAfterLeave">
      <div
        v-if="point"
        ref="wrapRef"
        class="desk-pop-surface"
        :class="{ 'desk-pop-surface--mobile-sheet': useBottomSheetLayout }"
        :style="floatingStyle"
        role="dialog"
        aria-modal="false"
      >
        <div ref="innerRef" class="desk-pop">
      <div class="desk-pop-head">
        <div class="desk-pop-title-row">
          <span class="desk-pop-name">{{ point.name }}</span>
          <button type="button" class="desk-pop-close" @click="$emit('close')">关闭</button>
        </div>
        <div v-if="profile || statusLabel" class="desk-pop-person-row">
          <span v-if="profile" class="desk-pop-person-name">{{ profile.name || "未命名" }}</span>
          <span v-if="statusLabel" class="status-tag desk-pop-status-inline" :class="statusClass">{{ statusLabel }}</span>
        </div>
      </div>

      <div v-if="profile" class="desk-pop-body">
        <div class="desk-pop-line">
          <span class="k">部门</span>{{ profile.department_full_name || profile.department_name || "未设置" }}
        </div>
        <div class="desk-pop-line"><span class="k">职位</span>{{ profile.position || "未设置" }}</div>
        <div class="desk-pop-line"><span class="k">干部</span>{{ cadreLabel(profile.cadre) }}</div>
        <div class="desk-pop-line"><span class="k">党员</span>{{ partyLabel(profile.political_affiliation) }}</div>
        <div class="desk-pop-line desk-pop-line-full">
          <span class="k">内线</span>{{ profile.internal_phone || "未登记" }}
        </div>
      </div>
      <div v-else class="desk-pop-empty">
        <div class="desk-pop-empty-title">暂无人员绑定</div>
        <p class="desk-pop-empty-sub">
          {{
            canEditSeatBinding
              ? "可在下方输入姓名或钉钉 UserID 绑定（姓名须与系统一致）。"
              : "请联系行政管理员在工位分配中完成绑定。"
          }}
        </p>
      </div>

      <section v-if="canEditSeatBinding" class="desk-pop-bind">
        <div class="bind-row">
          <input
            v-model.trim="bindQuery"
            type="text"
            class="bind-input"
            placeholder="姓名或钉钉 UserID"
            @keydown.enter.prevent="submitBindQuery"
          />
          <button type="button" class="bind-go" :disabled="bindBusy" @click="submitBindQuery">
            {{ bindBusy ? "…" : "绑定" }}
          </button>
        </div>
        <p v-if="bindError" class="bind-err">{{ bindError }}</p>
        <button v-if="profile" type="button" class="bind-unbind" :disabled="bindBusy" @click="unbindSeat">解除绑定</button>
      </section>
        </div>
      </div>
    </transition>
  </Teleport>

  <Teleport to="body">
    <div v-if="namePickOpen" class="seat-name-modal-mask" @click.self="closeNamePick">
      <div class="seat-name-modal" role="dialog" aria-modal="true" aria-labelledby="seat-name-modal-title">
        <div id="seat-name-modal-title" class="seat-name-modal-title">发现多名同名人员</div>
        <p class="seat-name-modal-sub">请选择与工位对应的一名人员后再绑定。</p>
        <ul class="seat-name-list">
          <li v-for="u in namePickCandidates" :key="u.id" class="seat-name-item">
            <button type="button" class="seat-name-pick" @click="confirmPickUser(u)">
              <span class="seat-name-line1">{{ u.name }}</span>
              <span class="seat-name-line2">{{ deptLine(u) }} ｜ {{ u.position || "未设置职位" }}</span>
              <span class="seat-name-line3 mono">钉钉：{{ u.ding_userid }}</span>
            </button>
          </li>
        </ul>
        <button type="button" class="seat-name-cancel" @click="closeNamePick">取消</button>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import type { SeatMapPoint } from "../../data/seatMapDemo";
import { putSeatAssignment, deleteSeatAssignment } from "../../api/seatAssignment";
import { fetchUsersByNames, fetchUsersByDingUserids, type CurrentUser } from "../../api/user";

const props = withDefaults(
  defineProps<{
    point: SeatMapPoint | null;
    profile: (CurrentUser & { hotline: string; taskInfo: string }) | null;
    canEditSeatBinding?: boolean;
    maintenanceDeskBrief?: { label: string; kind: "it" | "daily" | "both" } | null;
    /** 工位标签中心在视口中的像素坐标（clientX/clientY 体系） */
    anchorCenterViewport: { x: number; y: number } | null;
  }>(),
  { canEditSeatBinding: false, maintenanceDeskBrief: null, anchorCenterViewport: null }
);

const emit = defineEmits<{
  close: [];
  seatAssignmentUpdated: [];
}>();

const wrapRef = ref<HTMLElement | null>(null);
const innerRef = ref<HTMLElement | null>(null);
const floatingStyle = ref<Record<string, string>>({ display: "none" });
const bindQuery = ref("");
const bindBusy = ref(false);
const bindError = ref("");
const namePickOpen = ref(false);
const namePickCandidates = ref<CurrentUser[]>([]);
const useBottomSheetLayout = ref(false);
let bottomSheetMql: MediaQueryList | null = null;

const PAD = 8;
const GAP = 8;
const BADGE_HALF = 9;

function applyBottomSheetMedia() {
  if (typeof window === "undefined") {
    return;
  }
  // 手机/触控设备使用固定底部抽屉，避免浮动锚点在移动端被画布层抢占触摸
  useBottomSheetLayout.value = window.matchMedia("(max-width: 768px), (pointer: coarse)").matches;
}

watch(
  () => props.point?.id,
  () => {
    bindQuery.value = "";
    bindError.value = "";
    bindBusy.value = false;
    namePickOpen.value = false;
    namePickCandidates.value = [];
  }
);

function deptLine(u: CurrentUser): string {
  return (u.department_full_name || u.department_name || "未设置部门").trim();
}

function closeNamePick() {
  namePickOpen.value = false;
  namePickCandidates.value = [];
}

const statusLabel = computed(() => {
  if (!props.point) return "";
  if (props.point.type === "desk" && props.maintenanceDeskBrief) {
    return props.maintenanceDeskBrief.label;
  }
  const map = {
    normal: "状态正常",
    warning: "重点关注",
    repair: "维修中",
    empty: "空置"
  } as const;
  return map[props.point.status];
});

const statusClass = computed(() => {
  if (!props.point) return "";
  if (props.point.type === "desk" && props.maintenanceDeskBrief) {
    return `status-maint-${props.maintenanceDeskBrief.kind}`;
  }
  return `status-${props.point.status}`;
});

function cadreLabel(raw: string | null | undefined): string {
  const text = String(raw || "").trim();
  if (!text) return "否";
  const normalized = text.toLowerCase();
  if (["是", "y", "yes", "true", "1"].includes(normalized)) return "是";
  if (["否", "n", "no", "false", "0"].includes(normalized)) return "否";
  if (text.includes("干部")) return "是";
  return text;
}

function partyLabel(raw: string | null | undefined): string {
  const text = String(raw || "").trim();
  if (!text) return "否";
  const normalized = text.toLowerCase();
  if (["是", "y", "yes", "true", "1"].includes(normalized)) return "是";
  if (["否", "n", "no", "false", "0"].includes(normalized)) return "否";
  if (text.includes("党员")) return "是";
  return text;
}

function onDeskPopAfterLeave() {
  floatingStyle.value = { display: "none" };
}

function layoutPopover() {
  if (!props.point) {
    return;
  }
  const wrap = wrapRef.value;
  const inner = innerRef.value;
  if (!wrap || !inner) {
    floatingStyle.value = { display: "none" };
    return;
  }

  if (useBottomSheetLayout.value) {
    floatingStyle.value = {
      display: "block",
      visibility: "visible",
      position: "fixed",
      left: "12px",
      right: "12px",
      bottom: "12px",
      top: "auto",
      zIndex: "120"
    };
    if (ro && inner) {
      ro.disconnect();
      ro.observe(inner);
    }
    return;
  }

  const ax = props.anchorCenterViewport?.x;
  const ay = props.anchorCenterViewport?.y;
  if (ax == null || ay == null) {
    floatingStyle.value = { display: "none" };
    return;
  }

  wrap.style.display = "block";
  wrap.style.visibility = "hidden";
  wrap.style.position = "fixed";
  wrap.style.left = "-9999px";
  wrap.style.top = "0";

  const w = inner.offsetWidth || 260;
  const h = inner.offsetHeight || 120;

  const vw = window.innerWidth;
  const vh = window.innerHeight;

  let left = ax - w / 2;
  let top = ay + BADGE_HALF + GAP;

  left = Math.min(Math.max(left, PAD), vw - w - PAD);

  if (top + h > vh - PAD) {
    top = ay - BADGE_HALF - GAP - h;
  }
  top = Math.min(Math.max(top, PAD), vh - h - PAD);

  floatingStyle.value = {
    display: "block",
    visibility: "visible",
    position: "fixed",
    left: `${left}px`,
    top: `${top}px`,
    zIndex: "120"
  };

  if (ro && inner) {
    ro.disconnect();
    ro.observe(inner);
  }
}

let ro: ResizeObserver | null = null;

function scheduleLayout() {
  void nextTick(() => layoutPopover());
}

watch(
  () => [props.point?.id, props.anchorCenterViewport?.x, props.anchorCenterViewport?.y, props.profile?.id, useBottomSheetLayout.value],
  scheduleLayout
);

function onBottomSheetMediaChange() {
  applyBottomSheetMedia();
  scheduleLayout();
}

onMounted(() => {
  applyBottomSheetMedia();
  bottomSheetMql = window.matchMedia("(max-width: 768px), (pointer: coarse)");
  if (typeof bottomSheetMql.addEventListener === "function") {
    bottomSheetMql.addEventListener("change", onBottomSheetMediaChange);
  } else {
    bottomSheetMql.addListener(onBottomSheetMediaChange);
  }
  window.addEventListener("resize", scheduleLayout);
  ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(() => scheduleLayout()) : null;
  void nextTick(() => {
    if (innerRef.value && ro) {
      ro.observe(innerRef.value);
    }
    scheduleLayout();
  });
});

onBeforeUnmount(() => {
  if (bottomSheetMql) {
    if (typeof bottomSheetMql.removeEventListener === "function") {
      bottomSheetMql.removeEventListener("change", onBottomSheetMediaChange);
    } else {
      bottomSheetMql.removeListener(onBottomSheetMediaChange);
    }
  }
  bottomSheetMql = null;
  window.removeEventListener("resize", scheduleLayout);
  ro?.disconnect();
  ro = null;
});

async function assignDingUserid(dingUserid: string) {
  if (!props.point || props.point.type !== "desk") return;
  bindBusy.value = true;
  bindError.value = "";
  try {
    const res = await putSeatAssignment(props.point.id, dingUserid);
    if (!res.success) {
      bindError.value = res.message || "绑定失败";
      return;
    }
    bindQuery.value = "";
    closeNamePick();
    emit("seatAssignmentUpdated");
  } catch {
    bindError.value = "绑定失败，请检查网络或权限";
  } finally {
    bindBusy.value = false;
  }
}

async function submitBindQuery() {
  if (!props.point || props.point.type !== "desk") return;
  const q = bindQuery.value.trim();
  if (!q) {
    bindError.value = "请输入姓名或钉钉 UserID";
    return;
  }
  bindBusy.value = true;
  bindError.value = "";
  try {
    const byDing = await fetchUsersByDingUserids([q]);
    if (byDing.length === 1) {
      await assignDingUserid(byDing[0].ding_userid);
      return;
    }
    const byName = await fetchUsersByNames([q]);
    if (byName.length === 0) {
      bindError.value = "未找到该人员";
      return;
    }
    if (byName.length === 1) {
      await assignDingUserid(byName[0].ding_userid);
      return;
    }
    namePickCandidates.value = byName;
    namePickOpen.value = true;
  } catch {
    bindError.value = "查询失败";
  } finally {
    bindBusy.value = false;
  }
}

async function confirmPickUser(u: CurrentUser) {
  const ding = u.ding_userid?.trim();
  if (!ding) {
    bindError.value = "缺少钉钉 UserID";
    return;
  }
  await assignDingUserid(ding);
}

async function unbindSeat() {
  if (!props.point || props.point.type !== "desk") return;
  if (!window.confirm("确定解除该工位的人员绑定？")) return;
  bindBusy.value = true;
  bindError.value = "";
  try {
    const res = await deleteSeatAssignment(props.point.id);
    if (!res.success) {
      bindError.value = res.message || "解除失败";
      return;
    }
    emit("seatAssignmentUpdated");
  } catch {
    bindError.value = "解除失败";
  } finally {
    bindBusy.value = false;
  }
}
</script>

<style scoped>
.desk-pop-surface {
  pointer-events: auto;
  transform-origin: top center;
}

.desk-pop-surface--mobile-sheet {
  transform-origin: bottom center;
}

.desk-pop {
  width: min(288px, calc(100vw - 16px));
  max-height: min(52vh, 380px);
  overflow: auto;
  border-radius: 12px;
  padding: 8px 10px 10px;
  background: rgba(255, 255, 255, 0.97);
  box-shadow: 0 12px 28px rgba(15, 23, 42, 0.22);
  border: 1px solid rgba(148, 163, 184, 0.35);
  backdrop-filter: blur(10px);
}

.desk-pop-surface--mobile-sheet .desk-pop {
  width: 100%;
  max-height: min(62vh, 520px);
  overflow: auto;
  backdrop-filter: none;
}

.desk-pop-head {
  margin-bottom: 6px;
}

.desk-pop-title-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}

.desk-pop-name {
  font-size: 14px;
  font-weight: 800;
  color: #0f172a;
  line-height: 1.25;
  word-break: break-word;
}

.desk-pop-person-row {
  margin-top: 6px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.desk-pop-person-name {
  font-size: 16px;
  font-weight: 800;
  color: #0f172a;
  line-height: 1.25;
  word-break: break-word;
}

.desk-pop-close {
  flex-shrink: 0;
  border: none;
  border-radius: 8px;
  padding: 4px 8px;
  font-size: 11px;
  font-weight: 700;
  background: #e2e8f0;
  color: #334155;
  cursor: pointer;
}

.desk-pop-status-inline {
  flex-shrink: 0;
}

.status-tag {
  display: inline-block;
  border-radius: 999px;
  padding: 3px 8px;
  font-size: 10px;
  font-weight: 700;
}

.status-normal {
  background: #dcfce7;
  color: #047857;
}
.status-warning {
  background: #ffedd5;
  color: #c2410c;
}
.status-repair {
  background: #fee2e2;
  color: #b91c1c;
}
.status-empty {
  background: #e2e8f0;
  color: #475569;
}
.status-maint-it {
  background: #fef9c3;
  color: #854d0e;
}
.status-maint-daily {
  background: #f3e8ff;
  color: #6b21a8;
}
.status-maint-both {
  background: #fee2e2;
  color: #991b1b;
}

.desk-pop-body {
  padding-top: 4px;
  border-top: 1px solid #e2e8f0;
}

.desk-pop-line {
  font-size: 11px;
  font-weight: 600;
  color: #0f172a;
  line-height: 1.35;
  margin-top: 3px;
  word-break: break-word;
}

.desk-pop-line-full {
  margin-top: 4px;
}

.k {
  display: inline-block;
  min-width: 2.5em;
  margin-right: 4px;
  color: #64748b;
  font-weight: 600;
}

.desk-pop-empty {
  padding-top: 4px;
  border-top: 1px solid #e2e8f0;
}

.desk-pop-empty-title {
  font-size: 12px;
  font-weight: 800;
  color: #1e3a8a;
}

.desk-pop-empty-sub {
  margin: 4px 0 0;
  font-size: 10px;
  line-height: 1.45;
  color: #64748b;
}

.desk-pop-bind {
  margin-top: 8px;
  padding-top: 6px;
  border-top: 1px solid #e2e8f0;
}

.bind-row {
  display: flex;
  gap: 6px;
  align-items: center;
}

.bind-input {
  flex: 1;
  min-width: 0;
  height: 28px;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 0 8px;
  font-size: 11px;
}

.bind-go {
  flex-shrink: 0;
  border: none;
  border-radius: 8px;
  height: 28px;
  padding: 0 10px;
  font-size: 11px;
  font-weight: 700;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  cursor: pointer;
}

.bind-go:disabled {
  opacity: 0.6;
}

.bind-err {
  margin: 4px 0 0;
  font-size: 10px;
  color: #b91c1c;
}

.bind-unbind {
  margin-top: 6px;
  width: 100%;
  border: 1px solid #fecaca;
  border-radius: 8px;
  height: 26px;
  font-size: 11px;
  font-weight: 700;
  background: #fff1f2;
  color: #b91c1c;
  cursor: pointer;
}

.bind-unbind:disabled {
  opacity: 0.55;
}
</style>

<style>
/* 与 SeatMapHero 消防抽屉 `drawer-up` 同节奏：opacity + translateY */
.desk-drawer-pop-enter-active,
.desk-drawer-pop-leave-active {
  transition: opacity 0.22s ease, transform 0.22s ease;
}

.desk-drawer-pop-enter-from,
.desk-drawer-pop-leave-to {
  opacity: 0;
  transform: translateY(18px);
}

.seat-name-modal-mask {
  position: fixed;
  inset: 0;
  z-index: 10070;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: rgba(15, 23, 42, 0.45);
}

.seat-name-modal {
  width: 100%;
  max-width: 420px;
  max-height: min(80vh, 520px);
  overflow-y: auto;
  border-radius: 20px;
  padding: 18px 16px 16px;
  background: #fff;
  box-shadow: 0 24px 48px rgba(15, 23, 42, 0.22);
}

.seat-name-modal-title {
  font-size: 17px;
  font-weight: 700;
  color: #0f172a;
}

.seat-name-modal-sub {
  margin: 8px 0 12px;
  font-size: 12px;
  line-height: 1.55;
  color: #64748b;
}

.seat-name-list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.seat-name-item + .seat-name-item {
  margin-top: 8px;
}

.seat-name-pick {
  width: 100%;
  text-align: left;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 12px 12px;
  background: #f8fafc;
  cursor: pointer;
  font: inherit;
}

.seat-name-pick:hover {
  border-color: #93c5fd;
  background: #eff6ff;
}

.seat-name-line1 {
  display: block;
  font-size: 15px;
  font-weight: 700;
  color: #0f172a;
}

.seat-name-line2 {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: #475569;
  line-height: 1.45;
}

.seat-name-line3 {
  display: block;
  margin-top: 4px;
  font-size: 11px;
  color: #64748b;
}

.seat-name-cancel {
  width: 100%;
  margin-top: 14px;
  border: none;
  border-radius: 12px;
  padding: 10px 12px;
  background: #e2e8f0;
  color: #334155;
  font-size: 13px;
  font-weight: 700;
}

.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}
</style>
