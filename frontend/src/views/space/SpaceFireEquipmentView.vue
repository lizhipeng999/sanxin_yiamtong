<template>
  <div class="panel">
    <div class="panel-head">
      <h2>灭火用具台账</h2>
      <p>
        marker_name 直接读取 3D 模型物体名，不做臆造。消防栓按「软管盘、水管、灭火器1～3」分子项录入；软管盘可不填质保到期，与首页 3D 抽屉一致。
      </p>
    </div>

    <div class="floor-tabs">
      <button type="button" :class="{ active: activeFloor === '10F' }" @click="activeFloor = '10F'">10F 台账</button>
      <button type="button" :class="{ active: activeFloor === '11F' }" @click="activeFloor = '11F'">11F 台账</button>
    </div>

    <section class="module-box">
      <div class="module-title">筛选</div>
      <div class="search-row">
        <select v-model="draftType">
          <option value="">全部类型</option>
          <option value="灭火器">灭火器</option>
          <option value="消防栓">消防栓</option>
        </select>
        <input v-model.trim="draftMarkerKeyword" placeholder="按 marker_name 检索，如 10F-Firefighting-N-A-1" />
      </div>
      <div class="filter-actions">
        <button type="button" @click="applyFilter">筛选</button>
        <button type="button" class="ghost" @click="clearFilter">清空</button>
      </div>
    </section>

    <form class="editor module-box" @submit.prevent="submitForm">
      <div class="module-title">信息录入</div>
      <div class="editor-title">
        {{ editingKey ? "可录入或修改当前选中物品信息" : "请先在下方列表点“修改”" }}
      </div>
      <div v-if="editingIsHydrant" class="hydrant-slot">
        <label>
          <span>子项（下拉切换）</span>
          <select v-model="hydrantSubKey">
            <option v-for="k in HYDRANT_COMPONENT_KEYS" :key="k" :value="k">{{ k }}</option>
          </select>
        </label>
      </div>
      <div class="grid">
        <label>
          <span>设备类型</span>
          <input v-model.trim="form.equipment_type" maxlength="32" readonly />
        </label>
        <label>
          <span>点位标识 marker_name</span>
          <input v-model.trim="form.marker_name" required maxlength="128" readonly />
        </label>
        <label>
          <span>位置信息</span>
          <input v-model.trim="form.location" required maxlength="255" placeholder="例如：10F 北侧走廊靠会议室" />
        </label>
        <label>
          <span>生产日期</span>
          <input v-model="form.production_date" type="date" required />
        </label>
        <label>
          <span>质保到期{{ warrantyOptionalForEdit ? "（软管盘可不填）" : "" }}</span>
          <input v-model="formWarrantyStr" type="date" :required="!warrantyOptionalForEdit" />
        </label>
      </div>
      <div class="actions">
        <button type="submit" :disabled="!editingKey">保存</button>
        <button type="button" class="ghost" @click="resetForm">取消</button>
      </div>
      <p v-if="error" class="error">{{ error }}</p>
    </form>

    <div class="list-head">
      <div class="list-title">{{ activeFloor }} 清单（唯一竖向滚动区）</div>
      <div class="count-box">
        <span>灭火器 {{ floorTypeCounts.extinguisher }}</span>
        <span>消防栓 {{ floorTypeCounts.hydrant }}</span>
      </div>
    </div>
    <div class="vertical-list">
      <div v-for="item in filteredItems" :key="item.key" class="list-item">
        <div class="list-main">
          <div class="list-marker mono">{{ item.marker_name }}</div>
          <div v-if="item.defaultType === '消防栓'" class="list-sub">类型：消防栓 ｜ {{ hydrantSummary(item.hydrantRows) }}</div>
          <div v-else class="list-sub">
            类型：{{ item.row?.equipment_type || item.defaultType }} ｜ 位置：{{ item.row?.location || "未录入" }} ｜ 生产：{{
              item.row?.production_date || "未录入"
            }}
            ｜ 质保：{{ item.row?.warranty_until ?? "未录入" }}
          </div>
        </div>
        <div class="list-actions">
          <button type="button" class="ghost action-btn" @click="startEdit(item)">修改</button>
          <button type="button" class="danger action-btn" @click="clearItem(item)">清空</button>
        </div>
      </div>
      <div v-if="!filteredItems.length" class="empty">当前筛选无结果</div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import {
  HYDRANT_COMPONENT_KEYS,
  createFireEquipment,
  deleteFireEquipment,
  deleteFireEquipmentsByMarker,
  fetchFireEquipments,
  isHydrantMarkerName,
  isHydrantWarrantyOptional,
  type FireEquipmentItem,
  type FireEquipmentPayload,
  type HydrantComponentKey,
  updateFireEquipment
} from "../../api/fireEquipment";

