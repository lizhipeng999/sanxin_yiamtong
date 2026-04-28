<template>
  <div class="page">
    <template v-if="currentUser">
    <section class="space-layer">
      <SeatMapHero
        :floors="seatMapDemoFloors"
        :active-floor-id="activeFloorId"
        :point-profiles="seatPointProfiles"
        :scene-markers-by-floor="sceneMarkersByFloor"
        :fire-equipments-by-marker="fireEquipmentsByMarker"
        :maintenance-seat-overlay-by-slot="maintenanceSeatOverlayBySlot"
        :desk-badge-only-ids="deskBadgeOnlyIds"
        :focus-desk-point-id="focusDeskPointId"
        :focus-desk-request-nonce="focusDeskRequestNonce"
        :desk-info-point="selectedDeskForMapPopover"
        :desk-info-profile="selectedProfile"
        :desk-info-maintenance-brief="selectedDeskMaintenanceBrief"
        :desk-info-can-edit="canEditSeatBinding"
        :interactive="true"
        :immersive="true"
        @update:active-floor-id="activeFloorId = $event"
        @select-point="selectedPoint = $event; selectedMeetingRoomId = null"
        @select-meeting-room="selectedMeetingRoomId = $event"
        @fire-equipment-updated="void reloadFireEquipments()"
        @desk-name-search="handleDeskNameSearch"
        @desk-search-clear="handleDeskSearchClear"
        @close-desk-info="selectedPoint = null"
        @seat-assignment-updated="onSeatAssignmentUpdated"
        @scene-ready="onSeatMapSceneReady"
      />
      <Transition name="space-open-fade">
        <div
          v-if="showSpaceOpeningOverlay"
          class="space-opening-overlay"
          role="status"
          aria-live="polite"
          aria-busy="true"
        >
          <div class="space-opening-card">
            <span class="space-opening-spinner" aria-hidden="true" />
            <p class="space-opening-title">正在打开空间</p>
            <p class="space-opening-sub">正在加载楼层模型与工位信息…</p>
          </div>
        </div>
      </Transition>
    </section>

    <div class="overlay-gradient"></div>

    <section class="sheet" :class="{ collapsed: isSheetCollapsed }">
      <div class="sheet-handle" @click="toggleSheet">
        <div class="handle-bar"></div>
        <div class="handle-copy">
          <strong>{{ isSheetCollapsed ? "空间模式" : "首页总览" }}</strong>
          <span>{{ isSheetCollapsed ? "当前以空间视图为主，继续点击可恢复总览。" : "下方承接四个核心模块和关键业务信息。" }}</span>
        </div>
        <button class="handle-btn">{{ isSheetCollapsed ? "展开主页" : "展开空间" }}</button>
      </div>

      <div class="sheet-scroll">
        <section class="hero-card">
          <div class="hero-top">
            <div class="hero-copy">
              <div class="hero-title">行政一码通</div>
            </div>
            <div class="user-panel">
              <img v-if="currentUser.avatar" :src="currentUser.avatar" alt="avatar" class="user-avatar" />
              <div v-else class="user-circle">{{ currentUser.name?.charAt(0) || "用" }}</div>
              <div class="user-main">
                <div class="user-name">{{ currentUser.name }}</div>
                <div class="user-sub">{{ currentDepartment }}</div>
                <div class="user-sub">{{ currentUser.position || "未设置职位" }}</div>
                <div class="user-sub user-ding-id">钉钉 UserID：{{ currentUser.ding_userid || "—" }}</div>
              </div>
            </div>
          </div>
        </section>

        <section class="modules-card">
          <div class="module-list">
            <article class="module-item module-office">
              <div class="module-head">
                <div>
                  <div class="module-title">办公用品</div>
                  <div class="module-sub">费用控制系统</div>
                </div>
                <span class="module-tag tag-live">核心功能</span>
              </div>
              <div class="module-actions">
                <button class="action-btn" @click="router.push('/office')">进入模块</button>
                <button class="action-btn secondary" @click="router.push('/office/stats')">查看统计</button>
              </div>
            </article>

            <article class="module-item">
              <div class="module-head">
                <div>
                  <div class="module-title">工衣管理</div>
                  <div class="module-sub">资产生命周期管理</div>
                </div>
                <span class="module-tag tag-live">可用</span>
              </div>
              <div class="module-actions">
                <button class="action-btn" @click="router.push('/uniform/home')">进入模块</button>
              </div>
            </article>

            <article class="module-item">
              <div class="module-head">
                <div>
                  <div class="module-title">设备/办公维修</div>
                  <div class="module-sub">工单系统</div>
                </div>
                <span class="module-tag tag-live">可用</span>
              </div>
              <div class="module-actions">
                <button class="action-btn" @click="router.push('/maintenance')">进入模块</button>
              </div>
            </article>

            <article class="module-item">
              <div class="module-head">
                <div>
                  <div class="module-title">电子卡位图</div>
                  <div class="module-sub">统一空间入口</div>
                </div>
                <span class="module-tag tag-focus">空间底座</span>
              </div>
              <div class="module-actions">
                <button class="action-btn" @click="router.push('/space')">进入模块</button>
                <button class="action-btn secondary" @click="toggleSheet">{{ isSheetCollapsed ? "返回总览" : "展开空间" }}</button>
              </div>
            </article>
          </div>
        </section>
      </div>
    </section>

    <SeatPointDrawer
      v-if="selectedPoint && selectedPoint.type !== 'desk'"
      :point="selectedPoint"
      :profile="selectedProfile"
      :can-edit-seat-binding="canEditSeatBinding"
      :maintenance-desk-brief="selectedDeskMaintenanceBrief"
      @close="selectedPoint = null"
      @action="handlePointAction"
      @seat-assignment-updated="onSeatAssignmentUpdated"
    />
    <MeetingRoomScheduleDrawer
      :show="Boolean(selectedMeetingRoomId)"
      :room-id="selectedMeetingRoomId || 2"
      @close="selectedMeetingRoomId = null"
    />
    <BaseToast :show="toast.show" :title="toast.title" :message="toast.message" :type="toast.type" />

    <Teleport to="body">
      <div
        v-if="deskSearchNamePickOpen"
        class="desk-name-pick-mask"
        role="presentation"
        @click.self="closeDeskSearchNamePick"
      >
        <div class="desk-name-pick" role="dialog" aria-modal="true" aria-labelledby="desk-name-pick-title">
          <div id="desk-name-pick-title" class="desk-name-pick-title">发现多名「{{ deskSearchPendingName }}」</div>
          <p class="desk-name-pick-sub">请选择与部门、岗位一致的人员后再定位工位。</p>
          <ul class="desk-name-pick-list">
            <li v-for="u in deskSearchNamePickCandidates" :key="u.id">
              <button type="button" class="desk-name-pick-item" @click="confirmDeskSearchPickUser(u)">
                <span class="desk-name-pick-line1">{{ u.name }}</span>
                <span class="desk-name-pick-line2">{{ deskSearchDeptLine(u) }} ｜ {{ u.position || "未设置职位" }}</span>
                <span class="desk-name-pick-line3 mono">钉钉：{{ u.ding_userid || "—" }}</span>
              </button>
            </li>
          </ul>
          <button type="button" class="desk-name-pick-cancel" @click="closeDeskSearchNamePick">取消</button>
        </div>
      </div>
    </Teleport>
    </template>
    <div v-else class="home-boot" aria-live="polite">加载中…</div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import BaseToast from "../components/BaseToast.vue";
