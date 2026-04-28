<template>
  <Teleport to="body">
    <div v-if="show" class="fe-overlay" role="dialog" aria-modal="true" @click.self="close">
      <div class="fe-panel" @click.stop>
        <div class="fe-head">
          <div>
            <div class="fe-title">&#28781;&#28779;&#29992;&#20855;&#21488;&#36134;</div>
            <div class="fe-sub mono">{{ markerName }}</div>
            <div class="fe-type">{{ kind === "hydrant" ? "\u6d88\u9632\u6813\uff08\u5206\u5b50\u9879\uff09" : "\u706d\u706b\u5668" }}</div>
          </div>
          <button type="button" class="fe-close" @click="close">&#20851;&#38381;</button>
        </div>

        <template v-if="kind === 'hydrant'">
          <div class="fe-row">
            <label class="fe-label">&#23376;&#39033;</label>
            <select v-model="hydrantSubKey" class="fe-input">
              <option v-for="k in HYDRANT_COMPONENT_KEYS" :key="k" :value="k">{{ k }}</option>
            </select>
          </div>
        </template>

        <div class="fe-grid">
          <label v-if="kind === 'extinguisher'" class="fe-field">
            <span>&#21517;&#31216;</span>
            <input v-model.trim="form.name" class="fe-input" maxlength="128" />
          </label>
          <label class="fe-field">
            <span>&#20301;&#32622;&#20449;&#24687;</span>
            <input v-model.trim="form.location" class="fe-input" required maxlength="255" />
          </label>
          <label class="fe-field">
            <span>&#29983;&#20135;&#26085;&#26399;</span>
            <input v-model="form.production_date" class="fe-input" type="date" required />
          </label>
          <label class="fe-field">
            <span>&#36136;&#20445;&#21040;&#26399;{{ warrantyOptional ? "\uff08\u8f6f\u7ba1\u76d8\u53ef\u4e0d\u586b\uff09" : "" }}</span>
            <input v-model="formWarrantyStr" class="fe-input" type="date" :required="!warrantyOptional" />
          </label>
        </div>

        <p v-if="error" class="fe-error">{{ error }}</p>

        <div class="fe-actions">
          <button type="button" class="fe-primary" :disabled="saving" @click="submit">&#20445;&#23384;</button>
          <button type="button" class="fe-ghost" :disabled="saving" @click="close">&#21462;&#28040;</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import {
  HYDRANT_COMPONENT_KEYS,
  createFireEquipment,
  isHydrantWarrantyOptional,
  type FireEquipmentItem,
  type FireEquipmentPayload,
  type HydrantComponentKey,
  updateFireEquipment
} from "../../api/fireEquipment";

const props = defineProps<{
  show: boolean;
  markerName: string;
  kind: "extinguisher" | "hydrant";
  ledgerRows: FireEquipmentItem[];
}>();

const emit = defineEmits<{
  "update:show": [value: boolean];
  saved: [];
}>();

const saving = ref(false);
const error = ref("");
const hydrantSubKey = ref<HydrantComponentKey>("\u8f6f\u7ba1\u76d8");

const form = reactive<FireEquipmentPayload>({
  name: "",
  equipment_type: "\u706d\u706b\u5668",
  marker_name: "",
  component_key: "",
  location: "",
  production_date: "",
  warranty_until: null
});

const warrantyOptional = computed(
  () => props.kind === "hydrant" && isHydrantWarrantyOptional(hydrantSubKey.value)
);

const formWarrantyStr = computed({
  get: () => (form.warranty_until == null || form.warranty_until === "" ? "" : String(form.warranty_until)),
  set: (v: string) => {
    form.warranty_until = v.trim() === "" ? null : v;
  }
});

function parseErrorMessage(err: unknown): string {
  const ax = err as { response?: { data?: { message?: string; detail?: unknown } } };
  const d = ax.response?.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d) && d[0]?.msg) return String(d[0].msg);
  return ax.response?.data?.message || "\u4fdd\u5b58\u5931\u8d25\uff0c\u8bf7\u7a0d\u540e\u91cd\u8bd5";
}

function fillHydrantPart(rows: FireEquipmentItem[], part: HydrantComponentKey) {
  const r = rows.find((x) => x.component_key === part);
  form.equipment_type = "\u6d88\u9632\u6813";
  form.component_key = part;
  form.marker_name = props.markerName;
  form.name = r?.name?.trim() || `${props.markerName} · ${part}`;
  form.location = r?.location || "";
  form.production_date = r?.production_date || "";
  form.warranty_until = r?.warranty_until ?? null;
}

function fillExtinguisher(rows: FireEquipmentItem[]) {
  const r = rows.find((x) => !x.component_key) ?? rows[0];
  form.equipment_type = "\u706d\u706b\u5668";
  form.component_key = "";
  form.marker_name = props.markerName;
  form.name = r?.name?.trim() || props.markerName;
  form.location = r?.location || "";
  form.production_date = r?.production_date || "";
  form.warranty_until = r?.warranty_until ?? null;
}

