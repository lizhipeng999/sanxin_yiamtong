<template>
  <section class="map-root" :class="{ immersive: props.immersive }">
    <div ref="canvasRef" class="canvas-shell"></div>
    <div v-if="activeLabelTab === 'desk' || activeLabelTab === 'all'" class="avatar-layer">
      <button
        v-for="badge in avatarBadges"
        :key="badge.point.id"
        class="avatar-badge"
        :class="{
          active: badge.point.id === selectedPointId,
          'maint-it': badge.maintenanceKind === 'it',
          'maint-daily': badge.maintenanceKind === 'daily',
          'maint-both': badge.maintenanceKind === 'both',
          warning: !badge.maintenanceKind && badge.point.status === 'warning',
          repair: !badge.maintenanceKind && badge.point.status === 'repair'
        }"
        :style="badgeStyle(badge.point.id)"
        @click="handleBadgeClick(badge.point)"
      >
        <span class="pulse-ring"></span>
        <span class="badge-halo"></span>
        <span class="badge-fallback">{{ badge.label }}</span>
        <span class="badge-arrow"></span>
      </button>
    </div>
    <div
      v-if="activeLabelTab === 'fire' || activeLabelTab === 'zone' || activeLabelTab === 'all' || visibleDeptLegendTags.length"
      class="scene-tag-layer"
    >
      <button
        v-for="tag in visibleSceneTags"
        :key="tag.id"
        class="scene-tag"
        :class="[tag.kind, { active: tag.id === selectedSceneTagId, clickable: isClickableSceneTag(tag) }]"
        :style="sceneTagStyle(tag.id)"
        @click="handleSceneTagClick(tag)"
      >
        {{ tag.label }}
      </button>
    </div>

    <div class="space-topbar">
      <div class="headline-card">
        <div class="headline-row">
          <strong class="headline-title">&#30005;&#23376;&#21345;&#20301;&#22270;</strong>
          <div class="desk-search-inline" @pointerdown.stop @click.stop>
            <input
              v-model.trim="deskSearchDraft"
              type="text"
              class="desk-search-input"
              placeholder="&#36755;&#20837;&#22995;&#21517;"
              aria-label="&#25353;&#22995;&#21517;&#26597;&#25214;&#24037;&#20301;"
              @keydown.enter.prevent="submitDeskNameSearch"
            />
            <button type="button" class="desk-search-btn" @click="submitDeskNameSearch">&#26597;&#25214;&#24037;&#20301;</button>
            <button v-if="deskBadgeFilterActive" type="button" class="desk-search-reset" @click="clearDeskNameSearch">&#24674;&#22797;&#20840;&#37096;</button>
          </div>
        </div>
        <div class="panel-title topbar-panel-title">&#27004;&#23618;&#20999;&#25442;</div>
        <div class="topbar-actions floor-row">
          <button
            v-for="floor in floors"
            :key="floor.id"
            class="floor-btn"
            :class="{ active: floor.id === activeFloorId }"
            @click="$emit('update:activeFloorId', floor.id)"
          >
            <span>{{ floor.name }}</span>
          </button>
          <button class="floor-btn reset-btn" @click="resetCameraView">&#35270;&#35282;&#22238;&#27491;</button>
        </div>
        <div class="panel-title tab-switch-panel-title">&#26631;&#31614;&#20999;&#25442;</div>
        <div class="tab-actions tab-row">
          <button class="tab-btn tab-btn-tight" :class="{ active: activeLabelTab === 'desk' }" @click="activeLabelTab = 'desk'">&#24037;&#20301;</button>
          <button class="tab-btn tab-btn-tight" :class="{ active: activeLabelTab === 'fire' }" @click="activeLabelTab = 'fire'">&#28040;&#38450;</button>
          <button class="tab-btn tab-btn-tight" :class="{ active: activeLabelTab === 'zone' }" @click="activeLabelTab = 'zone'">&#21151;&#33021;&#21306;</button>
          <button class="tab-btn tab-btn-tight" :class="{ active: activeLabelTab === 'all' }" @click="activeLabelTab = 'all'">&#20840;&#37096;&#26174;&#31034;</button>
        </div>
        <div v-if="activeFloorId === 'f10'" class="dept-zone-legends dept-zone-legends--cols2">
          <div
            v-for="cfg in F10_DEPT_ZONE_CONFIGS"
            :key="cfg.id"
            class="dept-zone-legend"
            :class="{
              'dept-zone-legend--clickable': f10DeptZoneUi[cfg.id]?.present,
              'dept-zone-legend--fence-on': f10DeptFenceVisibleById[cfg.id],
              'dept-zone-legend--muted': !f10DeptZoneUi[cfg.id]?.present
            }"
            role="button"
            :tabindex="f10DeptZoneUi[cfg.id]?.present ? 0 : -1"
            :aria-pressed="Boolean(f10DeptFenceVisibleById[cfg.id])"
            :title="deptZoneLegendTitle('f10', cfg)"
            @click.stop="onDeptZoneLegendClick('f10', cfg.id)"
            @keydown.enter.prevent="onDeptZoneLegendClick('f10', cfg.id)"
            @keydown.space.prevent="onDeptZoneLegendClick('f10', cfg.id)"
          >
            <span class="dept-zone-legend-swatch" aria-hidden="true" :style="deptLegendSwatchStyle(cfg)" />
            <span class="dept-zone-legend-text">{{ cfg.labelZh }}</span>
          </div>
        </div>
        <div v-else-if="activeFloorId === 'f11'" class="dept-zone-legends">
          <div
            v-for="cfg in F11_DEPT_ZONE_CONFIGS"
            :key="cfg.id"
            class="dept-zone-legend"
            :class="{
              'dept-zone-legend--clickable': f11DeptZoneUi[cfg.id]?.present,
              'dept-zone-legend--fence-on': f11DeptFenceVisibleById[cfg.id],
              'dept-zone-legend--muted': !f11DeptZoneUi[cfg.id]?.present
            }"
            role="button"
            :tabindex="f11DeptZoneUi[cfg.id]?.present ? 0 : -1"
            :aria-pressed="Boolean(f11DeptFenceVisibleById[cfg.id])"
            :title="deptZoneLegendTitle('f11', cfg)"
            @click.stop="onDeptZoneLegendClick('f11', cfg.id)"
            @keydown.enter.prevent="onDeptZoneLegendClick('f11', cfg.id)"
            @keydown.space.prevent="onDeptZoneLegendClick('f11', cfg.id)"
          >
            <span class="dept-zone-legend-swatch" aria-hidden="true" :style="deptLegendSwatchStyle(cfg)" />
            <span class="dept-zone-legend-text">{{ cfg.labelZh }}</span>
          </div>
        </div>
      </div>
    </div>

    <Teleport to="body">
      <transition name="drawer-up">
        <section v-if="activeFireDrawer" class="fire-drawer">
          <div class="fire-drawer-head">
            <div class="fire-drawer-title">{{ activeFireDrawer.label }}</div>
            <button class="fire-drawer-close" @click="activeFireDrawer = null">&#20851;&#38381;</button>
          </div>
          <div class="fire-drawer-marker">{{ activeFireDrawer.markerName }}</div>
          <div v-if="!activeFireDrawer.items.length" class="fire-drawer-empty">&#26242;&#26080;&#21488;&#36134;&#20449;&#24687;</div>
          <div v-else class="fire-item-list">
            <article v-for="item in activeFireDrawer.items" :key="item.id" class="fire-item-card">
              <div class="fire-item-name">
                {{ item.equipment_type === "\u6d88\u9632\u6813" ? `${item.component_key || "\u5b50\u9879"}\uff08${item.name}\uff09` : item.name }}
              </div>
              <div class="fire-item-meta">
                <div class="fire-item-row">&#20301;&#32622;&#65306;{{ item.location || "\u672a\u5f55\u5165" }}</div>
                <div class="fire-item-row">&#29983;&#20135;&#26102;&#38388;&#65306;{{ item.production_date || "\u672a\u5f55\u5165" }}</div>
                <div class="fire-item-row">&#36136;&#20445;&#26102;&#38388;&#65306;{{ item.warranty_until || "\u672a\u5f55\u5165" }}</div>
              </div>
              <div class="fire-item-actions">
                <button class="fire-save-btn" @click="openFireEditModal(item)">&#20462;&#25913;</button>
              </div>
            </article>
          </div>
        </section>
      </transition>
    </Teleport>

    <Teleport to="body">
      <transition name="drawer-up">
        <section v-if="fireEditModal" class="fire-edit-modal-mask" @click.self="closeFireEditModal">
          <div class="fire-edit-modal">
            <div class="fire-edit-head">
              <div class="fire-edit-title">&#28040;&#38450;&#20449;&#24687;&#20462;&#25913;</div>
              <button class="fire-edit-close" @click="closeFireEditModal">&#20851;&#38381;</button>
            </div>
            <div class="fire-edit-marker">{{ fireEditModal.markerName }}</div>
            <label v-if="fireEditModal.equipmentType === '\u6d88\u9632\u6813'" class="fire-edit-field">
              <span>&#28040;&#38450;&#6813;&#23376;&#39033;</span>
              <select v-model="fireEditModal.selectedComponentKey" @change="syncFireEditDraftByComponent()">
                <option v-for="item in fireEditModal.items" :key="item.id" :value="item.component_key || ''">
                  {{ item.component_key || "\u5b50\u9879" }}
                </option>
              </select>
            </label>
            <label class="fire-edit-field">
              <span>&#20301;&#32622;</span>
              <input v-model.trim="fireEditModal.draft.location" type="text" placeholder="&#35831;&#36755;&#20837;&#20301;&#32622;" />
            </label>
            <div class="fire-edit-grid">
              <label class="fire-edit-field">
                <span>&#29983;&#20135;&#26102;&#38388;</span>
                <input v-model="fireEditModal.draft.production_date" type="date" />
              </label>
              <label class="fire-edit-field">
                <span>&#36136;&#20445;&#26102;&#38388;</span>
                <input v-model="fireEditModal.draft.warranty_until" type="date" />
              </label>
            </div>
            <div v-if="fireEditError" class="fire-save-error">{{ fireEditError }}</div>
            <div class="fire-edit-actions">
              <button class="fire-save-btn" :disabled="fireEditSaving" @click="saveFireEditModal">
                {{ fireEditSaving ? "\u4fdd\u5b58\u4e2d..." : "\u4fdd\u5b58" }}
              </button>
              <button class="fire-edit-cancel" @click="closeFireEditModal">&#21462;&#28040;</button>
            </div>
          </div>
        </section>
      </transition>
    </Teleport>

    <SeatDeskInfoPopover
      :point="deskInfoPoint && deskInfoPoint.type === 'desk' ? deskInfoPoint : null"
      :profile="deskInfoProfile ?? null"
      :can-edit-seat-binding="Boolean(deskInfoCanEdit)"
      :maintenance-desk-brief="deskInfoMaintenanceBrief ?? null"
      :anchor-center-viewport="deskInfoAnchorViewport"
      @close="emit('closeDeskInfo')"
      @seat-assignment-updated="emit('seatAssignmentUpdated')"
    />

    <div class="space-footer">
      <div class="footer-text">
        <strong>{{ activeFloor?.name || "-" }}</strong>
        <span>{{ activeFloor?.subtitle || "" }}</span>
      </div>
      <button class="clear-btn" @click="clearSelection">&#21462;&#28040;&#36873;&#20013;</button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch, type CSSProperties } from "vue";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { mergeVertices } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { updateFireEquipment, type FireEquipmentItem, type FireEquipmentType } from "../../api/fireEquipment";
import type { CurrentUser } from "../../api/user";
import { MEETING_ZONE_GLB_MARKER_MAP, meetingRoomIdBySeatMapRoomId } from "../../data/meetingRooms";
import type { SeatMapFloor, SeatMapPoint, SeatMapRoom, SeatMapOutlinePoint } from "../../data/seatMapDemo";
import SeatDeskInfoPopover from "./SeatDeskInfoPopover.vue";

const SCENE_WIDTH = 22;
const SCENE_DEPTH = 14;
const OUTER_FLOOR_WIDTH = 160;
const OUTER_FLOOR_DEPTH = 160;
const CAMERA_EXTENT = 18;
const WALL_THICKNESS = 0.18;
const PERIMETER_WALL_HEIGHT = 0.86;
const ROOM_WALL_HEIGHT = 0.72;
const ROOM_LABEL_HEIGHT = 1.46;
const PAN_LIMIT_PADDING = 2.6;
/** ?????????????????????????????? XZ ???? */
const INITIAL_CAMERA_TARGET = new THREE.Vector3(0, 0, 0);
const TOP_DOWN_CAMERA_HEIGHT = 28;
const INITIAL_CAMERA_POSITION = new THREE.Vector3(0, TOP_DOWN_CAMERA_HEIGHT, 0);
/** ????? (0,1,0) ????????????? +Y ???? lookAt ???? up ????????? */
const TOP_DOWN_CAMERA_UP = new THREE.Vector3(0, 0, -1);
const INITIAL_CAMERA_ZOOM = 1;
/**
 * 11F ?????????? zoom??OrthographicCamera.zoom????
 * ???? 1 ??????????????????????????? 11F ????????????????
 */
const F11_INITIAL_CAMERA_ZOOM = 1.50;

function getInitialCameraZoomForFloor(floorId: string): number {
  if (floorId === "f11") {
    return F11_INITIAL_CAMERA_ZOOM;
  }
  return INITIAL_CAMERA_ZOOM;
}

type SceneMarker = {
  x: number;
  z: number;
  y?: number;
};
type SceneNamedMarker = SceneMarker & { name: string };
type LabelTab = "desk" | "fire" | "zone" | "all";

const props = defineProps<{
  floors: SeatMapFloor[];
  activeFloorId: string;
  pointProfiles?: Record<string, CurrentUser>;
  fireEquipmentsByMarker?: Record<string, FireEquipmentItem[]>;
  sceneMarkersByFloor?: Record<string, Record<string, SceneMarker>>;
  /** ??????????????????? slot ?????? seat_slot_key / ??? point.id ???? */
  maintenanceSeatOverlayBySlot?: Record<string, { has_it: boolean; has_daily: boolean }>;
  /** ?????????????????????????? point.id / seat_slot_key ???? */
  deskBadgeOnlyIds?: string[] | null;
  /** ?? focusDeskRequestNonce ???????????????????????????? */
  focusDeskPointId?: string | null;
  focusDeskRequestNonce?: number;
  /** ?????????????????????????????????? */
  deskInfoPoint?: SeatMapPoint | null;
  deskInfoProfile?: (CurrentUser & { hotline: string; taskInfo: string }) | null;
  deskInfoMaintenanceBrief?: { label: string; kind: "it" | "daily" | "both" } | null;
  deskInfoCanEdit?: boolean;
  interactive?: boolean;
  immersive?: boolean;
}>();

const emit = defineEmits<{
  "update:activeFloorId": [floorId: string];
  selectPoint: [point: SeatMapPoint | null];
  selectMeetingRoom: [roomId: number | null];
  fireEquipmentUpdated: [];
  "desk-name-search": [name: string];
  "desk-search-clear": [];
  closeDeskInfo: [];
  seatAssignmentUpdated: [];
  /** ??????????????????????????? Vue ???????? */
  sceneReady: [];
}>();

const canvasRef = ref<HTMLDivElement | null>(null);
const activeFloor = ref<SeatMapFloor | undefined>(undefined);
const selectedPointId = ref<string | null>(null);
const badgeScreenMap = ref<Record<string, { x: number; y: number; visible: boolean; scale: number }>>({});
const sceneTagScreenMap = ref<Record<string, { x: number; y: number; visible: boolean; scale: number }>>({});
const activeLabelTab = ref<LabelTab>("desk");
const selectedSceneTagId = ref<string | null>(null);
const deskSearchDraft = ref("");

/** 11F ????????GLB ?????????????????????? RGB(0?C255)?????????????? + .001 / _001 */
type GlbSeatFloorId = "f10" | "f11";

/** 10F/11F GLB ????????????????????????????????????? Base.001 / Base_001 */
interface GlbDeptZoneCfg {
  id: string;
  meshBase: string;
  meshAliases?: readonly string[];
  labelZh: string;
  rgb255: [number, number, number];
}