import SeatMapHero from "../components/home/SeatMapHero.vue";
import MeetingRoomScheduleDrawer from "../components/home/MeetingRoomScheduleDrawer.vue";
import SeatPointDrawer from "../components/home/SeatPointDrawer.vue";
import { fetchMaintenanceSeatOverlay, type MaintenanceSeatOverlayItem } from "../api/maintenance";
import { fetchFireEquipments, type FireEquipmentItem } from "../api/fireEquipment";
import { fetchSeatAssignments } from "../api/seatAssignment";
import { seatMapDemoFloors, type SeatMapAction, type SeatMapPoint } from "../data/seatMapDemo";
import { useAuthStore, type UserInfo } from "../stores/auth";
import {
  fetchCurrentUser,
  fetchSeatMapProfiles,
  fetchUsersByDingUserids,
  fetchUsersByNames,
  type CurrentUser
} from "../api/user";
import { isOfficeModuleAdmin } from "../utils/officeAccess";

const router = useRouter();
const authStore = useAuthStore();

function userInfoToCurrentUser(u: UserInfo): CurrentUser | null {
  if (u.id == null || !String(u.name || "").trim()) {
    return null;
  }
  return {
    id: u.id,
    ding_userid: u.ding_userid ?? "",
    name: u.name,
    mobile: u.mobile ?? null,
    avatar: u.avatar ?? null,
    department_id: u.department_id ?? null,
    department_name: u.department_name ?? null,
    department_names: u.department_names,
    department_full_name: u.department_full_name ?? null,
    position: u.position ?? null,
    political_affiliation: u.political_affiliation ?? null,
    cadre: u.cadre ?? null,
    internal_phone: u.internal_phone ?? null,
    created_at: u.created_at ?? "",
    roles: u.roles
  };
}