function syncFormFromProps() {
  error.value = "";
  if (!props.markerName) return;
  if (props.kind === "hydrant") {
    hydrantSubKey.value = "\u8f6f\u7ba1\u76d8";
    fillHydrantPart(props.ledgerRows, hydrantSubKey.value);
  } else {
    fillExtinguisher(props.ledgerRows);
  }
}

watch(
  () => [props.show, props.markerName, props.kind, props.ledgerRows] as const,
  ([open]) => {
    if (open) syncFormFromProps();
  }
);

watch(hydrantSubKey, (part) => {
  if (!props.show || props.kind !== "hydrant") return;
  fillHydrantPart(props.ledgerRows, part as HydrantComponentKey);
});

function close() {
  emit("update:show", false);
}

async function submit() {
  error.value = "";
  if (!props.markerName.trim()) return;
  saving.value = true;
  try {
    if (props.kind === "hydrant") {
      const part = hydrantSubKey.value;
      const wTrim = formWarrantyStr.value.trim();
      const warrantyPayload: string | null = isHydrantWarrantyOptional(part) ? (wTrim === "" ? null : wTrim) : wTrim;
      if (!isHydrantWarrantyOptional(part) && !warrantyPayload) {
        error.value = "\u8bf7\u586b\u5199\u8d28\u4fdd\u5230\u671f";
        return;
      }
      const payload: FireEquipmentPayload = {
        name: `${props.markerName} · ${part}`,
        equipment_type: "\u6d88\u9632\u6813",
        marker_name: props.markerName,
        component_key: part,
        location: form.location.trim(),
        production_date: form.production_date,
        warranty_until: warrantyPayload
      };
      const exist = props.ledgerRows.find((r) => r.component_key === part);
      if (exist?.id) await updateFireEquipment(exist.id, payload);
      else await createFireEquipment(payload);
    } else {
      const wTrim = formWarrantyStr.value.trim();
      if (!wTrim) {
        error.value = "\u8bf7\u586b\u5199\u8d28\u4fdd\u5230\u671f";
        return;
      }
      const payload: FireEquipmentPayload = {
        name: form.name.trim() || props.markerName,
        equipment_type: "\u706d\u706b\u5668",
        marker_name: props.markerName,
        component_key: "",
        location: form.location.trim(),
        production_date: form.production_date,
        warranty_until: wTrim
      };
      const r = props.ledgerRows.find((x) => !x.component_key) ?? props.ledgerRows[0];
      if (r?.id) await updateFireEquipment(r.id, payload);
      else await createFireEquipment(payload);
    }
    emit("saved");
    close();
  } catch (err: unknown) {
    error.value = parseErrorMessage(err);
  } finally {
    saving.value = false;
  }
}
</script>

<style scoped>
.fe-overlay {
  position: fixed;
  inset: 0;
  z-index: 200;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  padding: 16px;
  background: rgba(15, 23, 42, 0.45);
}

@media (min-width: 520px) {
  .fe-overlay {
    align-items: center;
  }
}

.fe-panel {
  width: min(100%, 420px);
  max-height: min(88vh, 640px);
  overflow: auto;
  border-radius: 20px;
  padding: 16px;
  background: #fff;
  box-shadow: 0 24px 48px rgba(15, 23, 42, 0.2);
}

.fe-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
}

.fe-title {
  font-size: 16px;
  font-weight: 800;
  color: #0f172a;
}

.fe-sub {
  margin-top: 6px;
  font-size: 12px;
  color: #64748b;
  word-break: break-all;
}

.fe-type {
  margin-top: 4px;
  font-size: 12px;
  font-weight: 700;
  color: #0369a1;
}

.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}

.fe-close {
  flex: 0 0 auto;
  border: none;
  border-radius: 999px;
  padding: 8px 12px;
  background: #e2e8f0;
  color: #334155;
  font-size: 12px;
  font-weight: 700;
}

.fe-row {
  margin-top: 14px;
}

.fe-label {
  display: block;
  font-size: 12px;
  font-weight: 700;
  color: #475569;
  margin-bottom: 6px;
}

.fe-grid {
  margin-top: 12px;
  display: grid;
  gap: 10px;
}

.fe-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12px;
  font-weight: 700;
  color: #334155;
}

.fe-input {
  border: 1px solid #cbd5e1;
  border-radius: 10px;
  padding: 8px 10px;
  font-size: 13px;
}

.fe-error {
  margin: 10px 0 0;
  font-size: 12px;
  color: #b91c1c;
}

.fe-actions {
  margin-top: 16px;
  display: flex;
  gap: 8px;
}

.fe-primary {
  border: none;
  border-radius: 10px;
  padding: 10px 14px;
  background: #0ea5e9;
  color: #fff;
  font-size: 13px;
  font-weight: 700;
}

.fe-primary:disabled {
  opacity: 0.55;
}

.fe-ghost {
  border: none;
  border-radius: 10px;
  padding: 10px 14px;
  background: #e2e8f0;
  color: #334155;
  font-size: 13px;
  font-weight: 700;
}
</style>