type FloorCode = "10F" | "11F";
type LedgerItem = {
  key: string;
  marker_name: string;
  defaultType: "灭火器" | "消防栓";
  row?: FireEquipmentItem;
  hydrantRows?: FireEquipmentItem[];
};

const rows = ref<FireEquipmentItem[]>([]);
const activeFloor = ref<FloorCode>("10F");
const editingKey = ref<string>("");
const hydrantSubKey = ref<HydrantComponentKey>("软管盘");
const error = ref("");
const draftMarkerKeyword = ref("");
const draftType = ref<"" | "灭火器" | "消防栓">("");
const appliedMarkerKeyword = ref("");
const appliedType = ref<"" | "灭火器" | "消防栓">("");
const modelMarkers = ref<Record<FloorCode, string[]>>({ "10F": [], "11F": [] });
const gltfLoader = new GLTFLoader();

const form = reactive<FireEquipmentPayload>({
  name: "",
  equipment_type: "灭火器",
  marker_name: "",
  component_key: "",
  location: "",
  production_date: "",
  warranty_until: null
});

const editingItem = computed(() => floorItems.value.find((i) => i.key === editingKey.value));
const editingIsHydrant = computed(() => Boolean(editingKey.value && editingItem.value?.defaultType === "消防栓"));
const warrantyOptionalForEdit = computed(
  () => editingIsHydrant.value && isHydrantWarrantyOptional(hydrantSubKey.value)
);

/** date 输入框用空字符串表示未填，与 payload 的 null 互转 */
const formWarrantyStr = computed({
  get: () => (form.warranty_until == null || form.warranty_until === "" ? "" : String(form.warranty_until)),
  set: (v: string) => {
    form.warranty_until = v.trim() === "" ? null : v;
  }
});

function resetForm() {
  editingKey.value = "";
  hydrantSubKey.value = "软管盘";
  error.value = "";
  form.name = "";
  form.equipment_type = "灭火器";
  form.marker_name = "";
  form.component_key = "";
  form.location = "";
  form.production_date = "";
  form.warranty_until = null;
}

function inferDefaultType(markerName: string): "灭火器" | "消防栓" {
  return isHydrantMarkerName(markerName) ? "消防栓" : "灭火器";
}

function inferFloor(markerName: string): FloorCode | null {
  if (/^10f-/i.test(markerName)) return "10F";
  if (/^11f-/i.test(markerName)) return "11F";
  return null;
}

function isFireMarkerName(name: string): boolean {
  if (!/^(10F-|11F-)/i.test(name)) return false;
  if (/^(10F|11F)-Firefighting/i.test(name)) return true;
  return isHydrantMarkerName(name);
}

function isHydrantPartFilled(r: FireEquipmentItem): boolean {
  if (!r.location?.trim() || !r.production_date) return false;
  if (isHydrantWarrantyOptional(r.component_key)) return true;
  return Boolean(r.warranty_until);
}

function hydrantSummary(hRows?: FireEquipmentItem[]): string {
  const keys = HYDRANT_COMPONENT_KEYS;
  if (!hRows?.length) {
    return `子项 0/${keys.length} 已完整录入`;
  }
  const n = keys.filter((k) => {
    const r = hRows.find((x) => x.component_key === k);
    return r && isHydrantPartFilled(r);
  }).length;
  const bits = keys.map((k) => {
    const r = hRows.find((x) => x.component_key === k);
    const ok = r && isHydrantPartFilled(r);
    return `${k}${ok ? "✓" : "—"}`;
  });
  return `${n}/${keys.length} 已录 ｜ ${bits.join(" ")}`;
}

async function loadModelMarkers(assetName: string): Promise<string[]> {
  const scene = await new Promise<import("three").Group | null>((resolve) => {
    gltfLoader.load(
      `/model/${assetName}.glb`,
      (gltf) => resolve(gltf.scene),
      undefined,
      () => resolve(null)
    );
  });
  if (!scene) return [];
  const out = new Set<string>();
  scene.traverse((obj) => {
    if (obj.name && isFireMarkerName(obj.name)) out.add(obj.name);
  });
  return [...out].sort((a, b) => a.localeCompare(b, "zh-Hans-CN", { sensitivity: "base", numeric: true }));
}

async function loadMarkersFrom3D() {
  const [f10, f11] = await Promise.all([loadModelMarkers("10F_8"), loadModelMarkers("11F_9")]);
  modelMarkers.value = {
    "10F": f10.filter((x) => /^10F-/i.test(x)),
    "11F": f11.filter((x) => /^11F-/i.test(x))
  };
}

async function reload() {
  rows.value = await fetchFireEquipments();
}

