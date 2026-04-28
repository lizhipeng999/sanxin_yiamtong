<template>
  <div class="stack">
    <section class="hero-card">
      <div class="eyebrow">空间模块</div>
      <h2>电子卡位图业务入口</h2>
      <p class="lead">
        与首页 3D 卡位图互补：此处承接会议室预约、灭火用具台账等行政协同能力；数据与流程将按业务迭代接入。
      </p>
    </section>

    <section class="section-card">
      <div class="section-head">
        <div>
          <div class="section-title">功能入口</div>
          <div class="section-sub">Tab 切换保持各页状态；离开空间模块后再次进入会刷新会话缓存。</div>
        </div>
      </div>
      <div class="entry-grid">
        <button type="button" class="entry-btn" @click="router.push('/space/meeting-rooms')">
          <span class="entry-chip accent-blue">预约</span>
          <span class="entry-title">会议室预约</span>
          <span class="entry-subtitle">11F 会议室 + 10F 1/2/3 号会议室，与卡位图一致</span>
        </button>
        <button
          v-if="canViewSpaceAdminFeatures"
          type="button"
          class="entry-btn"
          @click="router.push('/space/fire-equipment')"
        >
          <span class="entry-chip accent-amber">台账</span>
          <span class="entry-title">灭火用具数据</span>
          <span class="entry-subtitle">点位与巡检数据</span>
        </button>
        <button
          v-if="canViewSpaceAdminFeatures"
          type="button"
          class="entry-btn"
          @click="router.push('/space/expiry-alerts')"
        >
          <span class="entry-chip accent-rose">预警</span>
          <span class="entry-title">临期通知</span>
          <span class="entry-subtitle">40天内质保到期提醒</span>
        </button>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "../../stores/auth";
import { isOfficeModuleAdmin } from "../../utils/officeAccess";

const router = useRouter();
const authStore = useAuthStore();

const canViewSpaceAdminFeatures = computed(() => {
  authStore.loadFromStorage();
  return isOfficeModuleAdmin(authStore.user?.roles);
});
</script>

<style scoped>
.stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.hero-card {
  border-radius: 22px;
  padding: 18px;
  background: linear-gradient(180deg, #0f172a, #0e7490 88%, #0891b2);
  color: #fff;
}

.eyebrow {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: rgba(255, 255, 255, 0.75);
}

.hero-card h2 {
  margin: 10px 0 8px;
  font-size: 22px;
  line-height: 1.25;
}

.lead {
  margin: 0;
  font-size: 13px;
  line-height: 1.65;
  color: rgba(255, 255, 255, 0.88);
}

.section-card {
  border-radius: 22px;
  padding: 16px;
  background: #fff;
  box-shadow: 0 14px 36px rgba(15, 23, 42, 0.08);
}

.section-head {
  margin-bottom: 12px;
}

.section-title {
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.section-sub {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.55;
  color: #64748b;
}

.entry-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 10px;
}

@media (min-width: 520px) {
  .entry-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

.entry-btn {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
  border: 1px solid #e2e8f0;
  border-radius: 18px;
  padding: 14px;
  background: #f8fafc;
  text-align: left;
}

.entry-btn:active {
  background: #f1f5f9;
}

.entry-chip {
  display: inline-flex;
  border-radius: 999px;
  padding: 4px 10px;
  font-size: 11px;
  font-weight: 700;
}

.accent-blue {
  background: #e0f2fe;
  color: #0369a1;
}

.accent-amber {
  background: #ffedd5;
  color: #c2410c;
}

.accent-rose {
  background: #ffe4e6;
  color: #be123c;
}

.entry-title {
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.entry-subtitle {
  font-size: 12px;
  color: #64748b;
  line-height: 1.5;
}
</style>