authStore.loadFromStorage();
const currentUser = ref<CurrentUser | null>(authStore.user ? userInfoToCurrentUser(authStore.user) : null);
const activeFloorId = ref(
  seatMapDemoFloors.find((f) => f.id === "f11")?.id ?? seatMapDemoFloors[0]?.id ?? "f3"
);
const selectedPoint = ref<SeatMapPoint | null>(null);
const selectedMeetingRoomId = ref<number | null>(null);
const isSheetCollapsed = ref(false);
/** 卡位图场景（模型 + 工位徽章）已就绪 */
const seatMapSceneReady = ref(false);
/** 进入空间模式且场景尚未就绪时显示过渡层 */
const showSpaceOpeningOverlay = ref(false);
const seatProfiles = ref<CurrentUser[]>([]);
const namedSeatProfiles = ref<Record<string, CurrentUser>>({});
const seatAssignmentUserProfiles = ref<Record<string, CurrentUser>>({});
const fireEquipmentsByMarker = ref<Record<string, FireEquipmentItem[]>>({});
const sceneMarkersByFloor = ref<Record<string, Record<string, { x: number; z: number; y?: number }>>>({});
const maintenanceSeatOverlayList = ref<MaintenanceSeatOverlayItem[]>([]);
/** seat_slot_key → ding_userid，用于按姓名反查工位 */
const seatAssignmentsRaw = ref<Record<string, string>>({});
const deskBadgeOnlyIds = ref<string[] | null>(null);
const focusDeskPointId = ref<string | null>(null);
const focusDeskRequestNonce = ref(0);
const deskSearchNamePickOpen = ref(false);
const deskSearchNamePickCandidates = ref<CurrentUser[]>([]);
const deskSearchPendingName = ref("");

type SeatDrawerProfile = CurrentUser & {
  hotline: string;
  taskInfo: string;
};

