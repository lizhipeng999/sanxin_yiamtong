<template>
  <transition name="drawer-up">
    <section v-if="point" class="drawer">
      <div class="grabber"></div>
      <div class="drawer-head">
        <div>
          <div v-if="point.type !== 'desk'" class="point-type">{{ pointTypeLabel }}</div>
          <h3>{{ point.name }}</h3>
          <p v-if="point.type !== 'desk' && pointSubtitle">{{ pointSubtitle }}</p>
        </div>
        <button class="close-btn" @click="$emit('close')">关闭</button>
      </div>

      <div class="status-row">
        <span class="status-tag" :class="statusClass">{{ statusLabel }}</span>
        <span v-if="point.type !== 'desk' && ownerLabel" class="owner-tag">责任人：{{ ownerLabel }}</span>
      </div>

      <div v-if="point.type !== 'desk' && point.description" class="description">{{ point.description }}</div>

      <section v-if="profile && point.type === 'desk'" class="profile-card">
        <div class="profile-name profile-name-line">{{ profile.name || "未命名" }}</div>

        <div class="info-grid">
          <div class="info-item">
            <span class="info-k">部门：</span>{{ profile.department_full_name || profile.department_name || "未设置" }}
          </div>
          <div class="info-item">
            <span class="info-k">职位：</span>{{ profile.position || "未设置" }}
          </div>
          <div class="info-item">
            <span class="info-k">是否干部：</span>{{ cadreLabel(profile.cadre) }}
          </div>
          <div class="info-item">
            <span class="info-k">是否党员：</span>{{ partyLabel(profile.political_affiliation) }}
          </div>
          <div class="info-item info-item-full">
            <span class="info-k">内线电话：</span>{{ profile.internal_phone || "未登记" }}
          </div>
        </div>
      </section>
      <section v-else-if="point.type === 'desk'" class="profile-empty">
        <div class="profile-empty-title">暂时无员工绑定</div>
        <div class="profile-empty-sub">
          {{
            canEditSeatBinding
              ? "该工位当前未绑定人员。您可在下方输入姓名或钉钉 UserID 完成绑定（姓名须与系统一致；重名需选择具体人员）。"
              : "该工位当前未绑定人员信息，请联系行政管理员在工位分配中完成绑定。"
          }}
        </div>
      </section>

      <section v-if="point.type === 'desk' && canEditSeatBinding" class="seat-bind">
        <div class="seat-bind-title">工位人员绑定</div>
        <div class="seat-bind-row">
          <input v-model.trim="bindQuery" type="text" class="seat-bind-input" placeholder="姓名或钉钉 UserID" @keydown.enter.prevent="submitBindQuery" />
          <button type="button" class="seat-bind-submit" :disabled="bindBusy" @click="submitBindQuery">
            {{ bindBusy ? "处理中…" : "查询并绑定" }}
          </button>
        </div>
        <p v-if="bindError" class="seat-bind-error">{{ bindError }}</p>
        <button v-if="profile && point.type === 'desk'" type="button" class="seat-bind-unbind" :disabled="bindBusy" @click="unbindSeat">解除绑定</button>
      </section>

      <div v-if="point.type !== 'desk' && point.actions?.length" class="action-list">
        <button
          v-for="action in point.actions"
          :key="action.id"
          class="action-btn"
          :class="{ emphasis: action.emphasis }"
          @click="$emit('action', action)"
        >
          {{ action.label }}
        </button>
      </div>
    </section>
  </transition>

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
import { computed, ref, watch } from "vue";
import type { SeatMapAction, SeatMapPoint } from "../../data/seatMapDemo";
import { putSeatAssignment, deleteSeatAssignment } from "../../api/seatAssignment";
import { fetchUsersByNames, fetchUsersByDingUserids, type CurrentUser } from "../../api/user";