const F10_DEPT_ZONE_CONFIGS: GlbDeptZoneCfg[] = [
  { id: "Design_Institute", meshBase: "Design_Institute", meshAliases: ["\u8bbe\u8ba1\u9662"], labelZh: "\u8bbe\u8ba1\u9662", rgb255: [0, 191, 255] },
  { id: "SouthChina_Branch", meshBase: "SouthChina_Branch", meshAliases: ["\u534e\u5357\u516c\u53f8"], labelZh: "\u534e\u5357\u516c\u53f8", rgb255: [124, 0, 165] },
  { id: "Shenzhen_Branch", meshBase: "Shenzhen_Branch", meshAliases: ["\u6df1\u5733\u516c\u53f8"], labelZh: "\u6df1\u5733\u516c\u53f8", rgb255: [242, 103, 34] },
  { id: "Headquarters", meshBase: "Headquarters", meshAliases: ["\u603b\u90e8"], labelZh: "\u603b\u90e8", rgb255: [0, 255, 0] }
];

const F11_DEPT_ZONE_CONFIGS: GlbDeptZoneCfg[] = [
  { id: "HumanResources_Department", meshBase: "HumanResources_Department", labelZh: "\u4eba\u8d44\u90e8", rgb255: [0, 255, 0] },
  { id: "EngineeringManagement_Department", meshBase: "EngineeringManagement_Department", labelZh: "\u5de5\u7a0b\u7ba1\u7406\u90e8", rgb255: [255, 255, 0] },
  { id: "Sales_Department", meshBase: "Sales_Department", labelZh: "\u9500\u552e\u90e8", rgb255: [242, 103, 34] },
  // ?????????? Hainan_Branch_* ???????????? Development
  {
    id: "Hainan_Development",
    meshBase: "Hainan_Development",
    meshAliases: ["\u6d77\u5357\u53d1\u5c55", "HainanDevelopment"],
    labelZh: "\u6d77\u5357\u53d1\u5c55",
    rgb255: [237, 31, 36]
  },
  {
    id: "Hainan_Branch",
    meshBase: "Hainan_Branch",
    meshAliases: ["\u6d77\u5357\u516c\u53f8", "HainanBranch", "Hainan_Company", "HainanCompany"],
    labelZh: "\u6d77\u5357\u516c\u53f8",
    rgb255: [0, 191, 255]
  },
  { id: "Multi-functional_Department", meshBase: "Multi-functional_Department", labelZh: "\u591a\u804c\u80fd\u90e8", rgb255: [0, 0, 255] },
  { id: "Procurement_Department", meshBase: "Procurement_Department", labelZh: "\u91c7\u8d2d\u90e8", rgb255: [255, 0, 255] }
];

const F10_DEPT_ZONE_COLOR_BY_ID = new Map<string, THREE.Color>(
  F10_DEPT_ZONE_CONFIGS.map((c) => {
    const [r, g, b] = c.rgb255;
    return [c.id, new THREE.Color(r / 255, g / 255, b / 255)];
  })
);

const F11_DEPT_ZONE_COLOR_BY_ID = new Map<string, THREE.Color>(
  F11_DEPT_ZONE_CONFIGS.map((c) => {
    const [r, g, b] = c.rgb255;
    return [c.id, new THREE.Color(r / 255, g / 255, b / 255)];
  })
);

const f10DeptZoneUi = reactive<Record<string, { present: boolean; count: number }>>({});
const f10DeptFenceVisibleById = reactive<Record<string, boolean>>({});
const f10DeptLegendLabelVisibleById = reactive<Record<string, boolean>>({});

const f11DeptZoneUi = reactive<Record<string, { present: boolean; count: number }>>({});
const f11DeptFenceVisibleById = reactive<Record<string, boolean>>({});
const f11DeptLegendLabelVisibleById = reactive<Record<string, boolean>>({});

/** 11F ????????????? GLB ?????? 11F-xxx ??????????????????????????????????? */
const F11_DEPT_LEGEND_TAG_LABEL_ZH: Record<string, string> = {
  Procurement_Department: "\u91c7\u8d2d\u90e8",
  Sales_Department: "\u9500\u552e\u90e8",
  Hainan_Development: "\u6d77\u5357\u53d1\u5c55",
  Hainan_Branch: "\u6d77\u5357\u516c\u53f8",
  EngineeringManagement_Department: "\u5de5\u7a0b\u7ba1\u7406\u90e8",
  HumanResources_Department: "\u4eba\u8d44\u90e8",
  "Multi-functional_Department": "\u591a\u804c\u80fd\u90e8"
};

function initAllGlbDeptZoneReactiveState() {
  for (const c of F10_DEPT_ZONE_CONFIGS) {
    f10DeptZoneUi[c.id] = { present: false, count: 0 };
    f10DeptFenceVisibleById[c.id] = false;
    f10DeptLegendLabelVisibleById[c.id] = false;
  }
  for (const c of F11_DEPT_ZONE_CONFIGS) {
    f11DeptZoneUi[c.id] = { present: false, count: 0 };
    f11DeptFenceVisibleById[c.id] = false;
    f11DeptLegendLabelVisibleById[c.id] = false;
  }
}

initAllGlbDeptZoneReactiveState();

function deptLegendSwatchStyle(cfg: GlbDeptZoneCfg): CSSProperties {
  const [r, g, b] = cfg.rgb255;
  return { background: `rgb(${r}, ${g}, ${b})` };
}

function deptZoneLegendTitle(floorId: GlbSeatFloorId, cfg: GlbDeptZoneCfg): string {
  const ui = floorId === "f10" ? f10DeptZoneUi : f11DeptZoneUi;
  if (ui[cfg.id]?.present) {
    return `${cfg.labelZh}\uff1a\u70b9\u51fb\u663e\u793a\u6216\u9690\u85cf\u56f4\u680f`;
  }
  const names = [cfg.meshBase, ...(cfg.meshAliases || [])].join("\u3001");
  return `\u672a\u5339\u914d\u5230\u6a21\u578b\uff1a\u7269\u4f53\u540d\u9700\u4e3a ${names} \u4e4b\u4e00\uff08\u53ef\u5e26 .001\u3001_001 \u7b49\u540e\u7f00\uff09`;
}

watch(
  () => props.deskInfoPoint,
  (p) => {
    if (!p || p.type !== "desk") {
      selectedPointId.value = null;
    } else {
      selectedPointId.value = p.id;
    }
  },
  { immediate: true }
);

const deskBadgeFilterActive = computed(() => Boolean(props.deskBadgeOnlyIds?.length));

function seatSlotIdMatchesAny(pointId: string, ids: string[]): boolean {
  const n = normalizeSeatOverlayLookupKey(pointId);
  return ids.some((id) => id === pointId || normalizeSeatOverlayLookupKey(id) === n);
}

function submitDeskNameSearch() {
  const q = deskSearchDraft.value.trim();
  if (!q) {
    return;
  }
  activeLabelTab.value = "desk";
  emit("desk-name-search", q);
}

function clearDeskNameSearch() {
  deskSearchDraft.value = "";
  emit("desk-search-clear");
}

function focusCameraOnDeskPointIfOnFloor(floor: SeatMapFloor, pointId: string) {
  if (!camera || !controls) {
    return;
  }
  const point = floor.points.find(
    (p) =>
      p.type === "desk" &&
      (p.id === pointId || normalizeSeatOverlayLookupKey(p.id) === normalizeSeatOverlayLookupKey(pointId))
  );
  if (!point) {
    return;
  }
  const pointPos = resolveScenePosition(point.markerName || point.id, point.x, point.z);
  const target = new THREE.Vector3(pointPos.x, 0, pointPos.z);
  controls.target.copy(target);
  camera.up.copy(TOP_DOWN_CAMERA_UP);
  camera.position.set(target.x, INITIAL_CAMERA_POSITION.y, target.z);
  camera.lookAt(target);
  camera.updateProjectionMatrix();
  controls.update();
  clampControlsToFloor(floor);
  updateBadgePositions();
}

let renderer: THREE.WebGLRenderer | null = null;
let scene: THREE.Scene | null = null;
/** 10F / 11F ???????????????????????? */
let f10AllDeptFencesGroup: THREE.Group | null = null;
let f11AllDeptFencesGroup: THREE.Group | null = null;
const f10DepartmentZoneMeshesByDeptId: Record<string, THREE.Mesh[]> = {};
const f11DepartmentZoneMeshesByDeptId: Record<string, THREE.Mesh[]> = {};
let camera: THREE.OrthographicCamera | null = null;
let animationId = 0;
let pointObjects: Array<{ mesh: THREE.Object3D; point: SeatMapPoint }> = [];
let floatingBeacons: Array<{ mesh: THREE.Object3D; baseY: number; phase: number }> = [];
let floatingLabels: Array<{ mesh: THREE.Object3D; baseY: number; phase: number }> = [];
let animatedGlowMaterials: Array<{ material: THREE.MeshStandardMaterial; base: number; amplitude: number; phase: number }> = [];
let disposableTextures: THREE.Texture[] = [];
let raycaster: THREE.Raycaster | null = null;
let pointer: THREE.Vector2 | null = null;
let controls: OrbitControls | null = null;
let pointerDown = { x: 0, y: 0 };
let ctrlRotatePressed = false;
const gltfLoader = new GLTFLoader();
const localSceneMarkersByFloor = ref<Record<string, Record<string, SceneMarker>>>({});
const localNamedMarkersByFloor = ref<Record<string, SceneNamedMarker[]>>({});
const MODEL_NORMALIZED_PLANAR_SPAN = 28;
const F10_WALL_COLOR = new THREE.Color("#8000ff");
const WORKSTATION_PARTITION_COLOR = new THREE.Color("#1d4ed8");
/** GLB ????? floor / Floor.001 ????????????? */
const FLOOR_GLB_MESH_WHITE = new THREE.Color(0xffffff);
/** 10F/11F ?????????????????????????????? */
const GLB_DEPT_FENCE_HEIGHT = 0.46;
const GLB_DEPT_FENCE_THICKNESS = 0.15;
const FUNCTION_ZONE_LABEL_MAP: Record<string, string> = {
  "10F-Sample_Room": "\u6837\u677f\u95f4",
  "F10-Meeting_Room_1": "1\u53f7\u4f1a\u8bae\u5ba4",
  "F10-Meeting_Room_2": "2\u53f7\u4f1a\u8bae\u5ba4",
  "F10-Meeting_Room_3": "3\u53f7\u4f1a\u8bae\u5ba4",
  "10F-Reception_Room_1": "1\u53f7\u63a5\u5f85\u5ba4",
  "10F-Reception_Room_2": "2\u53f7\u63a5\u5f85\u5ba4",
  "10F-Reception": "\u524d\u53f0",
  "10F-Stairs": "\u697c\u68af",
  "10F-Clean_room": "\u4fdd\u6d01\u5ba4",
  "10F-Storeroom": "\u5e93\u623f",
  "10F-Air_conditioned_Room": "\u7a7a\u8c03\u623f",
  "10F-Elevator_lobby": "\u7535\u68af\u95f4",
  "10F-Tea_Room": "\u8336\u6c34\u95f4",
  "10F-Women's_Restroom": "\u5973\u5395",
  "10F-Men's_Restroom": "\u7537\u5395",
  "11F-Store_room1": "\u5e93\u623f1",
  "11F-Store_room2": "\u5e93\u623f2",
  "11F-Store_room3": "\u5e93\u623f3",
  "11F-VIProom": "\u8d35\u5bbe\u5ba4",
  "11F-Reception": "\u524d\u53f0",
  "11F-Meeting_Room": "\u4f1a\u8bae\u5ba4",
  "11F-Women's_Restroom": "\u5973\u5395",
  "11F-Men's_Restroom": "\u7537\u5395",
  "11F-Computer_Room": "\u673a\u623f",
  "11F-Archives_Room1": "\u6863\u6848\u5ba41",
  "11F-Archives_Room2": "\u6863\u6848\u5ba42",
  "11F-Archives_Room3": "\u6863\u6848\u5ba43",
  "11F-Tea_Room": "\u8336\u6c34\u95f4"
};

function fireLabelByMarkerName(name: string): string | null {
  const normalized = name.replace(/[\s_-]+/g, "").toLowerCase();
  if (/^(10f|11f)firefighting/.test(normalized)) return "\u706d\u706b\u5668";
  if (/^(10f|11f)firehydrant/.test(normalized)) return "\u6d88\u9632\u6813";
  return null;
}

function functionZoneLabelByMarkerName(name: string): string | null {
  const n = String(name || "").trim();
  if (!n) return null;
  const direct = FUNCTION_ZONE_LABEL_MAP[n];
  if (direct) return direct;
  const base = n.replace(/(\.\d+)$/, "").replace(/(_\d+)$/, "");
  if (base !== n) {
    const byBase = FUNCTION_ZONE_LABEL_MAP[base];
    if (byBase) return byBase;
  }
  return null;
}

function getNormalizedPlanarSpanForFloor(floorId: string): number {
  // 10F ??????????????????????????????????????
  if (floorId === "f10") {
    return 30;
  }
  return MODEL_NORMALIZED_PLANAR_SPAN;
}

/** ???????????????????????? floor???? floor.001 / floor_001????????????? */
function matchesGlbFloorMeshName(raw: string): boolean {
  const n = String(raw || "").trim().toLowerCase();
  if (n === "floor") return true;
  if (n.startsWith("floor.") || n.startsWith("floor_")) return true;
  return false;
}

function applyGlbFloorWhiteTint(obj: THREE.Object3D, floorId: string) {
  const n = String(obj.name || "").trim();
  if (!matchesGlbFloorMeshName(n)) {
    return;
  }
  const canTintMesh = (mesh: THREE.Mesh) =>
    !(
      (floorId === "f11" && f11DeptTintedMeshUuids.has(mesh.uuid)) ||
      (floorId === "f10" && f10DeptTintedMeshUuids.has(mesh.uuid))
    );
  if (obj instanceof THREE.Mesh) {
    if (canTintMesh(obj)) {
      tintMeshMaterial(obj, FLOOR_GLB_MESH_WHITE);
    }
    return;
  }
  obj.traverse((ch) => {
    if (ch !== obj && ch instanceof THREE.Mesh && canTintMesh(ch)) {
      tintMeshMaterial(ch, FLOOR_GLB_MESH_WHITE);
    }
  });
}

function tintMeshMaterial(mesh: THREE.Mesh, color: THREE.Color) {
  const tintSingleMaterial = (material: THREE.Material): THREE.Material => {
    const candidate = material as THREE.Material & { color?: THREE.Color };
    if (!(candidate.color instanceof THREE.Color)) {
      return material;
    }
    const cloned = material.clone() as THREE.Material & { color?: THREE.Color };
    if (cloned.color instanceof THREE.Color) {
      cloned.color.copy(color);
    }
    return cloned;
  };

  const source = mesh.material;
  if (Array.isArray(source)) {
    mesh.material = source.map((mat) => tintSingleMaterial(mat));
    return;
  }
  mesh.material = tintSingleMaterial(source);
}

/** ????????????????????????? Blender/gltf ?????? .001??_001 ?? */
function matchesGlbDeptZoneMeshName(raw: string, meshBase: string): boolean {
  const n = String(raw || "").trim();
  const base = String(meshBase || "").trim();
  const nl = n.toLowerCase();
  const bl = base.toLowerCase();
  if (nl === bl) return true;
  if (nl.startsWith(`${bl}.`) || nl.startsWith(`${bl}_`)) return true;
  return false;
}

function f10DeptLegendMarkerNameByDeptId(deptId: string): string {
  return `10F-${deptId}`;
}

function f11DeptLegendMarkerNameByDeptId(deptId: string): string {
  return `11F-${deptId}`;
}

function resolveDeptZoneConfigByObjectName(raw: string, configs: GlbDeptZoneCfg[]): GlbDeptZoneCfg | null {
  const n = String(raw || "").trim();
  for (const cfg of configs) {
    if (matchesGlbDeptZoneMeshName(n, cfg.meshBase)) {
      return cfg;
    }
    const aliases = cfg.meshAliases;
    if (!aliases?.length) continue;
    for (const alt of aliases) {
      if (matchesGlbDeptZoneMeshName(n, alt)) {
        return cfg;
      }
    }
  }
  return null;
}

const f10DeptTintedMeshUuids = new Set<string>();
const f11DeptTintedMeshUuids = new Set<string>();

function resetDeptZoneRuntimeForModelLoad(floorId: GlbSeatFloorId) {
  disposeDeptZoneFenceResources(floorId);
  const configs = floorId === "f10" ? F10_DEPT_ZONE_CONFIGS : F11_DEPT_ZONE_CONFIGS;
  const uuidSet = floorId === "f10" ? f10DeptTintedMeshUuids : f11DeptTintedMeshUuids;
  const meshByDept = floorId === "f10" ? f10DepartmentZoneMeshesByDeptId : f11DepartmentZoneMeshesByDeptId;
  const ui = floorId === "f10" ? f10DeptZoneUi : f11DeptZoneUi;
  const fenceVis = floorId === "f10" ? f10DeptFenceVisibleById : f11DeptFenceVisibleById;
  uuidSet.clear();
  for (const c of configs) {
    meshByDept[c.id] = [];
    ui[c.id] = { present: false, count: 0 };
    fenceVis[c.id] = false;
    if (floorId === "f10") {
      f10DeptLegendLabelVisibleById[c.id] = false;
    }
    if (floorId === "f11") {
      f11DeptLegendLabelVisibleById[c.id] = false;
    }
  }
}

