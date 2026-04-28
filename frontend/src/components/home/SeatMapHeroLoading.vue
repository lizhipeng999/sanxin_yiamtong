<template>
  <div class="seat-map-hero-loading" aria-hidden="true">
    <div class="inner">
      <span class="pulse" />
      <p>空间场景加载中…</p>
    </div>
  </div>
</template>

<style scoped>
.seat-map-hero-loading {
  position: fixed;
  inset: 0;
  z-index: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(160deg, #0b1220 0%, #1e293b 45%, #0f172a 100%);
  color: rgba(226, 232, 240, 0.85);
  font-size: 14px;
}

.inner {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
}

.pulse {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #38bdf8;
  animation: pulse 1.1s ease-in-out infinite;
}

@keyframes pulse {
  0%,
  100% {
    transform: scale(1);
    opacity: 0.9;
  }
  50% {
    transform: scale(1.35);
    opacity: 0.45;
  }
}

p {
  margin: 0;
  letter-spacing: 0.02em;
}
</style>