const props = withDefaults(
  defineProps<{
    point: SeatMapPoint | null;
    profile: (CurrentUser & { hotline: string; taskInfo: string }) | null;
    canEditSeatBinding?: boolean;
    /** 与首页维修 seat-overlay 联动：未评价结案前展示 */
    maintenanceDeskBrief?: { label: string; kind: "it" | "daily" | "both" } | null;
  }>(),
  { canEditSeatBinding: false, maintenanceDeskBrief: null }
);

const emit = defineEmits<{
  close: [];
  action: [action: SeatMapAction];
  seatAssignmentUpdated: [];
}>();

const bindQuery = ref("");
const bindBusy = ref(false);
const bindError = ref("");
const namePickOpen = ref(false);
const namePickCandidates = ref<CurrentUser[]>([]);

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
    bindError.value = "绑定失败，请检查网络或权限（需行政/系统管理员）";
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
      bindError.value = "未找到该人员：请核对钉钉 UserID，或输入与系统完全一致的姓名。";
      return;
    }
    if (byName.length === 1) {
      await assignDingUserid(byName[0].ding_userid);
      return;
    }
    namePickCandidates.value = byName;
    namePickOpen.value = true;
  } catch {
    bindError.value = "查询失败，请稍后重试";
  } finally {
    bindBusy.value = false;
  }
}

async function confirmPickUser(u: CurrentUser) {
  const ding = u.ding_userid?.trim();
  if (!ding) {
    bindError.value = "所选人员缺少钉钉 UserID";
    return;
  }
  await assignDingUserid(ding);
}

async function unbindSeat() {
  if (!props.point || props.point.type !== "desk") return;
  if (!window.confirm("确定解除该工位的人员绑定？")) {
    return;
  }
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
    bindError.value = "解除失败，请检查权限（需行政/系统管理员）";
  } finally {
    bindBusy.value = false;
  }
}

const pointTypeLabel = computed(() => {
  if (!props.point) {
    return "";
  }
  const map = {
    desk: "工位点位",
    device: "设备点位",
    area: "区域入口"
  } as const;
  return map[props.point.type];
});

const statusLabel = computed(() => {
  if (!props.point) {
    return "";
  }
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
  if (!props.point) {
    return "";
  }
  if (props.point.type === "desk" && props.maintenanceDeskBrief) {
    return `status-maint-${props.maintenanceDeskBrief.kind}`;
  }
  return `status-${props.point.status}`;
});

const pointSubtitle = computed(() => {
  if (!props.point) {
    return "";
  }
  return props.point.subtitle || "";
});

const ownerLabel = computed(() => {
  if (props.point?.type === "desk") {
    return "";
  }
  return props.point?.owner || "";
});

function cadreLabel(raw: string | null | undefined): string {
  const text = String(raw || "").trim();
  if (!text) {
    return "否";
  }
  const normalized = text.toLowerCase();
  if (["是", "y", "yes", "true", "1"].includes(normalized)) {
    return "是";
  }
  if (["否", "n", "no", "false", "0"].includes(normalized)) {
    return "否";
  }
  if (text.includes("干部")) {
    return "是";
  }
  return text;
}

function partyLabel(raw: string | null | undefined): string {
  const text = String(raw || "").trim();
  if (!text) {
    return "否";
  }
  const normalized = text.toLowerCase();
  if (["是", "y", "yes", "true", "1"].includes(normalized)) {
    return "是";
  }
  if (["否", "n", "no", "false", "0"].includes(normalized)) {
    return "否";
  }
  if (text.includes("党员")) {
    return "是";
  }
  return "否";
}
</script>

<style scoped>
.drawer {
  position: fixed;
  left: 12px;
  right: 12px;
  bottom: 12px;
  z-index: 80;
  border-radius: 24px;
  padding: 12px 16px 18px;
  background: rgba(255, 255, 255, 0.96);
  box-shadow: 0 22px 44px rgba(15, 23, 42, 0.22);
  backdrop-filter: blur(16px);
}

.grabber {
  width: 42px;
  height: 4px;
  margin: 0 auto 12px;
  border-radius: 999px;
  background: #cbd5e1;
}