function tintDeptZoneMeshOnce(mesh: THREE.Mesh, cfg: GlbDeptZoneCfg, floorId: GlbSeatFloorId) {
  const uuidSet = floorId === "f10" ? f10DeptTintedMeshUuids : f11DeptTintedMeshUuids;
  if (uuidSet.has(mesh.uuid)) {
    return;
  }
  uuidSet.add(mesh.uuid);
  const meshByDept = floorId === "f10" ? f10DepartmentZoneMeshesByDeptId : f11DepartmentZoneMeshesByDeptId;
  const colorMap = floorId === "f10" ? F10_DEPT_ZONE_COLOR_BY_ID : F11_DEPT_ZONE_COLOR_BY_ID;
  const ui = floorId === "f10" ? f10DeptZoneUi : f11DeptZoneUi;
  const list = meshByDept[cfg.id];
  if (list) {
    list.push(mesh);
  }
  const col = colorMap.get(cfg.id);
  if (col) {
    tintMeshMaterial(mesh, col);
  }
  const prev = ui[cfg.id];
  ui[cfg.id] = {
    present: true,
    count: (prev?.count || 0) + 1
  };
}

function applyDeptZoneTint(obj: THREE.Object3D, floorId: GlbSeatFloorId) {
  const configs = floorId === "f10" ? F10_DEPT_ZONE_CONFIGS : F11_DEPT_ZONE_CONFIGS;
  const n = String(obj.name || "").trim();
  const cfg = resolveDeptZoneConfigByObjectName(n, configs);
  if (!cfg) {
    return;
  }
  if (obj instanceof THREE.Mesh) {
    tintDeptZoneMeshOnce(obj, cfg, floorId);
    return;
  }
  obj.traverse((ch) => {
    if (ch !== obj && ch instanceof THREE.Mesh) {
      tintDeptZoneMeshOnce(ch, cfg, floorId);
    }
  });
}

function disposeDeptZoneFenceResources(floorId: GlbSeatFloorId) {
  const group = floorId === "f10" ? f10AllDeptFencesGroup : f11AllDeptFencesGroup;
  if (!group) {
    return;
  }
  const mats = group.userData.fenceMaterials as THREE.MeshBasicMaterial[] | undefined;
  group.traverse((o) => {
    if (o instanceof THREE.Mesh) {
      o.geometry?.dispose();
    }
  });
  mats?.forEach((m) => m.dispose());
  const parent = group.parent;
  if (parent) {
    parent.remove(group);
  }
  if (floorId === "f10") {
    f10AllDeptFencesGroup = null;
  } else {
    f11AllDeptFencesGroup = null;
  }
}

function addBlackRectFenceAroundBox3(group: THREE.Group, box: THREE.Box3, mat: THREE.MeshBasicMaterial) {
  const min = box.min;
  const max = box.max;
  const xw = Math.max(max.x - min.x, GLB_DEPT_FENCE_THICKNESS);
  const zw = Math.max(max.z - min.z, GLB_DEPT_FENCE_THICKNESS);
  const t = GLB_DEPT_FENCE_THICKNESS;
  const h = GLB_DEPT_FENCE_HEIGHT;
  const yMid = min.y + h / 2;
  const cx = (min.x + max.x) / 2;
  const cz = (min.z + max.z) / 2;

  const south = new THREE.Mesh(new THREE.BoxGeometry(xw, h, t), mat);
  south.position.set(cx, yMid, min.z);
  group.add(south);

  const north = new THREE.Mesh(new THREE.BoxGeometry(xw, h, t), mat);
  north.position.set(cx, yMid, max.z);
  group.add(north);

  const west = new THREE.Mesh(new THREE.BoxGeometry(t, h, zw), mat);
  west.position.set(min.x, yMid, cz);
  group.add(west);

  const east = new THREE.Mesh(new THREE.BoxGeometry(t, h, zw), mat);
  east.position.set(max.x, yMid, cz);
  group.add(east);
}

const _f11FenceV0 = new THREE.Vector3();
const _f11FenceV1 = new THREE.Vector3();
const _f11FenceV2 = new THREE.Vector3();
const _f11FenceE12 = new THREE.Vector3();
const _f11FenceE13 = new THREE.Vector3();
const _f11FenceN = new THREE.Vector3();
const _f11FenceDir = new THREE.Vector3();
const _f11FenceLocalX = new THREE.Vector3(1, 0, 0);
const _f11FenceQuat = new THREE.Quaternion();

function edgeKeyForFence(i: number, j: number): string {
  return i < j ? `${i}|${j}` : `${j}|${i}`;
}

/**
 * ?????????????????????????????????????????????????????????????????? + ???????
 * ???????????????????????????????????????????????? AABB ?????
 */
function extractFootprintBoundaryLoopsWorld(mesh: THREE.Mesh): THREE.Vector3[][] {
  const src = mesh.geometry;
  if (!src || !(src instanceof THREE.BufferGeometry) || !src.attributes.position) {
    return [];
  }
  mesh.updateWorldMatrix(true, true);
  let geom = src.clone();
  geom.applyMatrix4(mesh.matrixWorld);
  const box = new THREE.Box3().setFromBufferAttribute(geom.attributes.position as THREE.BufferAttribute);
  if (box.isEmpty()) {
    geom.dispose();
    return [];
  }
  const span = Math.max(box.max.x - box.min.x, box.max.z - box.min.z, 1e-6);
  const weldEps = THREE.MathUtils.clamp(span * 2e-4, 1e-4, 0.04);
  const mergedGeom = mergeVertices(geom, weldEps);
  geom.dispose();
  geom = mergedGeom;

  const pos = geom.attributes.position as THREE.BufferAttribute;
  const arr = pos.array as Float32Array;
  const indexAttr = geom.index;
  if (!indexAttr || indexAttr.count < 9) {
    geom.dispose();
    return [];
  }
  const idxArr = indexAttr.array as Uint32Array | Uint16Array;

  const meshMinY = box.min.y;
  const meshMaxY = box.max.y;
  const height = Math.max(meshMaxY - meshMinY, 1e-6);
  const bottomBand = Math.max(0.04, height * 0.09);

  const triCount = indexAttr.count / 3;
  const bottomTris = new Set<number>();
  for (let t = 0; t < triCount; t++) {
    const i0 = idxArr[t * 3] * 3;
    const i1 = idxArr[t * 3 + 1] * 3;
    const i2 = idxArr[t * 3 + 2] * 3;
    _f11FenceV0.set(arr[i0], arr[i0 + 1], arr[i0 + 2]);
    _f11FenceV1.set(arr[i1], arr[i1 + 1], arr[i1 + 2]);
    _f11FenceV2.set(arr[i2], arr[i2 + 1], arr[i2 + 2]);
    _f11FenceE12.subVectors(_f11FenceV1, _f11FenceV0);
    _f11FenceE13.subVectors(_f11FenceV2, _f11FenceV0);
    _f11FenceN.crossVectors(_f11FenceE12, _f11FenceE13);
    const nl = _f11FenceN.length();
    if (nl < 1e-14) continue;
    _f11FenceN.multiplyScalar(1 / nl);
    if (_f11FenceN.y < 0.28) continue;
    const minTy = Math.min(_f11FenceV0.y, _f11FenceV1.y, _f11FenceV2.y);
    const centroidY = (_f11FenceV0.y + _f11FenceV1.y + _f11FenceV2.y) / 3;
    if (minTy > meshMinY + bottomBand * 1.05) continue;
    if (centroidY > meshMinY + bottomBand * 1.65) continue;
    bottomTris.add(t);
  }
  if (!bottomTris.size) {
    geom.dispose();
    return [];
  }

  const edgeUse = new Map<string, number>();
  const bump = (a: number, b: number) => {
    const k = edgeKeyForFence(a, b);
    edgeUse.set(k, (edgeUse.get(k) || 0) + 1);
  };
  for (const t of bottomTris) {
    const ia = idxArr[t * 3];
    const ib = idxArr[t * 3 + 1];
    const ic = idxArr[t * 3 + 2];
    bump(ia, ib);
    bump(ib, ic);
    bump(ic, ia);
  }

  const boundaryEdges: Array<[number, number]> = [];
  for (const [k, c] of edgeUse) {
    if (c !== 1) continue;
    const [sa, sb] = k.split("|").map(Number);
    boundaryEdges.push([sa, sb]);
  }
  if (boundaryEdges.length < 3) {
    geom.dispose();
    return [];
  }

  const adj = new Map<number, number[]>();
  for (const [a, b] of boundaryEdges) {
    if (!adj.has(a)) adj.set(a, []);
    if (!adj.has(b)) adj.set(b, []);
    adj.get(a)!.push(b);
    adj.get(b)!.push(a);
  }

  const usedEdge = new Set<string>();
  const loopsIdx: number[][] = [];
  for (const [a0, b0] of boundaryEdges) {
    const k0 = edgeKeyForFence(a0, b0);
    if (usedEdge.has(k0)) continue;
    const loop: number[] = [a0];
    let prev = a0;
    let cur = b0;
    usedEdge.add(edgeKeyForFence(prev, cur));
    let guard = 0;
    while (cur !== a0 && guard++ < 200000) {
      loop.push(cur);
      const neigh = adj.get(cur);
      if (!neigh?.length) break;
      const next = neigh.find((n) => n !== prev && !usedEdge.has(edgeKeyForFence(cur, n)));
      if (next === undefined) break;
      usedEdge.add(edgeKeyForFence(cur, next));
      prev = cur;
      cur = next;
    }
    if (cur === a0 && loop.length >= 3) {
      loopsIdx.push(loop);
    }
  }

  const posSnap = geom.attributes.position as THREE.BufferAttribute;
  const vertsCopy = new Float32Array(posSnap.array as Float32Array);
  geom.dispose();

  const minLoopPerimeter = Math.max(0.06, span * 0.004);
  const loops: THREE.Vector3[][] = [];
  for (const loopIdx of loopsIdx) {
    const raw: THREE.Vector3[] = loopIdx.map((vi) => {
      const o = vi * 3;
      return new THREE.Vector3(vertsCopy[o], vertsCopy[o + 1], vertsCopy[o + 2]);
    });
    const simplified = simplifyFenceLoopCollinearXZ(raw);
    let per = 0;
    for (let i = 0; i < simplified.length; i++) {
      const a = simplified[i];
      const b = simplified[(i + 1) % simplified.length];
      per += Math.hypot(b.x - a.x, b.z - a.z);
    }
    if (per >= minLoopPerimeter && simplified.length >= 3) {
      loops.push(simplified);
    }
  }
  return loops;
}

function simplifyFenceLoopCollinearXZ(pts: THREE.Vector3[]): THREE.Vector3[] {
  const n = pts.length;
  if (n < 4) return pts;
  const out: THREE.Vector3[] = [];
  for (let i = 0; i < n; i++) {
    const p0 = pts[(i - 1 + n) % n];
    const p1 = pts[i];
    const p2 = pts[(i + 1) % n];
    const e1x = p1.x - p0.x;
    const e1z = p1.z - p0.z;
    const e2x = p2.x - p1.x;
    const e2z = p2.z - p1.z;
    const d1 = Math.hypot(e1x, e1z);
    const d2 = Math.hypot(e2x, e2z);
    if (d1 < 1e-8 || d2 < 1e-8) continue;
    const cross = e1x * e2z - e1z * e2x;
    const sinA = Math.abs(cross) / (d1 * d2);
    if (sinA < 2e-4) continue;
    out.push(p1.clone());
  }
  return out.length >= 3 ? out : pts;
}

function addFenceAlongBoundaryLoopWorld(group: THREE.Group, loop: THREE.Vector3[], mat: THREE.MeshBasicMaterial) {
  const h = GLB_DEPT_FENCE_HEIGHT;
  const t = GLB_DEPT_FENCE_THICKNESS;
  const n = loop.length;
  if (n < 2) return;
  for (let i = 0; i < n; i++) {
    const a = loop[i];
    const b = loop[(i + 1) % n];
    const dx = b.x - a.x;
    const dz = b.z - a.z;
    const len = Math.max(Math.hypot(dx, dz), 1e-8);
    const midX = (a.x + b.x) * 0.5;
    const midZ = (a.z + b.z) * 0.5;
    const baseY = Math.min(a.y, b.y);
    const yMid = baseY + h * 0.5;
    _f11FenceDir.set(dx / len, 0, dz / len);
    _f11FenceQuat.setFromUnitVectors(_f11FenceLocalX, _f11FenceDir);
    const wall = new THREE.Mesh(new THREE.BoxGeometry(len, h, t), mat);
    wall.position.set(midX, yMid, midZ);
    wall.quaternion.copy(_f11FenceQuat);
    group.add(wall);
  }
}

/** ????????? Mesh ??????????????????? group????????????? */
function appendDeptFenceMeshesToGroup(target: THREE.Group, meshes: THREE.Mesh[], mat: THREE.MeshBasicMaterial) {
  for (const mesh of meshes) {
    mesh.updateWorldMatrix(true, true);
    const loops = extractFootprintBoundaryLoopsWorld(mesh);
    let placed = false;
    if (loops.length) {
      for (const loop of loops) {
        if (loop.length >= 3) {
          addFenceAlongBoundaryLoopWorld(target, loop, mat);
          placed = true;
        }
      }
    }
    if (!placed) {
      const box = new THREE.Box3().setFromObject(mesh);
      if (!box.isEmpty()) {
        addBlackRectFenceAroundBox3(target, box, mat);
      }
    }
  }
}

function syncDeptZoneFencesToScene(floorId: GlbSeatFloorId) {
  if (!scene) {
    return;
  }
  if (props.activeFloorId !== floorId) {
    disposeDeptZoneFenceResources(floorId);
    return;
  }
  disposeDeptZoneFenceResources(floorId);
  const configs = floorId === "f10" ? F10_DEPT_ZONE_CONFIGS : F11_DEPT_ZONE_CONFIGS;
  const fenceVis = floorId === "f10" ? f10DeptFenceVisibleById : f11DeptFenceVisibleById;
  const meshByDept = floorId === "f10" ? f10DepartmentZoneMeshesByDeptId : f11DepartmentZoneMeshesByDeptId;

  const mat = new THREE.MeshBasicMaterial({ color: 0x000000 });
  const root = new THREE.Group();
  root.name = floorId === "f10" ? "F10AllDeptFences" : "F11AllDeptFences";
  root.userData.fenceMaterials = [mat];

  let any = false;
  for (const c of configs) {
    if (!fenceVis[c.id]) continue;
    const meshes = meshByDept[c.id] || [];
    if (!meshes.length) {
      fenceVis[c.id] = false;
      continue;
    }
    const sub = new THREE.Group();
    sub.name = `${floorId}_Fence_${c.id}`;
    appendDeptFenceMeshesToGroup(sub, meshes, mat);
    if (sub.children.length) {
      root.add(sub);
      any = true;
    } else {
      fenceVis[c.id] = false;
    }
  }
  if (any) {
    if (floorId === "f10") {
      f10AllDeptFencesGroup = root;
    } else {
      f11AllDeptFencesGroup = root;
    }
    scene.add(root);
  } else {
    mat.dispose();
  }
}

function onDeptZoneLegendClick(floorId: GlbSeatFloorId, deptId: string) {
  if (props.activeFloorId !== floorId) {
    return;
  }
  const ui = floorId === "f10" ? f10DeptZoneUi : f11DeptZoneUi;
  const fenceVis = floorId === "f10" ? f10DeptFenceVisibleById : f11DeptFenceVisibleById;
  if (!ui[deptId]?.present) {
    return;
  }
  fenceVis[deptId] = !fenceVis[deptId];
  if (floorId === "f10") {
    // 10F ???????????????????????????/??????????
    f10DeptLegendLabelVisibleById[deptId] = fenceVis[deptId];
  }
  if (floorId === "f11") {
    // 11F???? 10F ????????????????????????????????
    f11DeptLegendLabelVisibleById[deptId] = fenceVis[deptId];
  }
  syncDeptZoneFencesToScene(floorId);
}