const deskPointIds = seatMapDemoFloors.flatMap((floor) => floor.points.filter((point) => point.type === "desk").map((point) => point.id));
function normalizeSeatKey(raw: string): string {
  return String(raw || "")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

function floorIdForSeatSlotKey(seatSlotKey: string): string | null {
  const k = String(seatSlotKey || "").trim().toLowerCase();
  if (k.startsWith("desk-10f-")) {
    return "f10";
  }
  if (k.startsWith("desk-11f-")) {
    return "f11";
  }
  for (const floor of seatMapDemoFloors) {
    if (floor.id === "f10" || floor.id === "f11") {
      continue;
    }
    const hit = floor.points.some(
      (p) => p.type === "desk" && (p.id === seatSlotKey || normalizeSeatKey(p.id) === normalizeSeatKey(seatSlotKey))
    );
    if (hit) {
      return floor.id;
    }
  }
  return null;
}
const fallbackTasks = [
  "跟进本月办公用品预警",
  "核对本楼层资产点位",
  "处理区域补货需求",
  "协同完成巡检记录",
  "维护部门日常支持事项"
];

const toast = reactive({
  show: false,
  title: "",
  message: "",
  type: "success" as "success" | "warning" | "error"
});

const currentDepartment = computed(
  () =>
    currentUser.value?.department_full_name ||
    currentUser.value?.department_name ||
    (currentUser.value?.department_names?.length ? currentUser.value.department_names.join("、") : "") ||
    "未设置部门"
);

const canEditSeatBinding = computed(() => isOfficeModuleAdmin(currentUser.value?.roles ?? authStore.user?.roles));

const maintenanceSeatOverlayBySlot = computed(() => {
  const map: Record<string, { has_it: boolean; has_daily: boolean }> = {};
  for (const row of maintenanceSeatOverlayList.value) {
    const k = (row.seat_slot_key || "").trim();
    if (!k) continue;
    const entry = { has_it: Boolean(row.has_it), has_daily: Boolean(row.has_daily) };
    map[k] = entry;
    const nk = normalizeSeatKey(k);
    if (nk) {
      map[nk] = entry;
    }
  }
  return map;
});

function findMaintenanceOverlayRow(pointId: string): MaintenanceSeatOverlayItem | undefined {
  const nk = normalizeSeatKey(pointId);
  return maintenanceSeatOverlayList.value.find((r) => {
    const k = (r.seat_slot_key || "").trim();
    if (!k) return false;
    return k === pointId || normalizeSeatKey(k) === nk;
  });
}

const selectedDeskMaintenanceBrief = computed(() => {
  const p = selectedPoint.value;
  if (!p || p.type !== "desk") {
    return null;
  }
  const row = findMaintenanceOverlayRow(p.id);
  if (!row || (!row.has_it && !row.has_daily)) {
    return null;
  }
  if (row.has_it && row.has_daily) {
    return { label: "IT、日常维修待处理", kind: "both" as const };
  }
  if (row.has_it) {
    return { label: "IT维修待处理", kind: "it" as const };
  }
  return { label: "日常维修待处理", kind: "daily" as const };
});

async function refreshMaintenanceSeatOverlay() {
  try {
    maintenanceSeatOverlayList.value = await fetchMaintenanceSeatOverlay();
  } catch {
    maintenanceSeatOverlayList.value = [];
  }
}

function handleVisibilityRefresh() {
  if (document.visibilityState === "visible") {
    void refreshMaintenanceSeatOverlay();
  }
}

function resolveSeatProfile(pointId: string): CurrentUser | null {
  const assignedProfile = seatAssignmentUserProfiles.value[pointId];
  if (assignedProfile) {
    return assignedProfile;
  }
  const normalizedPointId = normalizeSeatKey(pointId);
  if (normalizedPointId && seatAssignmentUserProfiles.value[normalizedPointId]) {
    return seatAssignmentUserProfiles.value[normalizedPointId];
  }
  const point = seatMapDemoFloors.flatMap((floor) => floor.points).find((item) => item.id === pointId);
  const ownerName = point?.owner?.trim();
  if (ownerName && namedSeatProfiles.value[ownerName]) {
    return namedSeatProfiles.value[ownerName];
  }
  return null;
}

const seatPointProfiles = computed<Record<string, CurrentUser>>(() => {
  const allPointIds = Array.from(new Set([...deskPointIds, ...Object.keys(seatAssignmentUserProfiles.value)]));
  return allPointIds.reduce<Record<string, CurrentUser>>((acc, pointId) => {
    const profile = resolveSeatProfile(pointId);
    if (profile) {
      acc[pointId] = profile;
      const normalizedPointId = normalizeSeatKey(pointId);
      if (normalizedPointId) {
        acc[normalizedPointId] = profile;
      }
    }
    return acc;
  }, {});
});

const selectedDeskForMapPopover = computed(() =>
  selectedPoint.value?.type === "desk" ? selectedPoint.value : null
);

const selectedProfile = computed<SeatDrawerProfile | null>(() => {
  if (!selectedPoint.value || selectedPoint.value.type !== "desk") {
    return null;
  }

  const sourceProfile = resolveSeatProfile(selectedPoint.value.id);

  if (!sourceProfile) {
    return null;
  }

  return {
    ...sourceProfile,
    hotline: "行政热线 400-860-8012",
    taskInfo: fallbackTasks[sourceProfile.id % fallbackTasks.length]
  };
});

function showToast(title: string, message = "", type: "success" | "warning" | "error" = "warning") {
  toast.show = true;
  toast.title = title;
  toast.message = message;
  toast.type = type;
  window.setTimeout(() => {
    toast.show = false;
  }, 2400);
}

function handlePointAction(action: SeatMapAction) {
  if (action.kind === "route") {
    selectedPoint.value = null;
    router.push(action.value);
    return;
  }
  showToast("功能说明", action.value);
}

function toggleSheet() {
  isSheetCollapsed.value = !isSheetCollapsed.value;
  if (isSheetCollapsed.value) {
    if (!seatMapSceneReady.value) {
      showSpaceOpeningOverlay.value = true;
    }
  } else {
    showSpaceOpeningOverlay.value = false;
  }
}

function onSeatMapSceneReady() {
  seatMapSceneReady.value = true;
  showSpaceOpeningOverlay.value = false;
}

function slotKeysForDingUserid(ding: string): string[] {
  const d = ding.trim();
  if (!d) {
    return [];
  }
  return Object.entries(seatAssignmentsRaw.value)
    .filter(([, v]) => (v || "").trim() === d)
    .map(([k]) => k.trim())
    .filter(Boolean);
}

function collectSlotKeysForNameQuery(q: string, user: CurrentUser | null): string[] {
  let slotKeys: string[] = [];
  if (user) {
    const ding = user.ding_userid?.trim();
    if (ding) {
      slotKeys = slotKeysForDingUserid(ding);
    }
  }
  if (!slotKeys.length) {
    for (const floor of seatMapDemoFloors) {
      for (const p of floor.points) {
        if (p.type === "desk" && (p.owner || "").trim() === q) {
          slotKeys.push(p.id);
        }
      }
    }
  }
  return slotKeys;
}

function navigateToDeskSlots(slotKeys: string[]) {
  const primary = slotKeys[0];
  const primaryFloor = floorIdForSeatSlotKey(primary);
  if (!primaryFloor) {
    showToast("无法识别楼层", "工位编码不在当前电子卡位图楼层范围内", "warning");
    return;
  }

  const onPrimaryFloor = slotKeys.filter((k) => floorIdForSeatSlotKey(k) === primaryFloor);
  const visible = onPrimaryFloor.length ? onPrimaryFloor : slotKeys;

  selectedPoint.value = null;
  selectedMeetingRoomId.value = null;
  activeFloorId.value = primaryFloor;
  deskBadgeOnlyIds.value = [...new Set(visible)];
  focusDeskPointId.value = visible[0] ?? primary;
  focusDeskRequestNonce.value += 1;

  showToast("已定位", visible.length > 1 ? `本楼层显示 ${visible.length} 个工位标签` : "已切换楼层并仅显示该工位标签", "success");
}

function deskSearchDeptLine(u: CurrentUser): string {
  return (u.department_full_name || u.department_name || "未设置部门").trim();
}

function closeDeskSearchNamePick() {
  deskSearchNamePickOpen.value = false;
  deskSearchNamePickCandidates.value = [];
  deskSearchPendingName.value = "";
}

function confirmDeskSearchPickUser(u: CurrentUser) {
  closeDeskSearchNamePick();
  const ding = u.ding_userid?.trim();
  if (!ding) {
    showToast("无法定位", "所选人员缺少钉钉 UserID", "warning");
    return;
  }
  const slotKeys = slotKeysForDingUserid(ding);
  if (!slotKeys.length) {
    showToast("未绑定工位", "所选人员在卡位图中暂无工位绑定", "warning");
    return;
  }
  navigateToDeskSlots(slotKeys);
}

async function handleDeskNameSearch(name: string) {
  const q = name.trim();
  if (!q) {
    showToast("请输入姓名", "", "warning");
    return;
  }

  let users: CurrentUser[] = [];
  try {
    users = await fetchUsersByNames([q]);
  } catch {
    showToast("查询失败", "请稍后重试", "error");
    return;
  }

  if (users.length > 1) {
    deskSearchPendingName.value = q;
    deskSearchNamePickCandidates.value = users;
    deskSearchNamePickOpen.value = true;
    return;
  }

  const user = users.length === 1 ? users[0] : null;
  const slotKeys = collectSlotKeysForNameQuery(q, user);

  if (!slotKeys.length) {
    showToast(
      users.length === 0 ? "未找到该姓名" : "未绑定工位",
      users.length === 0 ? "请核对是否与通讯录中的姓名一致" : "该人员在卡位图中暂无工位绑定",
      "warning"
    );
    return;
  }

  navigateToDeskSlots(slotKeys);
}

function handleDeskSearchClear() {
  deskBadgeOnlyIds.value = null;
  focusDeskPointId.value = null;
  selectedPoint.value = null;
}

async function reloadFireEquipments() {
  try {
    const fireRows = await fetchFireEquipments();
    fireEquipmentsByMarker.value = fireRows.reduce<Record<string, FireEquipmentItem[]>>((acc, row) => {
      const markerName = row.marker_name?.trim();
      if (!markerName) {
        return acc;
      }
      if (!acc[markerName]) {
        acc[markerName] = [];
      }
      acc[markerName].push(row);
      return acc;
    }, {});
  } catch {
    fireEquipmentsByMarker.value = {};
  }
}

async function refreshSeatAssignments() {
  const seatAssignments = await fetchSeatAssignments();
  seatAssignmentsRaw.value = { ...(seatAssignments || {}) };
  const assignedDingIds = Array.from(new Set(Object.values(seatAssignments).map((item) => item?.trim()).filter(Boolean)));
  const assignedUsers = await fetchUsersByDingUserids(assignedDingIds);
  const userByDingUserid = assignedUsers.reduce<Record<string, CurrentUser>>((acc, profile) => {
    const dingUserid = profile.ding_userid?.trim();
    if (dingUserid) {
      acc[dingUserid] = profile;
    }
    return acc;
  }, {});
  seatAssignmentUserProfiles.value = Object.entries(seatAssignments).reduce<Record<string, CurrentUser>>((acc, [seatKey, dingUserid]) => {
    const normalizedSeatKey = seatKey?.trim();
    const normalizedDingUserid = dingUserid?.trim();
    if (!normalizedSeatKey || !normalizedDingUserid) {
      return acc;
    }
    const profile = userByDingUserid[normalizedDingUserid];
    if (profile) {
      acc[normalizedSeatKey] = profile;
      const normalizedKey = normalizeSeatKey(normalizedSeatKey);
      if (normalizedKey) {
        acc[normalizedKey] = profile;
      }
    }
    return acc;
  }, {});
}

async function onSeatAssignmentUpdated() {
  try {
    await refreshSeatAssignments();
    showToast("已保存", "工位人员绑定已更新", "success");
  } catch {
    showToast("刷新失败", "绑定可能已生效，请关闭抽屉后重试", "warning");
  }
}

onMounted(async () => {
  if (!authStore.token) {
    router.replace("/");
    return;
  }

  try {
    const user = await fetchCurrentUser();
    currentUser.value = user;

    const ownerNames = Array.from(
      new Set(
        seatMapDemoFloors
          .flatMap((floor) => floor.points)
          .map((point) => point.owner?.trim())
          .filter((name): name is string => Boolean(name))
      )
    );

    const assignmentsPromise = refreshSeatAssignments();
    const [profiles, matchedUsers] = await Promise.all([fetchSeatMapProfiles(18), fetchUsersByNames(ownerNames)]);
    await assignmentsPromise;

    void reloadFireEquipments().catch(() => {
      fireEquipmentsByMarker.value = {};
    });

    void refreshMaintenanceSeatOverlay();

    seatProfiles.value = profiles.length ? profiles : user ? [user] : [];
    namedSeatProfiles.value = matchedUsers.reduce<Record<string, CurrentUser>>((acc, profile) => {
      if (profile.name) {
        acc[profile.name] = profile;
      }
      return acc;
    }, {});

    document.addEventListener("visibilitychange", handleVisibilityRefresh);
  } catch {
    authStore.clear();
    router.replace("/");
  }
});

onBeforeUnmount(() => {
  document.removeEventListener("visibilitychange", handleVisibilityRefresh);
});
</script>

<style scoped>
.page {
  min-height: 100vh;
  position: relative;
  overflow: hidden;
  background: #0b1220;
}

.home-boot {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: 600;
  color: rgba(226, 232, 240, 0.82);
  letter-spacing: 0.02em;
}

.space-layer {
  position: fixed;
  inset: 0;
  z-index: 0;
}

.overlay-gradient {
  position: fixed;
  inset: 0;
  z-index: 1;
  pointer-events: none;
  background:
    linear-gradient(180deg, rgba(8, 15, 34, 0.16) 0%, rgba(8, 15, 34, 0.02) 24%, rgba(8, 15, 34, 0.12) 100%),
    radial-gradient(circle at bottom center, rgba(15, 23, 42, 0), rgba(15, 23, 42, 0.18) 76%);
}

.sheet {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 2;
  /* 展开后顶部距上边界 1/5，即占 80vh */
  height: 80vh;
  transition: height 0.32s ease, transform 0.32s ease;
}

.sheet.collapsed {
  height: 10vh;
}

.sheet-handle {
  position: absolute;
  top: -52px;
  left: 16px;
  right: 16px;
  display: flex;
  align-items: center;
  gap: 12px;
  border-radius: 22px;
  padding: 12px 14px;
  background: rgba(255, 255, 255, 0.9);
  box-shadow: 0 18px 36px rgba(15, 23, 42, 0.18);
  backdrop-filter: blur(14px);
}

.handle-bar {
  width: 6px;
  height: 42px;
  border-radius: 999px;
  background: linear-gradient(180deg, #60a5fa, #2563eb);
}

.handle-copy {
  flex: 1;
  min-width: 0;
}

.handle-copy strong,
.handle-copy span {
  display: block;
}

.handle-copy strong {
  font-size: 14px;
  color: #0f172a;
}

.handle-copy span {
  margin-top: 4px;
  font-size: 12px;
  color: #64748b;
  line-height: 1.5;
}

.handle-btn {
  border: none;
  border-radius: 16px;
  padding: 10px 12px;
  background: #dbeafe;
  color: #1d4ed8;
  font-size: 12px;
  font-weight: 700;
}

.sheet-scroll {
  height: 100%;
  overflow: auto;
  border-radius: 32px 32px 0 0;
  padding: 18px 16px 28px;
  background: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(18px);
  box-shadow: 0 -18px 40px rgba(15, 23, 42, 0.16);
}

.sheet.collapsed .sheet-scroll {
  overflow: hidden;
}

.hero-card {
  border-radius: 28px;
  padding: 18px;
  background: linear-gradient(180deg, #0f172a, #1d4ed8 72%, #2563eb);
  color: #fff;
}

.hero-top {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.hero-title {
  margin: 0;
  font-size: 28px;
  line-height: 1.18;
  font-weight: 700;
  color: #fff;
}

.user-panel {
  display: flex;
  align-items: center;
  gap: 12px;
  border-radius: 22px;
  padding: 14px;
  background: rgba(255, 255, 255, 0.12);
  backdrop-filter: blur(12px);
}

.user-avatar,
.user-circle {
  width: 56px;
  height: 56px;
  border-radius: 18px;
}

.user-avatar {
  object-fit: cover;
}

.user-circle {
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(255, 255, 255, 0.16);
  font-size: 24px;
  font-weight: 700;
}

.user-name {
  font-size: 18px;
  font-weight: 700;
}

.user-sub {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.5;
  color: rgba(255, 255, 255, 0.84);
}

.user-ding-id {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
  word-break: break-all;
}

.modules-card {
  margin-top: 16px;
  border-radius: 28px;
  padding: 18px;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 18px 38px rgba(15, 23, 42, 0.08);
}

.module-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.module-item {
  border-radius: 22px;
  padding: 16px;
  background: #f8fafc;
}

.module-office {
  background: linear-gradient(180deg, #eff6ff, #f8fafc);
}

.module-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.module-title {
  font-size: 17px;
  font-weight: 700;
  color: #0f172a;
}

.module-sub {
  margin-top: 4px;
  font-size: 12px;
  font-weight: 700;
  color: #2563eb;
}

.module-tag {
  flex: 0 0 auto;
  border-radius: 999px;
  padding: 5px 10px;
  font-size: 11px;
  font-weight: 700;
}

.tag-live {
  background: #dcfce7;
  color: #047857;
}

.tag-plan {
  background: #e2e8f0;
  color: #475569;
}

.tag-focus {
  background: #ffedd5;
  color: #c2410c;
}

.module-actions {
  display: flex;
  gap: 10px;
  margin-top: 14px;
}

.action-btn {
  border: none;
  border-radius: 16px;
  padding: 12px 14px;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  color: #fff;
  font-size: 13px;
  font-weight: 700;
}

.action-btn.secondary {
  background: #dbeafe;
  color: #1d4ed8;
}

.action-btn.muted {
  background: #e2e8f0;
  color: #475569;
}

.desk-name-pick-mask {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(15, 23, 42, 0.55);
  backdrop-filter: blur(6px);
}

.desk-name-pick {
  width: 100%;
  max-width: 420px;
  border-radius: 20px;
  padding: 18px 18px 16px;
  background: rgba(255, 255, 255, 0.98);
  box-shadow: 0 24px 48px rgba(15, 23, 42, 0.28);
}

.desk-name-pick-title {
  font-size: 17px;
  font-weight: 800;
  color: #0f172a;
  line-height: 1.35;
}

.desk-name-pick-sub {
  margin: 10px 0 0;
  font-size: 13px;
  line-height: 1.55;
  color: #64748b;
}

.desk-name-pick-list {
  margin: 14px 0 0;
  padding: 0;
  list-style: none;
  max-height: min(52vh, 360px);
  overflow: auto;
}

.desk-name-pick-list li + li {
  margin-top: 8px;
}

.desk-name-pick-item {
  width: 100%;
  text-align: left;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 12px 14px;
  background: #f8fafc;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.desk-name-pick-item:hover {
  border-color: #93c5fd;
  background: #eff6ff;
}

.desk-name-pick-line1 {
  display: block;
  font-size: 15px;
  font-weight: 800;
  color: #0f172a;
}

.desk-name-pick-line2 {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  font-weight: 600;
  color: #475569;
  line-height: 1.45;
}

.desk-name-pick-line3 {
  display: block;
  margin-top: 6px;
  font-size: 11px;
  font-weight: 600;
  color: #64748b;
}

.desk-name-pick-line3.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}

.desk-name-pick-cancel {
  margin-top: 14px;
  width: 100%;
  border: none;
  border-radius: 12px;
  padding: 10px 12px;
  background: #e2e8f0;
  color: #334155;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
}

.space-opening-overlay {
  position: fixed;
  inset: 0;
  /* 低于底部 sheet（z-index:2）以便仍可点收起；节点须排在 SeatMapHero 之后以盖住 WebGL */
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px 20px 120px;
  box-sizing: border-box;
  background: rgba(8, 15, 34, 0.78);
  backdrop-filter: blur(10px);
}

.space-opening-card {
  max-width: 320px;
  text-align: center;
  padding: 28px 26px 26px;
  border-radius: 18px;
  background: rgba(15, 23, 42, 0.92);
  box-shadow: 0 24px 48px rgba(0, 0, 0, 0.35);
  border: 1px solid rgba(148, 163, 184, 0.22);
}

.space-opening-spinner {
  display: inline-block;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  border: 3px solid rgba(148, 163, 184, 0.35);
  border-top-color: #38bdf8;
  animation: space-opening-spin 0.85s linear infinite;
}

.space-opening-title {
  margin: 18px 0 0;
  font-size: 17px;
  font-weight: 800;
  color: #f1f5f9;
  letter-spacing: 0.04em;
}

.space-opening-sub {
  margin: 10px 0 0;
  font-size: 13px;
  font-weight: 600;
  color: rgba(148, 163, 184, 0.95);
  line-height: 1.5;
}

@keyframes space-opening-spin {
  to {
    transform: rotate(360deg);
  }
}

.space-open-fade-enter-active,
.space-open-fade-leave-active {
  transition: opacity 0.28s ease;
}

.space-open-fade-enter-from,
.space-open-fade-leave-to {
  opacity: 0;
}
</style>