.drawer-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.point-type {
  font-size: 11px;
  font-weight: 700;
  color: #64748b;
}

.drawer-head h3 {
  margin: 8px 0 4px;
  font-size: 20px;
  line-height: 1.2;
  color: #0f172a;
}

.drawer-head p {
  margin: 0;
  font-size: 13px;
  color: #64748b;
}

.close-btn {
  border: none;
  border-radius: 999px;
  padding: 8px 12px;
  background: #e2e8f0;
  color: #334155;
  font-size: 12px;
  font-weight: 700;
}

.status-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 14px;
}

.status-tag,
.owner-tag {
  border-radius: 999px;
  padding: 6px 10px;
  font-size: 11px;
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

.owner-tag {
  background: #eff6ff;
  color: #1d4ed8;
}

.description {
  margin-top: 14px;
  font-size: 13px;
  line-height: 1.65;
  color: #475569;
}

.profile-card {
  margin-top: 14px;
  border-radius: 20px;
  padding: 14px;
  background: linear-gradient(135deg, #eff6ff, #f8fafc);
  box-shadow: inset 0 0 0 1px rgba(37, 99, 235, 0.08);
}

.profile-name {
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}

.profile-name-line {
  display: block;
  margin: 0;
  line-height: 1.35;
  word-break: break-word;
}

.info-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  column-gap: 14px;
  row-gap: 8px;
  margin-top: 12px;
}

.info-item {
  min-width: 0;
  padding: 0;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.45;
  color: #0f172a;
  word-break: break-word;
}

.info-item-full {
  grid-column: 1 / -1;
}

.info-k {
  color: #64748b;
  font-weight: 600;
}

.action-list {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin-top: 16px;
}

.profile-empty {
  margin-top: 14px;
  border-radius: 20px;
  padding: 14px;
  background: linear-gradient(135deg, #eff6ff, #f8fafc);
  box-shadow: inset 0 0 0 1px rgba(37, 99, 235, 0.08);
}

.profile-empty-title {
  font-size: 16px;
  font-weight: 700;
  color: #1e3a8a;
}

.profile-empty-sub {
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.6;
  color: #64748b;
}

.action-btn {
  border: none;
  border-radius: 16px;
  padding: 12px 10px;
  background: #f8fafc;
  color: #0f172a;
  font-size: 13px;
  font-weight: 700;
  box-shadow: inset 0 0 0 1px rgba(148, 163, 184, 0.12);
}

.action-btn.emphasis {
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
}

.drawer-up-enter-active,
.drawer-up-leave-active {
  transition: all 0.22s ease;
}

.drawer-up-enter-from,
.drawer-up-leave-to {
  opacity: 0;
  transform: translateY(18px);
}

.seat-bind {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid #e2e8f0;
}

.seat-bind-title {
  margin: 0 0 10px;
  font-size: 13px;
  font-weight: 700;
  color: #0f172a;
}

.seat-bind-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.seat-bind-input {
  flex: 1;
  min-width: 0;
  border: 1px solid #cbd5e1;
  border-radius: 12px;
  padding: 10px 12px;
  font-size: 14px;
}

.seat-bind-submit {
  border: none;
  border-radius: 12px;
  padding: 10px 14px;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  font-size: 13px;
  font-weight: 700;
  flex-shrink: 0;
}

.seat-bind-submit:disabled {
  opacity: 0.65;
}

.seat-bind-error {
  margin: 8px 0 0;
  font-size: 12px;
  color: #b91c1c;
}

.seat-bind-unbind {
  margin-top: 10px;
  width: 100%;
  border: 1px solid #fecaca;
  border-radius: 12px;
  padding: 10px 12px;
  background: #fff1f2;
  color: #b91c1c;
  font-size: 13px;
  font-weight: 700;
}

.seat-bind-unbind:disabled {
  opacity: 0.6;
}

.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}
</style>

<style>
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
</style>