function syncControlsMouseMode() {
  if (!controls) return;
  const canRotate = Boolean(props.interactive) && ctrlRotatePressed;
  controls.enableRotate = canRotate;
  controls.mouseButtons.LEFT = THREE.MOUSE.PAN;
  controls.mouseButtons.RIGHT = canRotate ? THREE.MOUSE.ROTATE : THREE.MOUSE.PAN;
}

function applyZoomLimitsByFloor(floorId: string) {
  if (!controls) return;
  if (floorId === "f10" || floorId === "f11") {
    // 10F/11F ???????????????????????????????????????
    controls.minZoom = 0.001;
    controls.maxZoom = Number.POSITIVE_INFINITY;
    return;
  }
  controls.minZoom = 0.82;
  controls.maxZoom = 2.1;
}

function getActiveMarkerMap() {
  const external = props.sceneMarkersByFloor?.[props.activeFloorId] || {};
  const local = localSceneMarkersByFloor.value[props.activeFloorId] || {};
  return { ...external, ...local };
}

function resolveScenePosition(markerName: string | undefined, x: number, z: number, y = 0) {
  if (!markerName) {
    return { x, y, z };
  }
  const marker = getActiveMarkerMap()[markerName];
  if (!marker) {
    return { x, y, z };
  }
  return {
    x: marker.x,
    y: marker.y ?? y,
    z: marker.z
  };
}

function normalizeSeatOverlayLookupKey(raw: string): string {
  return String(raw || "")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

function deskMaintenanceKind(pointId: string): "it" | "daily" | "both" | null {
  const map = props.maintenanceSeatOverlayBySlot;
  if (!map || !pointId) {
    return null;
  }
  const o = map[pointId] ?? map[normalizeSeatOverlayLookupKey(pointId)];
  if (!o) {
    return null;
  }
  const hi = Boolean(o.has_it);
  const hd = Boolean(o.has_daily);
  if (hi && hd) {
    return "both";
  }
  if (hd) {
    return "daily";
  }
  if (hi) {
    return "it";
  }
  return null;
}

function statusColor(point: SeatMapPoint): string {
  if (point.type === "desk") {
    const mk = deskMaintenanceKind(point.id);
    if (mk === "both") return "#ef4444";
    if (mk === "daily") return "#a855f7";
    if (mk === "it") return "#eab308";
  }
  if (point.status === "warning") return "#f97316";
  if (point.status === "repair") return "#ef4444";
  if (point.status === "empty") return "#94a3b8";
  if (point.type === "device") return "#06b6d4";
  return "#2563eb";
}

function roomAccent(room: SeatMapRoom): string {
  if (room.type === "meeting") return "#a855f7";
  if (room.type === "wc") return "#22d3ee";
  if (room.type === "supply") return "#38bdf8";
  if (room.type === "service") return "#10b981";
  return "#60a5fa";
}

function roomFloorColor(room: SeatMapRoom): string {
  if (room.type === "meeting") return "#181d35";
  if (room.type === "wc") return "#102433";
  if (room.type === "supply") return "#14223c";
  if (room.type === "service") return "#10291f";
  return "#131a2a";
}

function zoneAccent(zone: { id: string; name: string }): string {
  if (zone.id.includes("core")) return "#38bdf8";
  if (zone.id.includes("south")) return "#10b981";
  if (zone.id.includes("west") || zone.id.includes("left")) return "#a855f7";
  if (zone.id.includes("east")) return "#f472b6";
  return "#22d3ee";
}

function markClickable(object: THREE.Object3D, pointId: string) {
  object.userData.pointId = pointId;
  object.traverse((child) => {
    child.userData.pointId = pointId;
  });
}

function rememberAnimatedMaterial(
  material: THREE.MeshStandardMaterial,
  base: number,
  amplitude: number,
  phase: number
) {
  animatedGlowMaterials.push({ material, base, amplitude, phase });
}

function createLabelSprite(text: string, accent: string) {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 96;
  const ctx = canvas.getContext("2d");
  if (!ctx) {
    return null;
  }

  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.shadowColor = accent;
  ctx.shadowBlur = 18;
  ctx.fillStyle = "rgba(8, 15, 34, 0.86)";
  ctx.beginPath();
  ctx.roundRect(10, 12, 236, 70, 18);
  ctx.fill();
  ctx.strokeStyle = accent;
  ctx.lineWidth = 4;
  ctx.stroke();
  ctx.shadowColor = accent;
  ctx.shadowBlur = 16;
  ctx.fillStyle = "#ffffff";
  ctx.font = "700 28px sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(text, canvas.width / 2, canvas.height / 2 + 1);

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  disposableTextures.push(texture);
  const sprite = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: texture,
      transparent: true,
      depthWrite: false,
      color: "#ffffff"
    })
  );
  sprite.scale.set(2.6, 0.9, 1);
  return sprite;
}

function createGlowStrip(width: number, depth: number, color: string, phase: number) {
  const material = new THREE.MeshStandardMaterial({
    color,
    emissive: color,
    emissiveIntensity: 1.35,
    transparent: true,
    opacity: 0.98,
    metalness: 0.18,
    roughness: 0.1
  });
  rememberAnimatedMaterial(material, 1.28, 0.62, phase);
  return new THREE.Mesh(new THREE.BoxGeometry(width, 0.08, depth), material);
}

function createLightBar(width: number, depth: number, color: string, phase: number) {
  const material = new THREE.MeshStandardMaterial({
    color: "#f8fafc",
    emissive: color,
    emissiveIntensity: 1.9,
    transparent: true,
    opacity: 0.98,
    metalness: 0.08,
    roughness: 0.04
  });
  rememberAnimatedMaterial(material, 1.76, 0.48, phase);
  return new THREE.Mesh(new THREE.BoxGeometry(width, 0.035, depth), material);
}

function getFloorOutline(floor: SeatMapFloor): SeatMapOutlinePoint[] {
  return floor.outline || [
    { x: -SCENE_WIDTH / 2, z: -SCENE_DEPTH / 2 },
    { x: SCENE_WIDTH / 2, z: -SCENE_DEPTH / 2 },
    { x: SCENE_WIDTH / 2, z: SCENE_DEPTH / 2 },
    { x: -SCENE_WIDTH / 2, z: SCENE_DEPTH / 2 }
  ];
}

function getOutlineBounds(outline: SeatMapOutlinePoint[]) {
  return outline.reduce(
    (acc, point) => ({
      minX: Math.min(acc.minX, point.x),
      maxX: Math.max(acc.maxX, point.x),
      minZ: Math.min(acc.minZ, point.z),
      maxZ: Math.max(acc.maxZ, point.z)
    }),
    {
      minX: Number.POSITIVE_INFINITY,
      maxX: Number.NEGATIVE_INFINITY,
      minZ: Number.POSITIVE_INFINITY,
      maxZ: Number.NEGATIVE_INFINITY
    }
  );
}

function createOutlineFloor(outline: SeatMapOutlinePoint[], y: number, material: THREE.Material) {
  const shape = new THREE.Shape();
  outline.forEach((point, index) => {
    if (index === 0) {
      shape.moveTo(point.x, point.z);
    } else {
      shape.lineTo(point.x, point.z);
    }
  });
  shape.closePath();
  const mesh = new THREE.Mesh(new THREE.ShapeGeometry(shape), material);
  mesh.rotation.x = -Math.PI / 2;
  mesh.position.y = y;
  return mesh;
}

function addOutlineBar(
  targetScene: THREE.Scene,
  start: SeatMapOutlinePoint,
  end: SeatMapOutlinePoint,
  color: string,
  phase: number,
  y = -0.16
) {
  const dx = end.x - start.x;
  const dz = end.z - start.z;
  const length = Math.hypot(dx, dz);
  const bar = createLightBar(0.05, length + 0.08, color, phase);
  bar.position.set((start.x + end.x) / 2, y, (start.z + end.z) / 2);
  bar.rotation.y = Math.atan2(dx, dz);
  targetScene.add(bar);
}

function addOuterDecoration(targetScene: THREE.Scene, outline: SeatMapOutlinePoint[]) {
  const bounds = getOutlineBounds(outline);
  const framePadding = 2.1;
  const frameWidth = bounds.maxX - bounds.minX + framePadding * 2;
  const frameDepth = bounds.maxZ - bounds.minZ + framePadding * 2;
  const centerX = (bounds.minX + bounds.maxX) / 2;
  const centerZ = (bounds.minZ + bounds.maxZ) / 2;

  const outerFrame = new THREE.Mesh(
    new THREE.BoxGeometry(frameWidth, 0.06, frameDepth),
    new THREE.MeshStandardMaterial({
      color: "#0b1220",
      emissive: "#0f172a",
      emissiveIntensity: 0.02,
      transparent: true,
      opacity: 0.3,
      metalness: 0.28,
      roughness: 0.22
    })
  );
  outerFrame.position.set(centerX, -0.28, centerZ);
  outerFrame.receiveShadow = true;
  targetScene.add(outerFrame);

  const ringSpecs = [
    { padding: 5.2, opacity: 0.14 },
    { padding: 10.5, opacity: 0.08 },
    { padding: 18.5, opacity: 0.04 }
  ] as const;

  for (const ring of ringSpecs) {
    const width = bounds.maxX - bounds.minX + ring.padding * 2;
    const depth = bounds.maxZ - bounds.minZ + ring.padding * 2;
    const plate = new THREE.Mesh(
      new THREE.BoxGeometry(width, 0.04, depth),
      new THREE.MeshStandardMaterial({
        color: "#0b1220",
        emissive: "#0f172a",
        emissiveIntensity: 0.01,
        transparent: true,
        opacity: ring.opacity,
        metalness: 0.24,
        roughness: 0.28
      })
    );
    plate.position.set(centerX, -0.34, centerZ);
    plate.receiveShadow = true;
    targetScene.add(plate);
  }

  const decoPanels = [
    { x: bounds.minX - 1.55, z: bounds.minZ - 0.85, w: 1.2, d: 0.8, color: "#38bdf8" },
    { x: bounds.maxX + 1.4, z: bounds.minZ - 0.75, w: 1.0, d: 0.8, color: "#a855f7" },
    { x: bounds.minX - 1.65, z: bounds.maxZ + 0.7, w: 1.4, d: 0.9, color: "#22d3ee" },
    { x: bounds.maxX + 1.55, z: bounds.maxZ + 0.8, w: 1.3, d: 0.9, color: "#818cf8" }
  ];

  for (const panel of decoPanels) {
    const base = new THREE.Mesh(
      new THREE.BoxGeometry(panel.w, 0.18, panel.d),
      new THREE.MeshStandardMaterial({
        color: "#111827",
        emissive: "#0f172a",
        emissiveIntensity: 0.02,
        metalness: 0.32,
        roughness: 0.26
      })
    );
    base.position.set(panel.x, -0.12, panel.z);
    base.castShadow = true;
    base.receiveShadow = true;
    targetScene.add(base);
  }

  const islands = [
    { x: -30, z: -22, w: 4.8, d: 2.2, color: "#38bdf8" },
    { x: 28, z: -20, w: 4.2, d: 2.0, color: "#818cf8" },
    { x: -32, z: 21, w: 5.0, d: 2.4, color: "#22d3ee" },
    { x: 30, z: 23, w: 4.6, d: 2.2, color: "#a855f7" }
  ] as const;

  for (const island of islands) {
    const islandBase = new THREE.Mesh(
      new THREE.BoxGeometry(island.w, 0.16, island.d),
      new THREE.MeshStandardMaterial({
        color: "#111827",
        emissive: "#0f172a",
        emissiveIntensity: 0.02,
        metalness: 0.24,
        roughness: 0.28
      })
    );
    islandBase.position.set(island.x, -0.16, island.z);
    islandBase.castShadow = true;
    islandBase.receiveShadow = true;
    targetScene.add(islandBase);

    const islandTop = createGlowStrip(island.w * 0.92, island.d * 0.7, island.color, island.x * 0.1 + island.z * 0.2);
    islandTop.position.set(island.x, -0.03, island.z);
    targetScene.add(islandTop);

    const beacon = new THREE.Mesh(
      new THREE.CylinderGeometry(0.08, 0.08, 1.6, 12),
      new THREE.MeshStandardMaterial({
        color: "#cbd5e1",
        emissive: island.color,
        emissiveIntensity: 0.9,
        transparent: true,
        opacity: 0.88,
        metalness: 0.22,
        roughness: 0.14
      })
    );
    beacon.position.set(island.x, 0.75, island.z);
    beacon.castShadow = true;
    targetScene.add(beacon);
  }
}

function clampControlsToFloor(floor: SeatMapFloor) {
  if (!controls || !camera) {
    return;
  }
  const bounds = getOutlineBounds(getFloorOutline(floor));
  const minX = bounds.minX - PAN_LIMIT_PADDING;
  const maxX = bounds.maxX + PAN_LIMIT_PADDING;
  const minZ = bounds.minZ - PAN_LIMIT_PADDING;
  const maxZ = bounds.maxZ + PAN_LIMIT_PADDING;

  const nextTargetX = THREE.MathUtils.clamp(controls.target.x, minX, maxX);
  const nextTargetZ = THREE.MathUtils.clamp(controls.target.z, minZ, maxZ);
  const deltaX = nextTargetX - controls.target.x;
  const deltaZ = nextTargetZ - controls.target.z;

  if (deltaX !== 0 || deltaZ !== 0) {
    controls.target.x = nextTargetX;
    controls.target.z = nextTargetZ;
    camera.position.x += deltaX;
    camera.position.z += deltaZ;
  }
}

function addOutlineWall(
  targetScene: THREE.Scene,
  start: SeatMapOutlinePoint,
  end: SeatMapOutlinePoint,
  accent: string,
  phase: number,
  height = PERIMETER_WALL_HEIGHT
) {
  const dx = end.x - start.x;
  const dz = end.z - start.z;
  const length = Math.hypot(dx, dz);
  const group = new THREE.Group();

  const wall = new THREE.Mesh(
    new THREE.BoxGeometry(WALL_THICKNESS, height, length),
    new THREE.MeshStandardMaterial({
      color: "#273449",
      emissive: "#0f172a",
      emissiveIntensity: 0.01,
      metalness: 0.16,
      roughness: 0.64
    })
  );
  wall.castShadow = true;
  wall.receiveShadow = true;
  group.add(wall);

  const footLine = createLightBar(0.03, length + 0.04, accent, phase + 0.4);
  footLine.position.set(0, -height / 2 + 0.03, 0);
  group.add(footLine);

  group.position.set((start.x + end.x) / 2, height / 2 - 0.02, (start.z + end.z) / 2);
  group.rotation.y = Math.atan2(dx, dz);
  targetScene.add(group);
}

function createWallSegment(width: number, depth: number, height: number, accent: string, phase: number) {
  const group = new THREE.Group();

  const wall = new THREE.Mesh(
    new THREE.BoxGeometry(width, height, depth),
    new THREE.MeshStandardMaterial({
      color: "#273449",
      emissive: "#0f172a",
      emissiveIntensity: 0.01,
      metalness: 0.14,
      roughness: 0.66
    })
  );
  wall.castShadow = true;
  wall.receiveShadow = true;
  group.add(wall);

  if (width > depth) {
    const footLine = createLightBar(width + 0.03, 0.03, accent, phase + 0.5);
    footLine.position.set(0, -height / 2 + 0.03, 0);
    group.add(footLine);
  } else {
    const footLine = createLightBar(0.03, depth + 0.03, accent, phase + 0.5);
    footLine.position.set(0, -height / 2 + 0.03, 0);
    group.add(footLine);
  }

  return group;
}

function addWall(
  targetScene: THREE.Scene,
  x: number,
  z: number,
  width: number,
  depth: number,
  height: number,
  accent: string,
  phase: number
) {
  const wall = createWallSegment(width, depth, height, accent, phase);
  wall.position.set(x, height / 2 - 0.02, z);
  targetScene.add(wall);
}

