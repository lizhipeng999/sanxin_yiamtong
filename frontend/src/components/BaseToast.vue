<template>
  <transition name="toast-fade">
    <div v-if="show" class="toast" :class="typeClass">
      <div class="toast-title">{{ title }}</div>
      <div v-if="message" class="toast-message">{{ message }}</div>
    </div>
  </transition>
</template>

<script setup lang="ts">
import { computed } from "vue";

const props = withDefaults(
  defineProps<{
    show: boolean;
    title: string;
    message?: string;
    type?: "success" | "warning" | "error";
  }>(),
  {
    message: "",
    type: "success"
  }
);

const typeClass = computed(() => `toast-${props.type}`);
</script>

<style scoped>
.toast {
  position: fixed;
  left: 16px;
  right: 16px;
  bottom: 24px;
  z-index: 220;
  border-radius: 18px;
  padding: 14px 16px;
  color: #fff;
  box-shadow: 0 18px 42px rgba(15, 23, 42, 0.22);
}

.toast-success {
  background: linear-gradient(135deg, #0f766e, #14b8a6);
}

.toast-warning {
  background: linear-gradient(135deg, #c2410c, #f59e0b);
}

.toast-error {
  background: linear-gradient(135deg, #b91c1c, #ef4444);
}

.toast-title {
  font-size: 14px;
  font-weight: 700;
}

.toast-message {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.5;
  opacity: 0.96;
}

.toast-fade-enter-active,
.toast-fade-leave-active {
  transition: all 0.22s ease;
}

.toast-fade-enter-from,
.toast-fade-leave-to {
  opacity: 0;
  transform: translateY(12px);
}
</style>
