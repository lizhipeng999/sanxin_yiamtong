<template>
  <teleport to="body">
    <div v-if="modelValue" class="dcd-overlay" @click.self="close">
      <div class="dcd-dialog" role="dialog" aria-modal="true" :aria-labelledby="titleId">
        <div :id="titleId" class="dcd-title">{{ title }}</div>
        <div class="dcd-body">
          <p v-if="lead" class="dcd-lead">{{ lead }}</p>
          <div v-if="metaItems.length" class="dcd-meta">
            <div v-for="(it, i) in metaItems" :key="i" class="dcd-meta-row">
              <strong>{{ it.label }}</strong>：<span class="dcd-meta-val">{{ it.value }}</span>
            </div>
          </div>
          <div class="dcd-list">
            <div v-for="(line, i) in detailLines" :key="i" class="dcd-line">{{ line }}</div>
          </div>
        </div>
        <div class="dcd-actions">
          <button type="button" class="dcd-btn dcd-btn--secondary" :disabled="submitting" @click="close">
            {{ cancelText }}
          </button>
          <button type="button" class="dcd-btn dcd-btn--primary" :disabled="submitting || !detailLines.length" @click="emit('confirm')">
            {{ submitting ? submittingText : confirmText }}
          </button>
        </div>
      </div>
    </div>
  </teleport>
</template>

<script setup lang="ts">
import { computed, useId } from "vue";

export type DetailMetaItem = { label: string; value: string };

const props = withDefaults(
  defineProps<{
    modelValue: boolean;
    title: string;
    lead?: string;
    metaItems?: DetailMetaItem[];
    detailLines: string[];
    submitting?: boolean;
    confirmText?: string;
    cancelText?: string;
    submittingText?: string;
  }>(),
  {
    lead: "",
    metaItems: undefined,
    submitting: false,
    confirmText: "确认提交",
    cancelText: "取消",
    submittingText: "提交中…"
  }
);

const emit = defineEmits<{
  (e: "update:modelValue", v: boolean): void;
  (e: "confirm"): void;
}>();

const titleId = useId();

const metaItems = computed(() => props.metaItems ?? []);

function close() {
  if (props.submitting) return;
  emit("update:modelValue", false);
}
</script>

<style scoped>
.dcd-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 130;
  padding: 16px;
}

.dcd-dialog {
  background: #fff;
  border-radius: 20px;
  padding: 20px;
  max-width: 420px;
  width: 100%;
  box-shadow: 0 24px 48px rgba(15, 23, 42, 0.18);
}

.dcd-title {
  font-size: 17px;
  font-weight: 700;
  color: #0f172a;
}

.dcd-body {
  margin-top: 14px;
}

.dcd-lead {
  margin: 0 0 10px;
  font-size: 13px;
  color: #64748b;
  line-height: 1.5;
}

.dcd-meta {
  font-size: 13px;
  color: #334155;
  line-height: 1.65;
  margin-bottom: 12px;
}

.dcd-meta-row strong {
  color: #0f172a;
}

.dcd-meta-val {
  word-break: break-word;
}

.dcd-list {
  max-height: 220px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.dcd-line {
  padding: 10px 12px;
  background: #f8fafc;
  border-radius: 12px;
  font-size: 14px;
  color: #0f172a;
}

.dcd-actions {
  display: flex;
  gap: 10px;
  margin-top: 18px;
}

.dcd-btn {
  flex: 1;
  border: none;
  border-radius: 14px;
  padding: 12px;
  font-size: 15px;
  font-weight: 700;
  cursor: pointer;
}

.dcd-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.dcd-btn--secondary {
  background: #e0f2fe;
  color: #0369a1;
  font-weight: 600;
}

.dcd-btn--primary {
  background: linear-gradient(135deg, #0891b2, #2563eb);
  color: #fff;
}
</style>