function addRoom(targetScene: THREE.Scene, room: SeatMapRoom) {
  const accent = roomAccent(room);
  const height = room.height || ROOM_WALL_HEIGHT;
  const doorSize = room.doorSize || 1;
  const roomPos = resolveScenePosition(room.markerName || room.id, room.x, room.z);
  const roomX = roomPos.x;
  const roomZ = roomPos.z;

  const floorMesh = new THREE.Mesh(
    new THREE.BoxGeometry(room.width, 0.12, room.depth),
    new THREE.MeshStandardMaterial({
      color: roomFloorColor(room),
      emissive: "#0f172a",
      emissiveIntensity: 0.02,
      metalness: 0.28,
      roughness: 0.34
    })
  );
  floorMesh.position.set(roomX, -0.16, roomZ);
  floorMesh.receiveShadow = true;
  targetScene.add(floorMesh);

  const roomNorth = createLightBar(room.width + 0.04, 0.035, accent, roomX + roomZ);
  roomNorth.position.set(roomX, -0.08, roomZ - room.depth / 2 + 0.02);
  targetScene.add(roomNorth);

  const roomSouth = createLightBar(room.width + 0.04, 0.035, accent, roomX - roomZ);
  roomSouth.position.set(roomX, -0.08, roomZ + room.depth / 2 - 0.02);
  targetScene.add(roomSouth);

  const roomWest = createLightBar(0.035, room.depth + 0.04, accent, roomX * 0.3 + roomZ);
  roomWest.position.set(roomX - room.width / 2 + 0.02, -0.08, roomZ);
  targetScene.add(roomWest);

  const roomEast = createLightBar(0.035, room.depth + 0.04, accent, roomX * 0.3 - roomZ);
  roomEast.position.set(roomX + room.width / 2 - 0.02, -0.08, roomZ);
  targetScene.add(roomEast);

  const shouldShowLabel = room.type !== "office";
  const label = shouldShowLabel ? createLabelSprite(room.name, accent) : null;
  if (label) {
    label.position.set(roomX, ROOM_LABEL_HEIGHT, roomZ);
    targetScene.add(label);
    floatingLabels.push({
      mesh: label,
      baseY: label.position.y,
      phase: roomX * 0.35 + roomZ * 0.4
    });
  }

  const splitWall = (
    horizontal: boolean,
    coord: number,
    center: number,
    totalLength: number,
    leaveDoor: boolean,
    phaseSeed: number
  ) => {
    const segmentDepth = horizontal ? WALL_THICKNESS : totalLength;
    const segmentWidth = horizontal ? totalLength : WALL_THICKNESS;

    if (!leaveDoor || totalLength <= doorSize + 0.5) {
      addWall(
        targetScene,
        horizontal ? center : coord,
        horizontal ? coord : center,
        segmentWidth,
        segmentDepth,
        height,
        accent,
        phaseSeed
      );
      return;
    }

    const sideLength = (totalLength - doorSize) / 2;
    const offset = doorSize / 2 + sideLength / 2;
    addWall(
      targetScene,
      horizontal ? center - offset : coord,
      horizontal ? coord : center - offset,
      horizontal ? sideLength : WALL_THICKNESS,
      horizontal ? WALL_THICKNESS : sideLength,
      height,
      accent,
      phaseSeed
    );
    addWall(
      targetScene,
      horizontal ? center + offset : coord,
      horizontal ? coord : center + offset,
      horizontal ? sideLength : WALL_THICKNESS,
      horizontal ? WALL_THICKNESS : sideLength,
      height,
      accent,
      phaseSeed + 0.8
    );
  };

  splitWall(true, roomZ - room.depth / 2 + WALL_THICKNESS / 2, roomX, room.width, room.doorSide === "north", roomX);
  splitWall(true, roomZ + room.depth / 2 - WALL_THICKNESS / 2, roomX, room.width, room.doorSide === "south", roomX + 1.2);
  splitWall(false, roomX - room.width / 2 + WALL_THICKNESS / 2, roomZ, room.depth, room.doorSide === "west", roomZ + 0.4);
  splitWall(false, roomX + room.width / 2 - WALL_THICKNESS / 2, roomZ, room.depth, room.doorSide === "east", roomZ + 1.6);
}

function createSeatBeacon(point: SeatMapPoint) {
  const tint = statusColor(point);
  const pointPos = resolveScenePosition(point.markerName || point.id, point.x, point.z, (point.height || 0.4) + 0.2);
  const group = new THREE.Group();

  const pillar = new THREE.Mesh(
    new THREE.CylinderGeometry(0.028, 0.04, 0.88, 12),
    new THREE.MeshStandardMaterial({
      color: "#dbeafe",
      emissive: tint,
      emissiveIntensity: 0.56,
      transparent: true,
      opacity: 0.92,
      metalness: 0.24,
      roughness: 0.2
    })
  );
  pillar.position.set(0, 0.08, 0);
  group.add(pillar);

  const ringMaterial = new THREE.MeshStandardMaterial({
    color: tint,
    emissive: tint,
    emissiveIntensity: 1.08,
    transparent: true,
    opacity: 0.94,
    metalness: 0.24,
    roughness: 0.12
  });
  rememberAnimatedMaterial(ringMaterial, 1.05, 0.45, pointPos.x + pointPos.z);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.03, 18, 42), ringMaterial);
  ring.rotation.x = Math.PI / 2;
  ring.position.set(0, 0.62, 0);
  group.add(ring);

  const arrow = new THREE.Mesh(
    new THREE.ConeGeometry(0.09, 0.2, 20),
    new THREE.MeshBasicMaterial({
      color: "#ffffff",
      transparent: true,
      opacity: 0.96
    })
  );
  arrow.rotation.x = Math.PI;
  arrow.position.set(0, 0.92, 0);
  group.add(arrow);

  group.position.set(pointPos.x, pointPos.y, pointPos.z);
  markClickable(group, point.id);
  floatingBeacons.push({
    mesh: group,
    baseY: group.position.y,
    phase: pointPos.x * 0.7 + pointPos.z * 0.4
  });
  return group;
}

function createDeskObject(point: SeatMapPoint) {
  const group = new THREE.Group();
  const tint = statusColor(point);
  const pointPos = resolveScenePosition(point.markerName || point.id, point.x, point.z);
  const top = new THREE.Mesh(
    new THREE.BoxGeometry(point.width, 0.12, point.depth),
    new THREE.MeshStandardMaterial({
      color: point.status === "empty" ? "#475569" : "#dbeafe",
      emissive: point.status === "empty" ? "#111827" : "#1d4ed8",
      emissiveIntensity: point.status === "empty" ? 0.02 : 0.06,
      metalness: 0.32,
      roughness: 0.22
    })
  );
  top.position.y = 0.38;
  top.castShadow = true;
  top.receiveShadow = true;
  group.add(top);

  const base = new THREE.Mesh(
    new THREE.BoxGeometry(0.34, 0.34, point.depth * 0.76),
    new THREE.MeshStandardMaterial({
      color: "#0f172a",
      emissive: "#082f49",
      emissiveIntensity: 0.18,
      roughness: 0.42
    })
  );
  base.position.set(point.width * 0.18, 0.17, 0);
  base.castShadow = true;
  base.receiveShadow = true;
  group.add(base);

  const chairSeat = new THREE.Mesh(
    new THREE.BoxGeometry(point.width * 0.34, 0.12, point.depth * 0.34),
    new THREE.MeshStandardMaterial({
      color: "#1e293b",
      emissive: "#0f172a",
      emissiveIntensity: 0.08,
      roughness: 0.28
    })
  );
  chairSeat.position.set(-point.width * 0.22, 0.2, point.depth * 0.46);
  chairSeat.castShadow = true;
  chairSeat.receiveShadow = true;
  group.add(chairSeat);

  const chairBack = new THREE.Mesh(
    new THREE.BoxGeometry(point.width * 0.34, 0.3, 0.08),
    new THREE.MeshStandardMaterial({
      color: "#0f172a",
      emissive: "#082f49",
      emissiveIntensity: 0.08,
      roughness: 0.24
    })
  );
  chairBack.position.set(-point.width * 0.22, 0.36, point.depth * 0.58);
  chairBack.castShadow = true;
  chairBack.receiveShadow = true;
  group.add(chairBack);

  const edgeGlow = createGlowStrip(point.width + 0.04, 0.05, tint, pointPos.x + pointPos.z);
  edgeGlow.position.set(0, 0.44, -point.depth / 2 + 0.03);
  group.add(edgeGlow);

  const rearGlow = createLightBar(point.width * 0.52, 0.03, "#38bdf8", pointPos.x - pointPos.z);
  rearGlow.position.set(0.06, 0.46, point.depth / 2 - 0.04);
  group.add(rearGlow);

  group.position.set(pointPos.x, pointPos.y, pointPos.z);
  markClickable(group, point.id);
  return group;
}

function createDeviceObject(point: SeatMapPoint) {
  const group = new THREE.Group();
  const tint = statusColor(point);
  const pointPos = resolveScenePosition(point.markerName || point.id, point.x, point.z);
  const base = new THREE.Mesh(
    new THREE.BoxGeometry(point.width, point.height || 0.82, point.depth),
    new THREE.MeshStandardMaterial({
      color: "#111827",
      emissive: "#0f172a",
      emissiveIntensity: 0.03,
      metalness: 0.44,
      roughness: 0.28
    })
  );
  base.position.y = (point.height || 0.82) / 2;
  base.castShadow = true;
  base.receiveShadow = true;
  group.add(base);

  const screen = new THREE.Mesh(
    new THREE.BoxGeometry(point.width * 0.8, (point.height || 0.82) * 0.36, 0.04),
    new THREE.MeshStandardMaterial({
      color: "#0f172a",
      emissive: tint,
      emissiveIntensity: 1.12,
      metalness: 0.32,
      roughness: 0.16
    })
  );
  screen.position.set(0, (point.height || 0.82) * 0.7, point.depth / 2 + 0.03);
  screen.castShadow = true;
  group.add(screen);

  group.position.set(pointPos.x, pointPos.y, pointPos.z);
  markClickable(group, point.id);
  return group;
}

function createAreaObject(point: SeatMapPoint) {
  const tint = statusColor(point);
  const group = new THREE.Group();
  const pointPos = resolveScenePosition(point.markerName || point.id, point.x, point.z);
  const pad = new THREE.Mesh(
    new THREE.BoxGeometry(point.width, point.height || 0.2, point.depth),
    new THREE.MeshStandardMaterial({
      color: "#111827",
      emissive: "#0f172a",
      emissiveIntensity: 0.02,
      metalness: 0.3,
      roughness: 0.36
    })
  );
  pad.position.y = (point.height || 0.2) / 2;
  pad.receiveShadow = true;
  group.add(pad);

  const glow = createGlowStrip(point.width + 0.04, point.depth + 0.04, tint, pointPos.x - pointPos.z);
  glow.position.y = point.height || 0.2;
  group.add(glow);

  group.position.set(pointPos.x, pointPos.y, pointPos.z);
  markClickable(group, point.id);
  return group;
}

function createPointObject(point: SeatMapPoint) {
  if (point.type === "desk") {
    return createDeskObject(point);
  }
  if (point.type === "device") {
    return createDeviceObject(point);
  }
  return createAreaObject(point);
}

function normalizeSeatPointId(markerName: string): string {
  const normalized = markerName.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  return `desk-${normalized || "auto"}`;
}

function seatMarkerPatternByFloor(floorId: string): RegExp | null {
  if (floorId === "f10") return /^10F-SEAT/i;
  if (floorId === "f11") return /^11F-SEAT/i;
  return null;
}

function stripSeatPrefix(markerName: string, floorId: string): string {
  const pattern = seatMarkerPatternByFloor(floorId);
  if (!pattern) return markerName;
  return markerName.replace(pattern, "").replace(/^-+/, "").trim() || markerName;
}

function buildAutoDeskPoints(
  floorId: string,
  markers: Record<string, SceneMarker>,
  fallbackActions: SeatMapPoint["actions"]
): SeatMapPoint[] {
  const pattern = seatMarkerPatternByFloor(floorId);
  if (!pattern) return [];
  const seatMarkerEntries = Object.entries(markers)
    .filter(([name]) => pattern.test(name))
    .sort(([a], [b]) => a.localeCompare(b, "zh-Hans-CN", { sensitivity: "base", numeric: true }));

  return seatMarkerEntries.map(([markerName, marker]) => {
    const seatCode = stripSeatPrefix(markerName, floorId);
    return {
      id: normalizeSeatPointId(markerName),
      markerName,
      type: "desk",
      status: "normal",
      name: `${seatCode} \u5de5\u4f4d`,
      subtitle: "",
      description: "",
      x: marker.x,
      z: marker.z,
      width: 1.08,
      depth: 0.78,
      height: 0.38,
      actions: fallbackActions.map((action) => ({ ...action, id: `${markerName}-${action.id}` }))
    };
  });
}

async function loadFloorModelIfNeeded(targetScene: THREE.Scene, floor: SeatMapFloor): Promise<{
  loaded: boolean;
  floorPointsOverride: SeatMapPoint[] | null;
}> {
  const configuredAsset = floor.sceneBinding?.glbAssetName?.trim();
  const asset = floor.id === "f10" ? "10F_8" : floor.id === "f11" ? "11F_9" : configuredAsset;
  if (!asset) {
    return { loaded: false, floorPointsOverride: null };
  }
  try {
    const gltf = await new Promise<import("three/examples/jsm/loaders/GLTFLoader.js").GLTF>((resolve, reject) => {
      gltfLoader.load(`/model/${asset}.glb`, resolve, undefined, reject);
    });
    const model = gltf.scene;
    if (floor.id === "f10") {
      resetDeptZoneRuntimeForModelLoad("f10");
    }
    if (floor.id === "f11") {
      resetDeptZoneRuntimeForModelLoad("f11");
    }
    model.rotation.set(0, 0, 0);
    model.updateWorldMatrix(true, true);

    // ?????????? X/Z ?????????????????????? + ????
    const rawBox = new THREE.Box3().setFromObject(model);
    if (!rawBox.isEmpty()) {
      const rawSize = new THREE.Vector3();
      rawBox.getSize(rawSize);
      const planarSpan = Math.max(rawSize.x, rawSize.z);
      if (planarSpan > 1e-6) {
        const targetSpan = getNormalizedPlanarSpanForFloor(floor.id);
        const scale = targetSpan / planarSpan;
        model.scale.multiplyScalar(scale);
        model.updateWorldMatrix(true, true);
      }

      const normalizedBox = new THREE.Box3().setFromObject(model);
      const normalizedCenter = new THREE.Vector3();
      normalizedBox.getCenter(normalizedCenter);
      model.position.x -= normalizedCenter.x;
      model.position.z -= normalizedCenter.z;
      model.position.y -= normalizedBox.min.y;
      model.updateWorldMatrix(true, true);
    }

    targetScene.add(model);
    model.updateWorldMatrix(true, true);

    const markers: Record<string, SceneMarker> = {};
    const namedMarkers: SceneNamedMarker[] = [];
    model.traverse((obj) => {
      if (floor.id === "f10") {
        applyDeptZoneTint(obj, "f10");
      } else if (floor.id === "f11") {
        applyDeptZoneTint(obj, "f11");
      }
      if (floor.id === "f10" || floor.id === "f11") {
        applyGlbFloorWhiteTint(obj, floor.id);
      }
      if (!(obj instanceof THREE.Mesh)) return;
      const name = String(obj.name || "").trim();
      if (!name) return;
      if (floor.id === "f10" || floor.id === "f11") {
        if (
          !(
            (floor.id === "f11" && f11DeptTintedMeshUuids.has(obj.uuid)) ||
            (floor.id === "f10" && f10DeptTintedMeshUuids.has(obj.uuid))
          )
        ) {
          const lowered = name.toLowerCase();
          if (lowered.includes("wall")) {
            tintMeshMaterial(obj, F10_WALL_COLOR);
          } else if (lowered.includes("workstation_partition")) {
            tintMeshMaterial(obj, WORKSTATION_PARTITION_COLOR);
          }
        }
      }

      const box = new THREE.Box3().setFromObject(obj);
      if (box.isEmpty()) return;
      const center = new THREE.Vector3();
      box.getCenter(center);
      namedMarkers.push({ name, x: center.x, y: center.y, z: center.z });
      const seatPattern = seatMarkerPatternByFloor(floor.id);
      if (!seatPattern?.test(name)) return;
      markers[name] = { x: center.x, y: center.y, z: center.z };
    });
    if (namedMarkers.length) {
      localNamedMarkersByFloor.value = {
        ...localNamedMarkersByFloor.value,
        [floor.id]: namedMarkers
      };
    }
    if (Object.keys(markers).length) {
      localSceneMarkersByFloor.value = {
        ...localSceneMarkersByFloor.value,
        [floor.id]: markers
      };
      if (floor.id === "f10" || floor.id === "f11") {
        const fallbackActions = floor.points.find((p) => p.type === "desk")?.actions ?? [];
        return {
          loaded: true,
          floorPointsOverride: buildAutoDeskPoints(floor.id, markers, fallbackActions)
        };
      }
    }
    return { loaded: true, floorPointsOverride: null };
  } catch {
    return { loaded: false, floorPointsOverride: null };
  }
}