const floorItems = computed<LedgerItem[]>(() => {
  const base = [...modelMarkers.value[activeFloor.value]];
  const byMarker = new Map<string, FireEquipmentItem[]>();
  for (const row of rows.value) {
    const m = row.marker_name?.trim();
    if (!m) continue;
    if (!byMarker.has(m)) byMarker.set(m, []);
    byMarker.get(m)!.push(row);
  }
  for (const row of rows.value) {
    if (inferFloor(row.marker_name) === activeFloor.value && !base.includes(row.marker_name)) {
      base.push(row.marker_name);
    }
  }
  return base.map((marker) => {
    const sub = byMarker.get(marker) || [];
    const defaultType = inferDefaultType(marker);
    if (defaultType === "消防栓") {
      return { key: marker, marker_name: marker, defaultType: "消防栓", hydrantRows: sub };
    }
    const row = sub.find((r) => !r.component_key) ?? sub[0];
    return { key: marker, marker_name: marker, defaultType: "灭火器", row };
  });
});

const filteredItems = computed<LedgerItem[]>(() => {
  const keyword = appliedMarkerKeyword.value.trim().toLowerCase();
  const t = appliedType.value;
  return floorItems.value.filter((item) => {
    const type = item.defaultType;
    if (t && type !== t) return false;
    if (!keyword) return true;
    return item.marker_name.toLowerCase().includes(keyword);
  });
});

const floorTypeCounts = computed(() => {
  let extinguisher = 0;
  let hydrant = 0;
  for (const item of floorItems.value) {
    if (item.defaultType === "消防栓") hydrant += 1;
    else extinguisher += 1;
  }
  return { extinguisher, hydrant };
});

function applyFilter() {
  appliedMarkerKeyword.value = draftMarkerKeyword.value.trim();
  appliedType.value = draftType.value;
}

function clearFilter() {
  draftMarkerKeyword.value = "";
  draftType.value = "";
  appliedMarkerKeyword.value = "";
  appliedType.value = "";
}

function parseErrorMessage(err: unknown): string {
  const ax = err as { response?: { data?: { message?: string; detail?: string } } };
  return ax.response?.data?.message || ax.response?.data?.detail || "操作失败，请稍后重试";
}

function fillHydrantPartFromRows(hRows: FireEquipmentItem[], part: HydrantComponentKey) {
  const r = hRows.find((x) => x.component_key === part);
  form.equipment_type = "消防栓";
  form.component_key = part;
  form.name = r?.name?.trim() || `${form.marker_name} · ${part}`;
  form.location = r?.location || "";
  form.production_date = r?.production_date || "";
  form.warranty_until = r?.warranty_until ?? null;
}

function startEdit(item: LedgerItem) {
  editingKey.value = item.key;
  error.value = "";
  form.marker_name = item.marker_name;
  if (item.defaultType === "消防栓") {
    hydrantSubKey.value = "软管盘";
    form.equipment_type = "消防栓";
    fillHydrantPartFromRows(item.hydrantRows || [], hydrantSubKey.value);
  } else {
    form.equipment_type = "灭火器";
    form.component_key = "";
    form.name = item.row?.name?.trim() || item.marker_name;
    form.location = item.row?.location || "";
    form.production_date = item.row?.production_date || "";
    form.warranty_until = item.row?.warranty_until ?? null;
  }
}

watch(hydrantSubKey, (part) => {
  if (!editingKey.value) return;
  const it = floorItems.value.find((i) => i.key === editingKey.value);
  if (!it || it.defaultType !== "消防栓") return;
  fillHydrantPartFromRows(it.hydrantRows || [], part as HydrantComponentKey);
});

async function submitForm() {
  if (!editingKey.value) return;
  const target = floorItems.value.find((i) => i.key === editingKey.value);
  if (!target) return;
  error.value = "";
  try {
    if (target.defaultType === "消防栓") {
      const part = hydrantSubKey.value;
      const wTrim = formWarrantyStr.value.trim();
      const warrantyPayload: string | null = isHydrantWarrantyOptional(part) ? (wTrim === "" ? null : wTrim) : wTrim;
      if (!isHydrantWarrantyOptional(part) && !warrantyPayload) {
        error.value = "请填写质保到期";
        return;
      }
      const payload: FireEquipmentPayload = {
        name: `${target.marker_name} · ${part}`,
        equipment_type: "消防栓",
        marker_name: target.marker_name,
        component_key: part,
        location: form.location.trim(),
        production_date: form.production_date,
        warranty_until: warrantyPayload
      };
      const exist = target.hydrantRows?.find((r) => r.component_key === part);
      if (exist?.id) await updateFireEquipment(exist.id, payload);
      else await createFireEquipment(payload);
    } else {
      const wTrim = formWarrantyStr.value.trim();
      if (!wTrim) {
        error.value = "请填写质保到期";
        return;
      }
      const payload: FireEquipmentPayload = {
        name: form.name.trim() || target.marker_name,
        equipment_type: "灭火器",
        marker_name: target.marker_name,
        component_key: "",
        location: form.location.trim(),
        production_date: form.production_date,
        warranty_until: wTrim
      };
      if (target.row?.id) await updateFireEquipment(target.row.id, payload);
      else await createFireEquipment(payload);
    }
    await reload();
    resetForm();
  } catch (err: unknown) {
    error.value = parseErrorMessage(err);
  }
}