type AvatarBadge = {
  point: SeatMapPoint;
  label: string;
  maintenanceKind: "it" | "daily" | "both" | null;
};
type SceneTag = {
  id: string;
  markerName: string;
  label: string;
  kind: "fire" | "zone" | "dept";
  x: number;
  y: number;
  z: number;
};
type FireDrawerState = {
  markerName: string;
  label: string;
  items: FireEquipmentItem[];
};
type FireEditModalState = {
  markerName: string;
  equipmentType: FireEquipmentType;
  items: FireEquipmentItem[];
  selectedComponentKey: string;
  draft: {
    location: string;
    production_date: string;
    warranty_until: string;
  };
};

const activeFireDrawer = ref<FireDrawerState | null>(null);
const fireEditModal = ref<FireEditModalState | null>(null);
const fireEditSaving = ref(false);
const fireEditError = ref("");

const avatarBadges = computed<AvatarBadge[]>(() => {
  if (!activeFloor.value) {
    return [];
  }
  const only = props.deskBadgeOnlyIds;
  return activeFloor.value.points
    .filter((point) => point.type === "desk")
    .filter((point) => !only?.length || seatSlotIdMatchesAny(point.id, only))
    .map((point) => {
      const profile = props.pointProfiles?.[point.id];
      return {
        point,
        label: profile?.name?.trim() ? profile.name.trim().slice(0, 1) : "",
        maintenanceKind: deskMaintenanceKind(point.id)
      };
    });
});

const visibleDeptLegendTags = computed<SceneTag[]>(() => {
  const floorId = activeFloor.value?.id;
  const showAllDeptByTab = activeLabelTab.value === "all";
  if (floorId === "f10") {
    const markers = localNamedMarkersByFloor.value.f10 || [];
    const tags: SceneTag[] = [];
    let idx = 0;
    for (const cfg of F10_DEPT_ZONE_CONFIGS) {
      if (!showAllDeptByTab && !f10DeptLegendLabelVisibleById[cfg.id]) continue;
      const markerBase = f10DeptLegendMarkerNameByDeptId(cfg.id);
      for (const marker of markers) {
        if (!matchesGlbDeptZoneMeshName(marker.name, markerBase)) continue;
        tags.push({
          id: `dept-${cfg.id}-${idx}`,
          markerName: marker.name,
          label: cfg.labelZh,
          kind: "dept",
          x: marker.x,
          y: marker.y ?? 0,
          z: marker.z
        });
        idx += 1;
      }
    }
    return tags;
  }
  if (floorId === "f11") {
    const markers = localNamedMarkersByFloor.value.f11 || [];
    const tags: SceneTag[] = [];
    let idx = 0;
    for (const cfg of F11_DEPT_ZONE_CONFIGS) {
      if (!showAllDeptByTab && !f11DeptLegendLabelVisibleById[cfg.id]) continue;
      const markerBase = f11DeptLegendMarkerNameByDeptId(cfg.id);
      const label = F11_DEPT_LEGEND_TAG_LABEL_ZH[cfg.id] ?? cfg.labelZh;
      for (const marker of markers) {
        if (!matchesGlbDeptZoneMeshName(marker.name, markerBase)) continue;
        tags.push({
          id: `dept-${cfg.id}-${idx}`,
          markerName: marker.name,
          label,
          kind: "dept",
          x: marker.x,
          y: marker.y ?? 0,
          z: marker.z
        });
        idx += 1;
      }
    }
    return tags;
  }
  return [];
});

const visibleSceneTags = computed<SceneTag[]>(() => {
  if (!activeFloor.value) {
    return [];
  }
  const tags: SceneTag[] = [...visibleDeptLegendTags.value];
  if (activeLabelTab.value === "desk") {
    return tags;
  }
  if (activeLabelTab.value === "fire" && !["f10", "f11"].includes(activeFloor.value.id)) {
    return tags;
  }
  if ((activeLabelTab.value === "zone" || activeLabelTab.value === "all") && !["f10", "f11"].includes(activeFloor.value.id)) {
    return tags;
  }
  const markers = localNamedMarkersByFloor.value[activeFloor.value.id] || [];
  let idx = tags.length;
  for (const marker of markers) {
    if (activeLabelTab.value === "fire") {
      const label = fireLabelByMarkerName(marker.name);
      if (!label) continue;
      tags.push({
        id: `fire-${idx}`,
        markerName: marker.name,
        label,
        kind: "fire",
        x: marker.x,
        y: marker.y ?? 0,
        z: marker.z
      });
      idx += 1;
      continue;
    }
    const label = functionZoneLabelByMarkerName(marker.name);
    if (!label) continue;
    tags.push({
      id: `zone-${idx}`,
      markerName: marker.name,
      label,
      kind: "zone",
      x: marker.x,
      y: marker.y ?? 0,
      z: marker.z
    });
    idx += 1;
  }
  return tags;
});

/** ?????????????????????????????????? 3D ????????????????????? */
const deskInfoAnchorViewport = computed(() => {
  const pt = props.deskInfoPoint;
  if (!pt || pt.type !== "desk" || !canvasRef.value) {
    return { x: typeof window !== "undefined" ? window.innerWidth / 2 : 0, y: 120 };
  }
  const rect = canvasRef.value.getBoundingClientRect();
  const st = badgeScreenMap.value[pt.id];
  if (st?.visible) {
    return { x: rect.left + st.x, y: rect.top + st.y };
  }
  const floor = activeFloor.value;
  const p = floor?.points.find((x) => x.id === pt.id && x.type === "desk");
  if (!p || !camera) {
    return { x: rect.left + rect.width / 2, y: rect.top + Math.min(rect.height * 0.35, 140) };
  }
  const pointPos = resolveScenePosition(p.markerName || p.id, p.x, p.z, (p.height || 0.4) + 1.35);
  const vector = new THREE.Vector3(pointPos.x, pointPos.y, pointPos.z);
  vector.project(camera);
  const w = canvasRef.value.clientWidth;
  const h = canvasRef.value.clientHeight;
  const vis = vector.z > -1 && vector.z < 1;
  if (!vis) {
    return { x: rect.left + rect.width / 2, y: rect.top + Math.min(rect.height * 0.35, 140) };
  }
  const sx = (vector.x * 0.5 + 0.5) * w;
  const sy = (-vector.y * 0.5 + 0.5) * h;
  return { x: rect.left + sx, y: rect.top + sy };
});

function badgeStyle(pointId: string): CSSProperties {
  const state = badgeScreenMap.value[pointId];
  if (!state || !state.visible) {
    return {
      opacity: 0,
      transform: "translate(-50%, -50%) scale(0.86)",
      pointerEvents: "none"
    };
  }
  return {
    opacity: 1,
    transform: `translate(${state.x}px, ${state.y}px) translate(-50%, -50%) scale(${state.scale})`,
    pointerEvents: "auto"
  };
}

function sceneTagStyle(tagId: string): CSSProperties {
  const state = sceneTagScreenMap.value[tagId];
  if (!state || !state.visible) {
    return {
      opacity: 0,
      transform: "translate(-50%, -50%) scale(0.9)"
    };
  }
  return {
    opacity: 1,
    transform: `translate(${state.x}px, ${state.y}px) translate(-50%, -50%) scale(${state.scale})`
  };
}

function isClickableSceneTag(tag: SceneTag): boolean {
  if (tag.kind === "dept") {
    return false;
  }
  if (tag.kind === "fire") {
    return true;
  }
  const zoneMeta = MEETING_ZONE_GLB_MARKER_MAP[tag.markerName];
  const meetingRoomId = zoneMeta ? meetingRoomIdBySeatMapRoomId(zoneMeta.seatMapRoomId) : null;
  if (!meetingRoomId) return false;
  if (activeFloor.value?.id === "f10") return [2, 3, 4].includes(meetingRoomId);
  if (activeFloor.value?.id === "f11") return meetingRoomId === 1;
  return false;
}

function handleSceneTagClick(tag: SceneTag) {
  if (!isClickableSceneTag(tag)) {
    return;
  }
  selectedSceneTagId.value = tag.id;
  if (tag.kind === "zone") {
    const zoneMeta = MEETING_ZONE_GLB_MARKER_MAP[tag.markerName];
    const meetingRoomId = zoneMeta ? meetingRoomIdBySeatMapRoomId(zoneMeta.seatMapRoomId) : null;
    // 10F: 1/2/3????????11F: ??????????????????????
    const canOpenMeetingDrawer =
      (activeFloor.value?.id === "f10" && Boolean(meetingRoomId && [2, 3, 4].includes(meetingRoomId))) ||
      (activeFloor.value?.id === "f11" && meetingRoomId === 1);
    if (canOpenMeetingDrawer && meetingRoomId) {
      selectedPointId.value = null;
      activeFireDrawer.value = null;
      fireEditModal.value = null;
      fireEditError.value = "";
      emit("selectPoint", null);
      emit("selectMeetingRoom", meetingRoomId);
    }
    return;
  }
  emit("selectMeetingRoom", null);
  const rows = [...(props.fireEquipmentsByMarker?.[tag.markerName] || [])].sort((a, b) =>
    String(a.component_key || "").localeCompare(String(b.component_key || ""), "zh-Hans-CN", {
      sensitivity: "base",
      numeric: true
    })
  );
  activeFireDrawer.value = {
    markerName: tag.markerName,
    label: tag.label,
    items: rows
  };
  fireEditModal.value = null;
  fireEditError.value = "";
}

function openFireEditModal(item: FireEquipmentItem) {
  const markerName = item.marker_name;
  const rows = [...(props.fireEquipmentsByMarker?.[markerName] || [item])].sort((a, b) =>
    String(a.component_key || "").localeCompare(String(b.component_key || ""), "zh-Hans-CN", {
      sensitivity: "base",
      numeric: true
    })
  );
  const equipmentType = item.equipment_type;
  const selectedComponentKey =
    equipmentType === "\u6d88\u9632\u6813" ? item.component_key || rows[0]?.component_key || "" : "";
  const initial =
    equipmentType === "\u6d88\u9632\u6813"
      ? rows.find((r) => (r.component_key || "") === selectedComponentKey) || rows[0] || item
      : item;
  fireEditModal.value = {
    markerName,
    equipmentType,
    items: rows,
    selectedComponentKey,
    draft: {
      location: initial.location || "",
      production_date: initial.production_date || "",
      warranty_until: initial.warranty_until || ""
    }
  };
  fireEditError.value = "";
}

function closeFireEditModal() {
  if (fireEditSaving.value) return;
  fireEditModal.value = null;
  fireEditError.value = "";
}

function currentEditingFireItem(): FireEquipmentItem | null {
  if (!fireEditModal.value) return null;
  if (fireEditModal.value.equipmentType !== "\u6d88\u9632\u6813") {
    return fireEditModal.value.items[0] || null;
  }
  return (
    fireEditModal.value.items.find((row) => (row.component_key || "") === fireEditModal.value!.selectedComponentKey) || null
  );
}

function syncFireEditDraftByComponent() {
  const current = currentEditingFireItem();
  if (!current || !fireEditModal.value) return;
  fireEditModal.value.draft = {
    location: current.location || "",
    production_date: current.production_date || "",
    warranty_until: current.warranty_until || ""
  };
  fireEditError.value = "";
}

async function saveFireEditModal() {
  const editing = currentEditingFireItem();
  if (!editing || !fireEditModal.value) return;
  const location = fireEditModal.value.draft.location.trim();
  const productionDate = fireEditModal.value.draft.production_date.trim();
  const warrantyUntil = fireEditModal.value.draft.warranty_until.trim();
  if (!location) {
    fireEditError.value = "\u5b89\u88c5\u4f4d\u7f6e\u4e0d\u80fd\u4e3a\u7a7a";
    return;
  }
  if (!productionDate) {
    fireEditError.value = "\u751f\u4ea7\u65e5\u671f\u4e0d\u80fd\u4e3a\u7a7a\uff0c\u8bf7\u586b\u5199";
    return;
  }
  fireEditSaving.value = true;
  fireEditError.value = "";
  try {
    const updated = await updateFireEquipment(editing.id, {
      name: editing.name,
      equipment_type: editing.equipment_type,
      marker_name: editing.marker_name,
      component_key: editing.component_key,
      location,
      production_date: productionDate,
      warranty_until: warrantyUntil || null
    });
    if (activeFireDrawer.value) {
      activeFireDrawer.value = {
        ...activeFireDrawer.value,
        items: activeFireDrawer.value.items.map((row) => (row.id === updated.id ? updated : row))
      };
    }
    if (fireEditModal.value) {
      fireEditModal.value.items = fireEditModal.value.items.map((row) => (row.id === updated.id ? updated : row));
      syncFireEditDraftByComponent();
    }
    emit("fireEquipmentUpdated");
    fireEditModal.value = null;
  } catch {
    fireEditError.value = "\u4fdd\u5b58\u5931\u8d25\uff0c\u8bf7\u7a0d\u540e\u91cd\u8bd5";
  } finally {
    fireEditSaving.value = false;
  }
}

function updateBadgePositions() {
  if (!canvasRef.value || !camera) {
    return;
  }
  const width = canvasRef.value.clientWidth;
  const height = canvasRef.value.clientHeight;
  const nextMap: Record<string, { x: number; y: number; visible: boolean; scale: number }> = {};
  const nextTagMap: Record<string, { x: number; y: number; visible: boolean; scale: number }> = {};

  for (const { point } of avatarBadges.value) {
    const pointPos = resolveScenePosition(point.markerName || point.id, point.x, point.z, (point.height || 0.4) + 1.35);
    const vector = new THREE.Vector3(pointPos.x, pointPos.y, pointPos.z);
    vector.project(camera);
    const visible = vector.z > -1 && vector.z < 1;
    nextMap[point.id] = {
      x: (vector.x * 0.5 + 0.5) * width,
      y: (-vector.y * 0.5 + 0.5) * height,
      visible,
      scale: THREE.MathUtils.clamp((camera.zoom || 1) * 0.78, 0.74, 1.08)
    };
  }

  for (const tag of visibleSceneTags.value) {
    const vector = new THREE.Vector3(tag.x, tag.y + 1.3, tag.z);
    vector.project(camera);
    nextTagMap[tag.id] = {
      x: (vector.x * 0.5 + 0.5) * width,
      y: (-vector.y * 0.5 + 0.5) * height,
      visible: vector.z > -1 && vector.z < 1,
      scale: THREE.MathUtils.clamp((camera.zoom || 1) * 0.74, 0.72, 1.04)
    };
  }

  badgeScreenMap.value = nextMap;
  sceneTagScreenMap.value = nextTagMap;
}

function buildPerimeter(targetScene: THREE.Scene, floor: SeatMapFloor) {
  const outline = getFloorOutline(floor);
  const colors = ["#22d3ee", "#a855f7", "#38bdf8", "#f472b6"];
  for (let index = 0; index < outline.length; index += 1) {
    const start = outline[index];
    const end = outline[(index + 1) % outline.length];
    const color = colors[index % colors.length];
    addOutlineWall(targetScene, start, end, color, index * 0.7 + 0.4);
    addOutlineBar(targetScene, start, end, color, index * 0.9 + 0.2);
  }
}

/** ?????? + nextTick ????????????????????????????? */
function scheduleSceneReadyEmit() {
  requestAnimationFrame(() => {
    void nextTick(() => {
      requestAnimationFrame(() => {
        emit("sceneReady");
      });
    });
  });
}

async function buildScene() {
  if (!canvasRef.value) {
    scheduleSceneReadyEmit();
    return;
  }

  disposeDeptZoneFenceResources("f10");
  disposeDeptZoneFenceResources("f11");
  for (const c of F10_DEPT_ZONE_CONFIGS) {
    f10DeptFenceVisibleById[c.id] = false;
  }
  for (const c of F11_DEPT_ZONE_CONFIGS) {
    f11DeptFenceVisibleById[c.id] = false;
  }

  if (!renderer) {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(canvasRef.value.clientWidth, canvasRef.value.clientHeight);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.7;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    canvasRef.value.innerHTML = "";
    canvasRef.value.appendChild(renderer.domElement);
  }

  controls?.dispose();
  scene = new THREE.Scene();
  scene.background = null;
  scene.fog = new THREE.FogExp2("#08111d", 0.02);
  raycaster = new THREE.Raycaster();
  pointer = new THREE.Vector2();
  pointObjects = [];
  floatingBeacons = [];
  floatingLabels = [];
  animatedGlowMaterials = [];
  disposableTextures.forEach((texture) => texture.dispose());
  disposableTextures = [];

  const width = canvasRef.value.clientWidth;
  const height = canvasRef.value.clientHeight;
  const ratio = width / Math.max(height, 1);
  camera = new THREE.OrthographicCamera(-CAMERA_EXTENT * ratio, CAMERA_EXTENT * ratio, CAMERA_EXTENT, -CAMERA_EXTENT, 0.1, 100);
  camera.up.copy(TOP_DOWN_CAMERA_UP);
  camera.position.copy(INITIAL_CAMERA_POSITION);
  camera.zoom = INITIAL_CAMERA_ZOOM;
  camera.lookAt(INITIAL_CAMERA_TARGET);
  camera.updateProjectionMatrix();
  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableRotate = false;
  controls.enablePan = true;
  controls.enableZoom = true;
  controls.screenSpacePanning = true;
  controls.zoomSpeed = 0.9;
  controls.panSpeed = 0.8;
  controls.minZoom = 0.82;
  controls.maxZoom = 2.1;
  controls.target.copy(INITIAL_CAMERA_TARGET);
  controls.mouseButtons.LEFT = THREE.MOUSE.PAN;
  controls.mouseButtons.RIGHT = THREE.MOUSE.PAN;
  controls.touches.ONE = THREE.TOUCH.PAN;
  controls.touches.TWO = THREE.TOUCH.DOLLY_PAN;
  controls.enabled = Boolean(props.interactive);
  syncControlsMouseMode();

  const subjectTarget = new THREE.Object3D();
  subjectTarget.position.set(0, 0.8, 0);
  scene.add(subjectTarget);

  const ambient = new THREE.AmbientLight("#e2e8f0", 1.8);
  scene.add(ambient);
  const keyLight = new THREE.DirectionalLight("#dbeafe", 2.8);
  keyLight.position.set(8, 22, 16);
  keyLight.target = subjectTarget;
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(1024, 1024);
  keyLight.shadow.camera.near = 1;
  keyLight.shadow.camera.far = 60;
  keyLight.shadow.camera.left = -18;
  keyLight.shadow.camera.right = 18;
  keyLight.shadow.camera.top = 18;
  keyLight.shadow.camera.bottom = -18;
  scene.add(keyLight);
  scene.add(keyLight.target);

  const frontSpot = new THREE.SpotLight("#ffffff", 42, 86, 0.68, 0.22, 0.9);
  frontSpot.position.set(0, 24, 21);
  frontSpot.target = subjectTarget;
  frontSpot.castShadow = true;
  frontSpot.shadow.mapSize.set(1024, 1024);
  scene.add(frontSpot);
  scene.add(frontSpot.target);

  const centerWashSpot = new THREE.SpotLight("#93c5fd", 24, 72, 0.78, 0.22, 0.88);
  centerWashSpot.position.set(0, 18, 8);
  centerWashSpot.target = subjectTarget;
  scene.add(centerWashSpot);
  scene.add(centerWashSpot.target);

  const leftSpot = new THREE.SpotLight("#38bdf8", 14, 56, 0.68, 0.2, 0.9);
  leftSpot.position.set(-15, 15, 11);
  leftSpot.target = subjectTarget;
  scene.add(leftSpot);
  scene.add(leftSpot.target);

  const rightSpot = new THREE.SpotLight("#818cf8", 14, 56, 0.68, 0.2, 0.9);
  rightSpot.position.set(15, 15, 11);
  rightSpot.target = subjectTarget;
  scene.add(rightSpot);
  scene.add(rightSpot.target);

  const fillLight = new THREE.PointLight("#38bdf8", 22, 50, 2);
  fillLight.position.set(-7, 10, 7);
  scene.add(fillLight);
  const rimLight = new THREE.PointLight("#818cf8", 20, 50, 2);
  rimLight.position.set(7, 10, 7);
  scene.add(rimLight);
  const floorWash = new THREE.PointLight("#38bdf8", 14, 72, 2);
  floorWash.position.set(0, 6, 3);
  scene.add(floorWash);
  const overheadWash = new THREE.PointLight("#ffffff", 18, 108, 2);
  overheadWash.position.set(0, 18, 8);
  scene.add(overheadWash);

  const floor = props.floors.find((item) => item.id === props.activeFloorId) || props.floors[0];
  if (!floor) {
    scheduleSceneReadyEmit();
    return;
  }
  const { loaded: loadedFloorModel, floorPointsOverride } = await loadFloorModelIfNeeded(scene, floor);
  const floorForRender: SeatMapFloor =
    floorPointsOverride && floorPointsOverride.length ? { ...floor, points: floorPointsOverride } : floor;
  applyZoomLimitsByFloor(floorForRender.id);
  if (camera) {
    camera.zoom = getInitialCameraZoomForFloor(floorForRender.id);
    camera.updateProjectionMatrix();
  }
  controls?.update();
  const modelOnlyMode = loadedFloorModel && (floorForRender.id === "f10" || floorForRender.id === "f11");
  activeFloor.value = floorForRender;

  if (!modelOnlyMode) {
    const outerFloor = new THREE.Mesh(
      new THREE.BoxGeometry(OUTER_FLOOR_WIDTH, 0.32, OUTER_FLOOR_DEPTH),
      new THREE.MeshStandardMaterial({
        color: "#0b1220",
        emissive: "#020617",
        emissiveIntensity: 0,
        roughness: 0.34,
        metalness: 0.24
      })
    );
    outerFloor.position.set(0, -0.72, 0);
    outerFloor.receiveShadow = true;
    scene.add(outerFloor);

    const outline = getFloorOutline(floorForRender);
    const base = createOutlineFloor(
      outline,
      -0.18,
      new THREE.MeshStandardMaterial({
        color: "#0f172a",
        emissive: "#0f172a",
        emissiveIntensity: 0.01,
        roughness: 0.24,
        metalness: 0.34,
        side: THREE.DoubleSide
      })
    );
    base.receiveShadow = true;
    scene.add(base);
    if (!loadedFloorModel) {
      buildPerimeter(scene, floorForRender);
    }
    addOuterDecoration(scene, outline);
  }

  if (!loadedFloorModel && !modelOnlyMode) {
    for (const zone of floorForRender.zones) {
    const accent = zoneAccent(zone);
    const zoneMesh = new THREE.Mesh(
      new THREE.BoxGeometry(zone.width, 0.08, zone.depth),
      new THREE.MeshStandardMaterial({
        color: "#0b1220",
        emissive: accent,
        emissiveIntensity: 0.015,
        transparent: true,
        opacity: 0.84,
        metalness: 0.24,
        roughness: 0.24
      })
    );
    zoneMesh.position.set(zone.x, -0.16, zone.z);
    scene.add(zoneMesh);

    const zoneLineNorth = createLightBar(zone.width + 0.04, 0.03, accent, zone.x * 0.4 + zone.z);
    zoneLineNorth.position.set(zone.x, -0.1, zone.z - zone.depth / 2 + 0.02);
    scene.add(zoneLineNorth);

    const zoneLineSouth = createLightBar(zone.width + 0.04, 0.03, accent, zone.x * 0.4 - zone.z);
    zoneLineSouth.position.set(zone.x, -0.1, zone.z + zone.depth / 2 - 0.02);
    scene.add(zoneLineSouth);
    }
    for (const room of floorForRender.rooms) {
      addRoom(scene, room);
    }
  }

  if (!modelOnlyMode) {
    for (const point of floorForRender.points) {
      const mesh = createPointObject(point);
      scene.add(mesh);
      pointObjects.push({ mesh, point });

      if (point.type === "desk" && floorForRender.id !== "f10") {
        const beacon = createSeatBeacon(point);
        scene.add(beacon);
        pointObjects.push({ mesh: beacon, point });
      }
    }
  }

  const renderFrame = () => {
    if (!renderer || !scene || !camera) return;
    const time = performance.now() * 0.0014;

    for (const beacon of floatingBeacons) {
      beacon.mesh.position.y = beacon.baseY + Math.sin(time + beacon.phase) * 0.06;
    }

    for (const label of floatingLabels) {
      label.mesh.position.y = label.baseY + Math.sin(time * 0.9 + label.phase) * 0.08;
    }

    for (const glow of animatedGlowMaterials) {
      glow.material.emissiveIntensity = glow.base + Math.sin(time * 2.2 + glow.phase) * glow.amplitude;
      glow.material.opacity = THREE.MathUtils.clamp(0.82 + Math.sin(time * 2.2 + glow.phase) * 0.18, 0.62, 1);
    }

    controls?.update();
    clampControlsToFloor(floorForRender);
    updateBadgePositions();
    renderer.render(scene, camera);
    animationId = window.requestAnimationFrame(renderFrame);
  };

  window.cancelAnimationFrame(animationId);
  renderFrame();

  requestAnimationFrame(() => {
    if (props.focusDeskPointId) {
      focusCameraOnDeskPointIfOnFloor(floorForRender, props.focusDeskPointId);
    }
  });
  scheduleSceneReadyEmit();
}

function handleResize() {
  if (!renderer || !canvasRef.value || !camera) return;
  const width = canvasRef.value.clientWidth;
  const height = canvasRef.value.clientHeight;
  const ratio = width / Math.max(height, 1);
  camera.left = -CAMERA_EXTENT * ratio;
  camera.right = CAMERA_EXTENT * ratio;
  camera.top = CAMERA_EXTENT;
  camera.bottom = -CAMERA_EXTENT;
  camera.updateProjectionMatrix();
  renderer.setSize(width, height);
  updateBadgePositions();
}

function handleBadgeClick(point: SeatMapPoint) {
  const openDesk = props.deskInfoPoint;
  if (
    point.type === "desk" &&
    openDesk &&
    openDesk.type === "desk" &&
    openDesk.id === point.id
  ) {
    selectedPointId.value = null;
    emit("selectPoint", null);
    emit("selectMeetingRoom", null);
    return;
  }
  selectedPointId.value = point.id;
  emit("selectPoint", point);
  emit("selectMeetingRoom", null);
}

function clearSelection() {
  selectedPointId.value = null;
  emit("selectPoint", null);
  emit("selectMeetingRoom", null);
}

function resetCameraView() {
  if (!camera || !controls) {
    return;
  }
  camera.up.copy(TOP_DOWN_CAMERA_UP);
  camera.position.copy(INITIAL_CAMERA_POSITION);
  const floorId = activeFloor.value?.id ?? "";
  camera.zoom = getInitialCameraZoomForFloor(floorId);
  camera.lookAt(INITIAL_CAMERA_TARGET);
  camera.updateProjectionMatrix();
  controls.target.copy(INITIAL_CAMERA_TARGET);
  controls.update();
}

function handlePointerDown(event: PointerEvent) {
  pointerDown = { x: event.clientX, y: event.clientY };
}

function handlePointerUp(event: PointerEvent) {
  if (event.button === 2) {
    return;
  }
  const moveDistance = Math.hypot(event.clientX - pointerDown.x, event.clientY - pointerDown.y);
  if (moveDistance > 8 || !props.interactive) {
    return;
  }
  if (!canvasRef.value || !renderer || !camera || !raycaster || !pointer) return;
  const rect = canvasRef.value.getBoundingClientRect();
  pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const intersects = raycaster.intersectObjects(pointObjects.map((item) => item.mesh), true);
  if (!intersects.length) {
    clearSelection();
    return;
  }
  const selectedId = intersects[0].object.userData.pointId as string;
  const matched = pointObjects.find((item) => item.point.id === selectedId);
  selectedPointId.value = matched?.point.id || null;
  emit("selectPoint", matched?.point || null);
  emit("selectMeetingRoom", null);
}

function handleKeyDown(event: KeyboardEvent) {
  if (event.key !== "Control" || ctrlRotatePressed) {
    return;
  }
  ctrlRotatePressed = true;
  syncControlsMouseMode();
}

function handleKeyUp(event: KeyboardEvent) {
  if (event.key !== "Control") {
    return;
  }
  ctrlRotatePressed = false;
  syncControlsMouseMode();
}

function handleWindowBlur() {
  ctrlRotatePressed = false;
  syncControlsMouseMode();
}

function handleCanvasContextMenu(event: MouseEvent) {
  event.preventDefault();
}

onMounted(() => {
  void buildScene();
  window.addEventListener("resize", handleResize);
  window.addEventListener("keydown", handleKeyDown);
  window.addEventListener("keyup", handleKeyUp);
  window.addEventListener("blur", handleWindowBlur);
  canvasRef.value?.addEventListener("pointerdown", handlePointerDown);
  canvasRef.value?.addEventListener("pointerup", handlePointerUp);
  canvasRef.value?.addEventListener("contextmenu", handleCanvasContextMenu);
});

watch(
  () => props.activeFloorId,
  (id) => {
    if (id !== "f11") {
      for (const c of F11_DEPT_ZONE_CONFIGS) {
        f11DeptFenceVisibleById[c.id] = false;
        f11DeptLegendLabelVisibleById[c.id] = false;
      }
      disposeDeptZoneFenceResources("f11");
    }
    if (id !== "f10") {
      for (const c of F10_DEPT_ZONE_CONFIGS) {
        f10DeptFenceVisibleById[c.id] = false;
        f10DeptLegendLabelVisibleById[c.id] = false;
      }
      disposeDeptZoneFenceResources("f10");
    }
  }
);

// pointProfiles ????? HTML ?????????????? Three ?????????? watch ????????????????????????????? GLB
watch(
  () => [
    props.activeFloorId,
    props.interactive,
    JSON.stringify(props.sceneMarkersByFloor || {}),
    JSON.stringify(props.fireEquipmentsByMarker || {}),
    JSON.stringify(props.maintenanceSeatOverlayBySlot || {})
  ],
  () => {
    selectedSceneTagId.value = null;
    activeFireDrawer.value = null;
    fireEditModal.value = null;
    fireEditError.value = "";
    void buildScene();
  }
);

watch(
  () => [props.focusDeskRequestNonce ?? 0, props.focusDeskPointId || ""],
  () => {
    if (!props.focusDeskPointId || !activeFloor.value) {
      return;
    }
    if (props.activeFloorId !== activeFloor.value.id) {
      return;
    }
    void nextTick(() => {
      requestAnimationFrame(() => {
        if (props.focusDeskPointId && activeFloor.value) {
          focusCameraOnDeskPointIfOnFloor(activeFloor.value, props.focusDeskPointId);
        }
      });
    });
  }
);

onBeforeUnmount(() => {
  window.cancelAnimationFrame(animationId);
  window.removeEventListener("resize", handleResize);
  window.removeEventListener("keydown", handleKeyDown);
  window.removeEventListener("keyup", handleKeyUp);
  window.removeEventListener("blur", handleWindowBlur);
  canvasRef.value?.removeEventListener("pointerdown", handlePointerDown);
  canvasRef.value?.removeEventListener("pointerup", handlePointerUp);
  canvasRef.value?.removeEventListener("contextmenu", handleCanvasContextMenu);
  disposeDeptZoneFenceResources("f10");
  disposeDeptZoneFenceResources("f11");
  controls?.dispose();
  disposableTextures.forEach((texture) => texture.dispose());
  renderer?.dispose();
});
</script>

<style scoped>
.map-root {
  position: relative;
  width: 100%;
  height: 100%;
}

.avatar-layer {
  position: absolute;
  inset: 0;
  z-index: 1;
  pointer-events: none;
}

/* ?????? button ?? transform/opacity ????????????????/????????????????????????? */
.map-root .avatar-badge,
.map-root .scene-tag {
  transition: none;
}

.scene-tag-layer {
  position: absolute;
  inset: 0;
  z-index: 2;
  pointer-events: none;
}

.scene-tag {
  border: none;
  position: absolute;
  left: 0;
  top: 0;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 15px;
  font-weight: 800;
  color: #fff;
  white-space: nowrap;
  border: 2px solid rgba(255, 255, 255, 0.92);
  box-shadow: 0 0 8px rgba(15, 23, 42, 0.28);
  pointer-events: auto;
  cursor: default;
  z-index: 1;
}

.scene-tag.fire {
  background: rgba(220, 38, 38, 0.9);
  box-shadow:
    0 0 0 1px rgba(255, 255, 255, 0.9),
    0 10px 20px rgba(127, 29, 29, 0.35);
}

.scene-tag.zone {
  background: rgba(124, 58, 237, 0.9);
}

.scene-tag.dept {
  background: rgba(30, 58, 138, 0.6);
  pointer-events: none;
}

.scene-tag.fire::after {
  content: "";
  position: absolute;
  left: 50%;
  top: calc(100% + 2px);
  width: 3px;
  height: 18px;
  transform: translateX(-50%);
  background: linear-gradient(180deg, rgba(248, 113, 113, 0.95), rgba(248, 113, 113, 0));
  border-radius: 999px;
}

.scene-tag.zone::after {
  content: "";
  position: absolute;
  left: 50%;
  top: calc(100% + 2px);
  width: 3px;
  height: 18px;
  transform: translateX(-50%);
  background: linear-gradient(180deg, rgba(167, 139, 250, 0.95), rgba(167, 139, 250, 0));
  border-radius: 999px;
}