async function clearItem(item: LedgerItem) {
  error.value = "";
  try {
    if (item.defaultType === "消防栓") {
      await deleteFireEquipmentsByMarker(item.marker_name);
    } else if (item.row?.id) {
      await deleteFireEquipment(item.row.id);
    }
    if (editingKey.value === item.key) resetForm();
    await reload();
  } catch (err: unknown) {
    error.value = parseErrorMessage(err);
  }
}

watch(activeFloor, () => {
  resetForm();
  clearFilter();
});

onMounted(async () => {
  try {
    await loadMarkersFrom3D();
    await reload();
  } catch (err: unknown) {
    error.value = parseErrorMessage(err);
  }
});
</script>

<style scoped>
.panel { border-radius: 22px; padding: 18px; background: #fff; box-shadow: 0 14px 36px rgba(15, 23, 42, 0.08); }
.panel-head h2 { margin: 0 0 8px; font-size: 20px; color: #0f172a; }
.panel-head p { margin: 0; font-size: 13px; line-height: 1.65; color: #64748b; }
.floor-tabs { margin-top: 12px; display: flex; gap: 8px; }
.floor-tabs button { border: none; border-radius: 999px; padding: 8px 12px; background: #e2e8f0; color: #334155; font-size: 12px; font-weight: 700; }
.floor-tabs button.active { background: #0ea5e9; color: #fff; }
.module-box { margin-top: 14px; border: 1px solid #e2e8f0; border-radius: 16px; padding: 12px; background: #f8fafc; }
.module-title { font-size: 13px; font-weight: 700; color: #0f172a; margin-bottom: 10px; }
.search-row { margin-top: 12px; display: grid; grid-template-columns: 1fr; gap: 8px; }
.search-row input, .search-row select { border: 1px solid #cbd5e1; border-radius: 10px; padding: 8px 10px; font-size: 13px; }
.filter-actions { margin-top: 10px; display: flex; gap: 8px; }
.filter-actions button, .actions button { border: none; border-radius: 10px; padding: 8px 12px; background: #0ea5e9; color: #fff; font-size: 12px; font-weight: 700; }
.filter-actions .ghost, .actions .ghost { background: #e2e8f0; color: #334155; }
.editor-title { margin-bottom: 10px; font-size: 12px; color: #475569; font-weight: 700; }
.hydrant-slot { margin-bottom: 10px; }
.hydrant-slot label { display: flex; flex-direction: column; gap: 6px; font-size: 12px; color: #334155; }
.hydrant-slot select { border: 1px solid #cbd5e1; border-radius: 10px; padding: 8px 10px; font-size: 13px; max-width: 280px; }
.grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.grid label { display: flex; flex-direction: column; gap: 6px; font-size: 12px; color: #334155; }
.grid input, .grid select { border: 1px solid #cbd5e1; border-radius: 10px; padding: 8px 10px; font-size: 13px; }
.actions { margin-top: 12px; display: flex; gap: 8px; }
.actions button:disabled { opacity: 0.5; }
.error { margin: 10px 0 0; color: #b91c1c; font-size: 12px; }
.list-head { margin-top: 14px; display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.list-title { margin-top: 0; font-size: 12px; color: #475569; font-weight: 700; }
.count-box { display: flex; gap: 8px; flex-wrap: wrap; justify-content: flex-end; }
.count-box span { border-radius: 999px; padding: 4px 10px; font-size: 12px; font-weight: 700; color: #0f172a; background: #e2e8f0; }
.vertical-list { margin-top: 8px; max-height: 520px; overflow-y: auto; border: 1px solid #e2e8f0; border-radius: 12px; background: #fff; }
.list-item { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; padding: 10px 12px; border-bottom: 1px solid #f1f5f9; }
.list-item:last-child { border-bottom: none; }
.list-main { min-width: 0; flex: 1; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace; }
.list-marker { font-size: 13px; color: #0f172a; font-weight: 700; }
.list-sub { margin-top: 4px; font-size: 12px; color: #475569; line-height: 1.5; }
.list-actions { display: flex; gap: 6px; }
.action-btn { border: none; border-radius: 8px; padding: 6px 8px; font-size: 12px; }
.ghost { background: #e2e8f0; color: #334155; }
.danger { background: #fee2e2; color: #b91c1c; }
.empty { padding: 12px; color: #64748b; font-size: 12px; }
@media (max-width: 640px) { .grid { grid-template-columns: 1fr; } }
</style>