.scene-tag.dept::after {
  content: none;
}

.scene-tag.clickable {
  cursor: pointer;
}

.scene-tag.active {
  filter: brightness(1.08);
  z-index: 30;
  box-shadow:
    0 0 0 2px rgba(255, 255, 255, 0.98),
    0 0 14px rgba(248, 113, 113, 0.92),
    0 12px 24px rgba(127, 29, 29, 0.42);
}

.fire-drawer {
  position: fixed;
  left: 12px;
  right: 12px;
  bottom: 12px;
  z-index: 120;
  border-radius: 16px;
  padding: 12px;
  background: rgba(255, 255, 255, 0.96);
  box-shadow: 0 20px 40px rgba(15, 23, 42, 0.24);
}

.fire-drawer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.fire-drawer-title {
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.fire-drawer-close {
  border: none;
  border-radius: 999px;
  padding: 6px 10px;
  background: #e2e8f0;
  color: #334155;
  font-size: 12px;
  font-weight: 700;
}

.fire-drawer-marker {
  margin-top: 6px;
  font-size: 12px;
  color: #64748b;
  word-break: break-all;
}

.fire-drawer-empty {
  margin-top: 10px;
  font-size: 12px;
  color: #64748b;
}

.fire-item-list {
  margin-top: 10px;
  display: grid;
  gap: 8px;
  max-height: 260px;
  overflow-y: auto;
}

.fire-item-card {
  border-radius: 10px;
  padding: 10px;
  background: #f8fafc;
  box-shadow: inset 0 0 0 1px rgba(148, 163, 184, 0.2);
}

.fire-item-name {
  font-size: 13px;
  font-weight: 700;
  color: #0f172a;
}

.fire-item-meta {
  margin-top: 4px;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.fire-item-row {
  font-size: 12px;
  color: #475569;
  line-height: 1.5;
  word-break: break-all;
}

.fire-item-edit {
  display: flex;
  align-items: center;
  gap: 6px;
}

.fire-item-edit input {
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 4px 6px;
  font-size: 12px;
  color: #334155;
  background: #fff;
}

.fire-item-actions {
  margin-top: 8px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.fire-save-btn {
  border: none;
  border-radius: 8px;
  padding: 6px 10px;
  background: #2563eb;
  color: #fff;
  font-size: 12px;
  font-weight: 700;
}

.fire-save-btn:disabled {
  opacity: 0.6;
}

.fire-save-error {
  font-size: 12px;
  color: #b91c1c;
}

.fire-edit-modal-mask {
  position: fixed;
  inset: 0;
  z-index: 130;
  background: rgba(15, 23, 42, 0.28);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
}

.fire-edit-modal {
  width: min(560px, 100%);
  border-radius: 16px;
  padding: 14px;
  background: #fff;
  box-shadow: 0 20px 40px rgba(15, 23, 42, 0.3);
}

.fire-edit-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.fire-edit-title {
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.fire-edit-close,
.fire-edit-cancel {
  border: none;
  border-radius: 8px;
  padding: 6px 10px;
  background: #e2e8f0;
  color: #334155;
  font-size: 12px;
  font-weight: 700;
}

.fire-edit-marker {
  margin-top: 6px;
  font-size: 12px;
  color: #64748b;
  word-break: break-all;
}

.fire-edit-field {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12px;
  color: #334155;
}

.fire-edit-field input,
.fire-edit-field select {
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 8px 10px;
  font-size: 13px;
}

.fire-edit-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.fire-edit-actions {
  margin-top: 12px;
  display: flex;
  align-items: center;
  gap: 8px;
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

.avatar-badge {
  position: absolute;
  left: 0;
  top: 0;
  width: 14px;
  height: 14px;
  border: none;
  border-radius: 999px;
  padding: 0;
  background: transparent;
  pointer-events: auto;
}

.badge-avatar,
.badge-fallback,
.badge-halo,
.pulse-ring {
  position: absolute;
  inset: 0;
  border-radius: 999px;
}

.badge-avatar {
  z-index: 3;
  width: 100%;
  height: 100%;
  object-fit: cover;
  box-shadow:
    0 0 0 1px rgba(255, 255, 255, 0.92),
    0 0 7px rgba(34, 211, 238, 0.72),
    0 0 12px rgba(59, 130, 246, 0.56);
}

.badge-fallback {
  z-index: 3;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #2563eb, #22d3ee);
  color: #fff;
  font-size: 7px;
  font-weight: 700;
  box-shadow:
    0 0 0 1px rgba(255, 255, 255, 0.92),
    0 0 7px rgba(34, 211, 238, 0.72),
    0 0 12px rgba(59, 130, 246, 0.56);
}

.badge-halo {
  z-index: 1;
  inset: -2px;
  background: radial-gradient(circle, rgba(34, 211, 238, 0.52), rgba(34, 211, 238, 0));
  filter: blur(2.5px);
}

.pulse-ring {
  z-index: 0;
  inset: -2px;
  border: 1px solid rgba(34, 211, 238, 0.74);
  box-shadow:
    0 0 9px rgba(34, 211, 238, 0.5),
    inset 0 0 6px rgba(255, 255, 255, 0.18);
  opacity: 0;
}

.avatar-badge.active .pulse-ring {
  animation: badge-pulse 1.4s ease-out infinite;
  opacity: 1;
}

.avatar-badge.warning .badge-avatar,
.avatar-badge.warning .badge-fallback {
  box-shadow:
    0 0 0 1px rgba(255, 255, 255, 0.92),
    0 0 7px rgba(249, 115, 22, 0.76),
    0 0 12px rgba(251, 146, 60, 0.6);
}

.avatar-badge.repair .badge-avatar,
.avatar-badge.repair .badge-fallback {
  box-shadow:
    0 0 0 1px rgba(255, 255, 255, 0.92),
    0 0 7px rgba(239, 68, 68, 0.76),
    0 0 12px rgba(248, 113, 113, 0.6);
}

.avatar-badge.warning .badge-halo {
  background: radial-gradient(circle, rgba(249, 115, 22, 0.42), rgba(249, 115, 22, 0));
}

.avatar-badge.repair .badge-halo {
  background: radial-gradient(circle, rgba(239, 68, 68, 0.42), rgba(239, 68, 68, 0));
}

.avatar-badge.maint-it .badge-fallback {
  background: linear-gradient(135deg, #ca8a04, #facc15);
  box-shadow:
    0 0 0 1px rgba(255, 255, 255, 0.92),
    0 0 7px rgba(234, 179, 8, 0.85),
    0 0 12px rgba(250, 204, 21, 0.62);
}

.avatar-badge.maint-it .badge-halo {
  background: radial-gradient(circle, rgba(234, 179, 8, 0.48), rgba(234, 179, 8, 0));
}

.avatar-badge.maint-daily .badge-fallback {
  background: linear-gradient(135deg, #6d28d9, #c084fc);
  box-shadow:
    0 0 0 1px rgba(255, 255, 255, 0.92),
    0 0 7px rgba(168, 85, 247, 0.82),
    0 0 12px rgba(192, 132, 252, 0.58);
}

.avatar-badge.maint-daily .badge-halo {
  background: radial-gradient(circle, rgba(168, 85, 247, 0.45), rgba(168, 85, 247, 0));
}

.avatar-badge.maint-both .badge-fallback {
  background: linear-gradient(135deg, #b91c1c, #f87171);
  box-shadow:
    0 0 0 1px rgba(255, 255, 255, 0.92),
    0 0 7px rgba(239, 68, 68, 0.82),
    0 0 12px rgba(248, 113, 113, 0.58);
}

.avatar-badge.maint-both .badge-halo {
  background: radial-gradient(circle, rgba(239, 68, 68, 0.45), rgba(239, 68, 68, 0));
}

.avatar-badge.maint-it .pulse-ring,
.avatar-badge.maint-daily .pulse-ring,
.avatar-badge.maint-both .pulse-ring {
  border-color: rgba(255, 255, 255, 0.35);
}

.badge-arrow {
  position: absolute;
  left: 50%;
  bottom: -3px;
  z-index: 2;
  width: 4px;
  height: 4px;
  border-radius: 1px;
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.96), rgba(186, 230, 253, 0.96));
  transform: translateX(-50%) rotate(45deg);
  box-shadow: 0 0 6px rgba(34, 211, 238, 0.68);
}

.space-topbar {
  position: absolute;
  top: 16px;
  left: 16px;
  z-index: 2;
  pointer-events: none;
}

.headline-card,
.legend-card,
.space-footer,
.floor-panel {
  pointer-events: auto;
}

.space-side-panel {
  position: absolute;
  top: 16px;
  right: 16px;
  z-index: 2;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.headline-card {
  max-width: min(920px, 92vw);
  padding: 0;
  background: transparent;
  color: #fff;
  backdrop-filter: none;
  box-shadow: none;
}

.headline-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 14px;
}

.headline-row .headline-title {
  display: inline-block;
  margin: 0;
}

.desk-search-inline {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.desk-search-input {
  width: 132px;
  max-width: 42vw;
  height: 30px;
  border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.28);
  background: rgba(15, 23, 42, 0.45);
  color: #f8fafc;
  font-size: 12px;
  font-weight: 600;
  padding: 0 10px;
  outline: none;
}

.desk-search-input::placeholder {
  color: rgba(226, 232, 240, 0.55);
  font-weight: 500;
}

.desk-search-input:focus {
  border-color: rgba(125, 211, 252, 0.65);
  box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.22);
}

.desk-search-btn,
.desk-search-reset {
  border: none;
  border-radius: 10px;
  height: 30px;
  padding: 0 12px;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}

.desk-search-btn {
  background: linear-gradient(135deg, rgba(37, 99, 235, 0.95), rgba(29, 78, 216, 0.98));
  color: #fff;
}

.desk-search-reset {
  background: rgba(255, 255, 255, 0.18);
  color: rgba(255, 255, 255, 0.95);
}

.eyebrow {
  font-size: 11px;
  font-weight: 700;
  color: rgba(255, 255, 255, 0.72);
}

.headline-card strong,
.headline-card span {
  display: block;
}

.headline-card strong {
  margin-top: 8px;
  font-size: 20px;
  line-height: 1.15;
}

.headline-card .headline-title {
  margin-top: 0;
  white-space: nowrap;
}

.topbar-actions {
  margin-top: 10px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.floor-row {
  flex-wrap: nowrap;
}

.tab-switch-panel-title {
  margin-top: 10px;
  margin-bottom: 4px;
}

.tab-actions {
  margin-top: 0;
  display: flex;
  align-items: center;
  gap: 6px;
}

.tab-row {
  max-width: calc(3 * 86px + 2 * 8px);
  width: 100%;
}

/* ?? .tab-row ??????????????????????????????? */
.dept-zone-legends {
  margin-top: 8px;
  width: 100%;
  max-width: calc(3 * 86px + 2 * 8px);
  box-sizing: border-box;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  column-gap: 6px;
  row-gap: 6px;
  align-items: stretch;
}

/* 10F????? 2 ???????11F ??????????? */
.dept-zone-legends--cols2 {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.dept-zone-legend {
  margin-top: 0;
  min-width: 0;
  max-width: 100%;
  display: flex;
  align-items: center;
  gap: 5px;
  padding: 5px 6px;
  border-radius: 10px;
  background: rgba(15, 23, 42, 0.28);
  font-size: 10px;
  font-weight: 600;
  color: rgba(255, 255, 255, 0.92);
  line-height: 1.25;
  outline: none;
  transition: background 0.15s ease, box-shadow 0.15s ease;
}

.dept-zone-legend--clickable {
  cursor: pointer;
  user-select: none;
}

.dept-zone-legend--clickable:hover {
  background: rgba(30, 41, 59, 0.45);
}

.dept-zone-legend--clickable:focus-visible {
  box-shadow: 0 0 0 2px rgba(96, 165, 250, 0.75);
}

.dept-zone-legend--fence-on.dept-zone-legend--clickable {
  background: rgba(30, 58, 95, 0.42);
  box-shadow: inset 0 0 0 1px rgba(147, 197, 253, 0.35);
}

.dept-zone-legend--muted {
  opacity: 0.45;
  cursor: default;
}

.dept-zone-legend-swatch {
  flex: 0 0 auto;
  width: 12px;
  height: 12px;
  border-radius: 3px;
  background: rgba(148, 163, 184, 0.45);
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.35);
}

.dept-zone-legend-text {
  flex: 1 1 auto;
  min-width: 0;
  font-size: 10px;
  font-weight: 700;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.tab-btn {
  border: none;
  border-radius: 14px;
  min-width: 64px;
  height: 30px;
  padding: 0 10px;
  background: rgba(255, 255, 255, 0.16);
  color: rgba(255, 255, 255, 0.9);
  font-size: 12px;
  font-weight: 700;
}

.tab-btn-tight {
  flex: 1 1 0;
  min-width: 0;
  padding: 0 3px;
  font-size: 11px;
  border-radius: 12px;
  line-height: 1.1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.tab-btn.active {
  background: linear-gradient(135deg, rgba(37, 99, 235, 0.96), rgba(29, 78, 216, 0.96));
  color: #fff;
}

.topbar-panel-title {
  margin-top: 8px;
  margin-bottom: 4px;
}

.headline-card span {
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.55;
  color: rgba(255, 255, 255, 0.84);
}

.legend-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  border-radius: 20px;
  padding: 12px 12px 10px;
  background: rgba(15, 23, 42, 0.2);
  color: #fff;
  backdrop-filter: blur(14px);
  box-shadow: 0 16px 36px rgba(15, 23, 42, 0.14);
}

.panel-title {
  margin-bottom: 4px;
  font-size: 11px;
  font-weight: 700;
  color: rgba(255, 255, 255, 0.62);
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  color: rgba(255, 255, 255, 0.88);
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
}

.dot-blue {
  background: #2563eb;
}

.dot-cyan {
  background: #06b6d4;
}

.dot-orange {
  background: #f97316;
}

.floor-panel {
  border-radius: 20px;
  padding: 12px;
  background: rgba(15, 23, 42, 0.22);
  backdrop-filter: blur(14px);
  box-shadow: 0 16px 36px rgba(15, 23, 42, 0.14);
}

.floor-rail {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 32vh;
  overflow-y: auto;
  scrollbar-width: none;
}

.floor-rail::-webkit-scrollbar {
  display: none;
}

.floor-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 18px;
  padding: 8px 12px;
  min-width: 86px;
  height: 36px;
  background: rgba(255, 255, 255, 0.18);
  color: #fff;
  text-align: center;
  backdrop-filter: blur(10px);
  box-shadow: 0 12px 24px rgba(15, 23, 42, 0.12);
}

.floor-btn.active {
  background: linear-gradient(135deg, rgba(37, 99, 235, 0.96), rgba(29, 78, 216, 0.96));
  color: #fff;
}

.floor-btn span,
.floor-btn small {
  display: block;
}

.floor-btn span {
  font-size: 13px;
  font-weight: 700;
}

.floor-btn small {
  margin-top: 2px;
  font-size: 11px;
  opacity: 0.8;
}

.reset-btn {
  min-width: 86px;
}

.canvas-shell {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(circle at top left, rgba(56, 189, 248, 0.34), transparent 26%),
    radial-gradient(circle at top right, rgba(244, 114, 182, 0.22), transparent 22%),
    radial-gradient(circle at center top, rgba(168, 85, 247, 0.2), transparent 24%),
    linear-gradient(180deg, rgba(11, 15, 32, 0.98) 0%, rgba(18, 24, 52, 0.96) 52%, rgba(10, 14, 28, 0.98) 100%);
  overflow: hidden;
  touch-action: none;
}

.space-footer {
  position: absolute;
  left: 16px;
  right: 16px;
  bottom: 18px;
  z-index: 2;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  border-radius: 22px;
  padding: 12px 14px;
  background: rgba(15, 23, 42, 0.18);
  color: #fff;
  backdrop-filter: blur(14px);
  box-shadow: 0 16px 36px rgba(15, 23, 42, 0.14);
}

.footer-text strong,
.footer-text span {
  display: block;
}

.footer-text strong {
  font-size: 15px;
  color: #fff;
}

.footer-text span {
  margin-top: 4px;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.84);
}

.clear-btn {
  border: none;
  border-radius: 16px;
  padding: 10px 12px;
  background: rgba(255, 255, 255, 0.18);
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  backdrop-filter: blur(10px);
}

@keyframes badge-pulse {
  0% {
    transform: scale(0.96);
    opacity: 0.9;
  }
  70% {
    transform: scale(1.38);
    opacity: 0;
  }
  100% {
    transform: scale(1.42);
    opacity: 0;
  }
}
</style>
