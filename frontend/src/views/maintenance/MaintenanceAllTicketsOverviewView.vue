<template>
  <div class="stack">
    <section class="card intro-card">
      <div class="card-head">
        <div>
          <div class="card-title">所有工单概览</div>
          <p class="card-sub">
            汇总 IT 与日常维修两类工单。未完成含「待处理」「待用户评分」；已完成仅含已评价结案的工单（状态为已完结）。结案耗时为「提交时间 → 评价时间」的间隔，精确到分钟。
          </p>
        </div>
        <button type="button" class="text-btn" :disabled="loading" @click="refresh">
          {{ loading ? "刷新中…" : "刷新" }}
        </button>
      </div>
    </section>

    <div class="seg">
      <button type="button" class="seg-btn" :class="{ on: tab === 'incomplete' }" @click="tab = 'incomplete'">
        未完成
      </button>
      <button type="button" class="seg-btn" :class="{ on: tab === 'complete' }" @click="tab = 'complete'">
        已完成
      </button>
    </div>

    <section class="card">
      <div v-if="loading && !merged.length" class="muted">加载中…</div>
      <div v-else-if="!merged.length" class="muted">暂无工单数据</div>
      <template v-else>
        <template v-if="tab === 'incomplete'">
          <div class="stale-panel">
            <div class="stale-head">
              <div class="stale-title-row">
                <span class="stale-title">三天未完成工单</span>
                <span class="stale-count-pill">{{ staleThreeDayCount }} 条</span>
              </div>
              <p class="stale-sub">
                以北京时间计：自提交日所在自然日起，累计已满
                <strong>3 个自然日</strong>（含提交日）仍在「待处理 / 待用户评分」的工单。列表按提交时间从旧到新排列。
              </p>
            </div>
            <div class="stale-target-card">
              <div class="stale-target-title">当前超期推送对象</div>
              <div v-if="overdueNotifyTargetLoading" class="stale-target-loading muted">加载中…</div>
              <template v-else-if="overdueNotifyTarget">
                <div class="stale-target-meta">
                  <span class="mono">{{ overdueNotifyTarget.ding_userid }}</span>
                  <span>· {{ overdueNotifyTarget.name || "—" }}</span>
                  <span>· {{ overdueNotifyTarget.department_name || "—" }}</span>
                  <span>· {{ overdueNotifyTarget.position || "—" }}</span>
                </div>
                <div class="stale-target-meta stale-target-meta-soft">
                  <span>当前巡查间隔：{{ overdueNotifyTarget.poll_interval_minutes }} 分钟</span>
                  <span>·</span>
                  <span>当前提醒阈值：{{ thresholdHoursDisplay(overdueNotifyTarget.threshold_minutes) }}</span>
                </div>
              </template>
              <div class="stale-target-edit">
                <input
                  v-model.trim="overdueNotifyTargetEdit"
                  type="text"
                  class="stale-target-input"
                  placeholder="输入新的 ding_userid"
                />
                <button
                  type="button"
                  class="stale-target-btn"
                  :disabled="overdueNotifyTargetSaving"
                  @click="saveOverdueNotifyTarget"
                >
                  {{ overdueNotifyTargetSaving ? "保存中…" : "保存配置" }}
                </button>
              </div>
              <div class="stale-target-edit">
                <input
                  v-model.trim="overdueNotifyPollIntervalEdit"
                  type="number"
                  class="stale-target-input"
                  min="1"
                  step="1"
                  placeholder="巡查间隔（分钟）"
                />
                <input
                  v-model.trim="overdueNotifyThresholdEdit"
                  type="number"
                  class="stale-target-input"
                  min="1"
                  step="1"
                  placeholder="提醒阈值（小时）"
                />
              </div>
              <p class="stale-target-hint">仅对「三天未完成自动钉钉提醒」生效；需确保该 ding_userid 已同步到系统用户。</p>
            </div>
            <div v-if="!staleThreeDayIncomplete.length" class="stale-empty muted">暂无满三个自然日未完成的工单</div>
            <div
              v-else
              class="stale-list"
              :class="{ 'stale-list-scroll': staleThreeDayIncomplete.length > 3 }"
            >
              <div v-for="t in staleThreeDayIncomplete" :key="'stale-' + t.id" class="stale-line">
                <div class="stale-line-top">
                  <span class="mono">#{{ t.id }}</span>
                  <span class="channel-pill" :class="channelPillClass(t)">{{ channelLabel(t) }}</span>
                  <span class="pill" :class="statusClass(t)">{{ statusLabel(t) }}</span>
                  <span class="stale-nday">{{ naturalDaysLabel(t) }}</span>
                </div>
                <div class="stale-line-meta">
                  {{ t.applicant_name }} · {{ t.floor }} / {{ t.seat_number }} · 提交
                  {{ formatDateTimeAsiaShanghai(t.created_at) }}
                </div>
                <div class="stale-fault text-clip">{{ t.fault_description }}</div>
              </div>
            </div>
          </div>
          <MaintenanceTicketSearchPanel
            v-model:fault="incFilterFault"
            v-model:result="incFilterResult"
            v-model:time-field="incFilterTimeField"
            v-model:time-start="incFilterTimeStart"
            v-model:time-end="incFilterTimeEnd"
            :total-count="incompleteBase.length"
            :shown-count="displayedTickets.length"
            @search="runIncompleteSearch"
            @reset="resetIncompleteFilters"
          />
        </template>
        <MaintenanceTicketSearchPanel
          v-else
          v-model:fault="compFilterFault"
          v-model:result="compFilterResult"
          v-model:time-field="compFilterTimeField"
          v-model:time-start="compFilterTimeStart"
          v-model:time-end="compFilterTimeEnd"
          :total-count="completeBase.length"
          :shown-count="displayedTickets.length"
          @search="runCompleteSearch"
          @reset="resetCompleteFilters"
        >
          <template #extra>
            <div class="complete-extra">
              <div class="complete-extra-grid">
                <label class="extra-field">
                  <span class="extra-label">工单类型</span>
                  <select v-model="compFilterChannel" class="extra-input">
                    <option value="">全部</option>
                    <option value="it">IT</option>
                    <option value="daily">日常</option>
                  </select>
                </label>
                <label class="extra-field">
                  <span class="extra-label">最低星级</span>
                  <select v-model="compFilterRatingMin" class="extra-input">
                    <option value="">不限</option>
                    <option v-for="n in 5" :key="'rmin-' + n" :value="String(n)">{{ n }} 星</option>
                  </select>
                </label>
                <label class="extra-field">
                  <span class="extra-label">最高星级</span>
                  <select v-model="compFilterRatingMax" class="extra-input">
                    <option value="">不限</option>
                    <option v-for="n in 5" :key="'rmax-' + n" :value="String(n)">{{ n }} 星</option>
                  </select>
                </label>
                <label class="extra-field">
                  <span class="extra-label">最短结案耗时（分钟）</span>
                  <input
                    v-model="compFilterDurMin"
                    class="extra-input"
                    type="number"
                    min="0"
                    step="1"
                    placeholder="不限"
                  />
                </label>
                <label class="extra-field">
                  <span class="extra-label">最长结案耗时（分钟）</span>
                  <input
                    v-model="compFilterDurMax"
                    class="extra-input"
                    type="number"
                    min="0"
                    step="1"
                    placeholder="不限"
                  />
                </label>
              </div>
            </div>
          </template>
        </MaintenanceTicketSearchPanel>
        <div v-if="tab === 'complete'" class="export-actions">
          <button
            type="button"
            class="secondary-btn export-btn"
            :disabled="exportingAll || loading"
            @click="exportCompletedAll"
          >
            {{ exportingAll ? "导出中…" : `导出所有工单详情（${completeBase.length}）` }}
          </button>
          <button
            type="button"
            class="primary-btn export-btn"
            :disabled="exportingFiltered || loading"
            @click="exportCompletedFiltered"
          >
            {{ exportingFiltered ? "导出中…" : `导出筛选后工单详情（${displayedTickets.length}）` }}
          </button>
        </div>

        <div v-if="!tabBaseList.length" class="muted tab-empty">
          {{ tab === "incomplete" ? "暂无未完成工单" : "暂无已完成工单" }}
        </div>
        <div
          v-else-if="!displayedTickets.length"
          class="muted filter-empty"
        >
          没有符合当前检索条件的工单，可修改条件后点击「搜索」，或点击「清空条件」显示本 Tab 全部。
        </div>
        <div
          v-else
          class="ticket-list"
          :class="{ 'ticket-list-scroll': displayedTickets.length > 3 }"
        >
          <div v-for="t in displayedTickets" :key="t.id" class="ticket">
            <div class="ticket-top">
              <div class="ticket-id-row">
                <span class="mono">#{{ t.id }}</span>
                <span class="channel-pill" :class="channelPillClass(t)">{{ channelLabel(t) }}</span>
              </div>
              <span class="pill" :class="statusClass(t)">{{ statusLabel(t) }}</span>
            </div>
            <div class="who">{{ t.applicant_name }} · {{ t.applicant_department || "—" }}</div>
            <div class="meta">
              {{ t.floor }} / {{ t.seat_number }} · 期望（北京）{{ formatDateTimeAsiaShanghai(t.expected_repair_at) }}
            </div>
            <div class="meta mini-line">提交 {{ formatDateTimeAsiaShanghai(t.created_at) }}</div>
            <div v-if="t.handled_at" class="meta mini-line">处理 {{ formatDateTimeAsiaShanghai(t.handled_at) }}</div>
            <div v-if="t.rated_at" class="meta mini-line">评价 {{ formatDateTimeAsiaShanghai(t.rated_at) }}</div>
            <div v-if="tab === 'complete'" class="meta mini-line duration-line">
              结案耗时：{{ resolutionDisplay(t) }}
            </div>
            <div class="fault">{{ t.fault_description }}</div>
            <div v-if="t.handler_result" class="result"><strong>处理结果：</strong>{{ t.handler_result }}</div>
            <div v-if="t.rating != null" class="stars-line">用户评分：{{ t.rating }} 星</div>
            <div v-if="t.rating_comment" class="rating-comment-line">
              <strong>评价备注：</strong>{{ t.rating_comment }}
            </div>
          </div>
        </div>
      </template>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, inject, onActivated, ref } from "vue";
import MaintenanceTicketSearchPanel from "../../components/maintenance/MaintenanceTicketSearchPanel.vue";
import { useMaintenanceDataStore } from "../../stores/maintenanceData";
import {
  fetchMaintenanceOverdueNotifyTarget,
  setMaintenanceOverdueNotifyTarget,
  type MaintenanceOverdueNotifyTarget,
  type MaintenanceTicket
} from "../../api/maintenance";
import { beijingInclusiveNaturalDaysSince, formatDateTimeAsiaShanghai, formatHttpError } from "../../utils/format";
import {
  closedTicketResolutionMinutes,
  filterMaintenanceTicketsBySearch,
  formatResolutionDurationFromMinutes
} from "../../utils/maintenanceTicketSearch";

const maintenanceStore = useMaintenanceDataStore();
const showToast =
  inject<(title: string, message?: string, type?: "success" | "warning" | "error") => void>("maintenanceShowToast") ??
  (() => {});

const tab = ref<"incomplete" | "complete">("incomplete");
const loading = ref(false);
const merged = ref<MaintenanceTicket[]>([]);
const exportingAll = ref(false);
const exportingFiltered = ref(false);
const overdueNotifyTargetLoading = ref(false);
const overdueNotifyTargetSaving = ref(false);
const overdueNotifyTarget = ref<MaintenanceOverdueNotifyTarget | null>(null);
const overdueNotifyTargetEdit = ref("");
const overdueNotifyThresholdEdit = ref("");
const overdueNotifyPollIntervalEdit = ref("");

/** 未完成 Tab：筛选表单与已应用条件（与「我的工单」一致，点「搜索」生效） */
const incFilterFault = ref("");
const incFilterResult = ref("");
const incFilterTimeField = ref<"created" | "expected" | "handled">("created");
const incFilterTimeStart = ref("");
const incFilterTimeEnd = ref("");
const incAppliedFault = ref("");
const incAppliedResult = ref("");
const incAppliedTimeField = ref<"created" | "expected" | "handled">("created");
const incAppliedTimeStart = ref("");
const incAppliedTimeEnd = ref("");

/** 已完成 Tab */
const compFilterFault = ref("");
const compFilterResult = ref("");
const compFilterTimeField = ref<"created" | "expected" | "handled">("created");
const compFilterTimeStart = ref("");
const compFilterTimeEnd = ref("");
const compAppliedFault = ref("");
const compAppliedResult = ref("");
const compAppliedTimeField = ref<"created" | "expected" | "handled">("created");
const compAppliedTimeStart = ref("");
const compAppliedTimeEnd = ref("");

/** 已完成 Tab：结案耗时 / 星级 / 渠道（与主筛选共用「搜索」「清空」） */
const compFilterChannel = ref<"" | "it" | "daily">("");
const compFilterRatingMin = ref("");
const compFilterRatingMax = ref("");
const compFilterDurMin = ref("");
const compFilterDurMax = ref("");
const compAppliedChannel = ref<"" | "it" | "daily">("");
const compAppliedRatingMin = ref<number | null>(null);
const compAppliedRatingMax = ref<number | null>(null);
const compAppliedDurMin = ref<number | null>(null);
const compAppliedDurMax = ref<number | null>(null);

const incompleteBase = computed(() => merged.value.filter((t) => t.status !== "closed"));
const completeBase = computed(() => merged.value.filter((t) => t.status === "closed"));

/** 满三个自然日（含提交日、按北京时间计）仍未结案的工单，用于消息列表；与上方筛选无联动 */
const staleThreeDayIncomplete = computed(() => {
  const items = incompleteBase.value.filter((t) => {
    const days = beijingInclusiveNaturalDaysSince(t.created_at);
    return days != null && days >= 3;
  });
  return items.sort((a, b) => {
    const ap = a.created_at || "";
    const bp = b.created_at || "";
    if (ap !== bp) return ap < bp ? -1 : ap > bp ? 1 : 0;
    return a.id - b.id;
  });
});

const staleThreeDayCount = computed(() => staleThreeDayIncomplete.value.length);

const tabBaseList = computed(() => (tab.value === "incomplete" ? incompleteBase.value : completeBase.value));

const displayedTickets = computed(() => {
  if (tab.value === "incomplete") {
    return filterMaintenanceTicketsBySearch(incompleteBase.value, {
      fault: incAppliedFault.value,
      result: incAppliedResult.value,
      timeField: incAppliedTimeField.value,
      timeStart: incAppliedTimeStart.value,
      timeEnd: incAppliedTimeEnd.value
    });
  }
  return filterMaintenanceTicketsBySearch(completeBase.value, {
    fault: compAppliedFault.value,
    result: compAppliedResult.value,
    timeField: compAppliedTimeField.value,
    timeStart: compAppliedTimeStart.value,
    timeEnd: compAppliedTimeEnd.value,
    channel: compAppliedChannel.value,
    ratingMin: compAppliedRatingMin.value,
    ratingMax: compAppliedRatingMax.value,
    durationMinMinutes: compAppliedDurMin.value,
    durationMaxMinutes: compAppliedDurMax.value
  });
});

function runIncompleteSearch() {
  incAppliedFault.value = incFilterFault.value.trim();
  incAppliedResult.value = incFilterResult.value.trim();
  incAppliedTimeField.value = incFilterTimeField.value;
  incAppliedTimeStart.value = incFilterTimeStart.value.trim();
  incAppliedTimeEnd.value = incFilterTimeEnd.value.trim();
}

function resetIncompleteFilters() {
  incFilterFault.value = "";
  incFilterResult.value = "";
  incFilterTimeField.value = "created";
  incFilterTimeStart.value = "";
  incFilterTimeEnd.value = "";
  incAppliedFault.value = "";
  incAppliedResult.value = "";
  incAppliedTimeField.value = "created";
  incAppliedTimeStart.value = "";
  incAppliedTimeEnd.value = "";
}

function parseOptionalNonNegativeInt(raw: string): number | null {
  const t = String(raw ?? "").trim();
  if (!t) return null;
  const n = Number(t);
  if (!Number.isFinite(n) || n < 0 || !Number.isInteger(n)) {
    showToast("筛选提示", "结案耗时请填写非负整数（分钟）", "warning");
    return null;
  }
  return n;
}

function parseOptionalStarSegment(raw: string): number | null {
  const t = raw.trim();
  if (!t) return null;
  const n = Number(t);
  if (!Number.isInteger(n) || n < 1 || n > 5) return null;
  return n;
}

function runCompleteSearch() {
  let rMin = parseOptionalStarSegment(compFilterRatingMin.value);
  let rMax = parseOptionalStarSegment(compFilterRatingMax.value);
  if (rMin != null && rMax != null && rMin > rMax) {
    const x = rMin;
    rMin = rMax;
    rMax = x;
  }

  const durMinRaw = String(compFilterDurMin.value ?? "").trim();
  const durMaxRaw = String(compFilterDurMax.value ?? "").trim();
  const dMin = parseOptionalNonNegativeInt(durMinRaw);
  if (dMin === null && durMinRaw) return;
  const dMax = parseOptionalNonNegativeInt(durMaxRaw);
  if (dMax === null && durMaxRaw) return;
  if (dMin != null && dMax != null && dMin > dMax) {
    showToast("筛选提示", "最短结案耗时不能大于最长结案耗时", "warning");
    return;
  }

  compAppliedFault.value = compFilterFault.value.trim();
  compAppliedResult.value = compFilterResult.value.trim();
  compAppliedTimeField.value = compFilterTimeField.value;
  compAppliedTimeStart.value = compFilterTimeStart.value.trim();
  compAppliedTimeEnd.value = compFilterTimeEnd.value.trim();
  compAppliedChannel.value = compFilterChannel.value;
  compAppliedRatingMin.value = rMin;
  compAppliedRatingMax.value = rMax;
  compAppliedDurMin.value = dMin;
  compAppliedDurMax.value = dMax;
}

function resetCompleteFilters() {
  compFilterFault.value = "";
  compFilterResult.value = "";
  compFilterTimeField.value = "created";
  compFilterTimeStart.value = "";
  compFilterTimeEnd.value = "";
  compAppliedFault.value = "";
  compAppliedResult.value = "";
  compAppliedTimeField.value = "created";
  compAppliedTimeStart.value = "";
  compAppliedTimeEnd.value = "";
  compFilterChannel.value = "";
  compFilterRatingMin.value = "";
  compFilterRatingMax.value = "";
  compFilterDurMin.value = "";
  compFilterDurMax.value = "";
  compAppliedChannel.value = "";
  compAppliedRatingMin.value = null;
  compAppliedRatingMax.value = null;
  compAppliedDurMin.value = null;
  compAppliedDurMax.value = null;
}

function resolutionDisplay(t: MaintenanceTicket): string {
  const mins = closedTicketResolutionMinutes(t);
  if (mins == null) return "—";
  return `${formatResolutionDurationFromMinutes(mins)}（合计 ${mins} 分钟）`;
}

function csvCell(v: unknown): string {
  const s = String(v ?? "");
  return `"${s.replace(/"/g, "\"\"")}"`;
}

function nowDateStampForFile(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}_${pad(d.getHours())}${pad(d.getMinutes())}`;
}

function buildCompletedTicketsCsv(rows: MaintenanceTicket[]): string {
  const headers = [
    "工单ID",
    "工单类型",
    "状态",
    "提报人",
    "提报人部门",
    "楼层",
    "座位号",
    "故障描述",
    "处理结果",
    "评分",
    "评价备注",
    "提交时间(北京)",
    "期望维修时间(北京)",
    "处理时间(北京)",
    "评价时间(北京)",
    "结案耗时(分钟)",
    "结案耗时(文本)"
  ];
  const lines = rows.map((t) => {
    const mins = closedTicketResolutionMinutes(t);
    return [
      t.id,
      channelLabel(t),
      statusLabel(t),
      t.applicant_name || "",
      t.applicant_department || "",
      t.floor || "",
      t.seat_number || "",
      t.fault_description || "",
      t.handler_result || "",
      t.rating ?? "",
      t.rating_comment || "",
      formatDateTimeAsiaShanghai(t.created_at),
      formatDateTimeAsiaShanghai(t.expected_repair_at),
      t.handled_at ? formatDateTimeAsiaShanghai(t.handled_at) : "",
      t.rated_at ? formatDateTimeAsiaShanghai(t.rated_at) : "",
      mins ?? "",
      mins == null ? "" : formatResolutionDurationFromMinutes(mins)
    ]
      .map(csvCell)
      .join(",");
  });
  return `\uFEFF${headers.map(csvCell).join(",")}\n${lines.join("\n")}`;
}

async function downloadCsvToUserPath(content: string, fileName: string): Promise<void> {
  const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
  const anyWindow = window as any;
  if (typeof anyWindow.showSaveFilePicker === "function") {
    const handle = await anyWindow.showSaveFilePicker({
      suggestedName: fileName,
      types: [{ description: "CSV 文件", accept: { "text/csv": [".csv"] } }]
    });
    const writable = await handle.createWritable();
    await writable.write(blob);
    await writable.close();
    return;
  }
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(url);
}

async function exportCompletedTickets(rows: MaintenanceTicket[], modeLabel: string): Promise<void> {
  if (!rows.length) {
    showToast("暂无可导出工单", "请先调整条件或刷新数据", "warning");
    return;
  }
  const fileName = `maintenance_completed_${modeLabel}_${nowDateStampForFile()}.csv`;
  const csv = buildCompletedTicketsCsv(rows);
  await downloadCsvToUserPath(csv, fileName);
}

async function exportCompletedAll() {
  exportingAll.value = true;
  try {
    await exportCompletedTickets(completeBase.value, "all");
    showToast("导出成功", "已导出所有已完成工单详情");
  } catch (e: unknown) {
    const msg = e instanceof Error ? e.message : String(e || "");
    showToast("导出失败", msg || "请稍后重试", "error");
  } finally {
    exportingAll.value = false;
  }
}

async function exportCompletedFiltered() {
  exportingFiltered.value = true;
  try {
    await exportCompletedTickets(displayedTickets.value, "filtered");
    showToast("导出成功", "已导出筛选后的已完成工单详情");
  } catch (e: unknown) {
    const msg = e instanceof Error ? e.message : String(e || "");
    showToast("导出失败", msg || "请稍后重试", "error");
  } finally {
    exportingFiltered.value = false;
  }
}

function statusLabel(t: MaintenanceTicket) {
  if (t.status === "open") return "待处理";
  if (t.status === "awaiting_rating") return "待用户评分";
  if (t.status === "closed") return "已完结";
  return t.status;
}

function statusClass(t: MaintenanceTicket) {
  if (t.status === "open") return "p-open";
  if (t.status === "awaiting_rating") return "p-wait";
  if (t.status === "closed") return "p-done";
  return "";
}

function channelLabel(t: MaintenanceTicket) {
  return t.channel === "daily" ? "日常" : "IT";
}

function channelPillClass(t: MaintenanceTicket) {
  return t.channel === "daily" ? "ch-daily" : "ch-it";
}

function naturalDaysLabel(t: MaintenanceTicket): string {
  const n = beijingInclusiveNaturalDaysSince(t.created_at);
  if (n == null) return "—";
  return `第 ${n} 个自然日`;
}

async function loadOverdueNotifyTarget() {
  overdueNotifyTargetLoading.value = true;
  try {
    const row = await fetchMaintenanceOverdueNotifyTarget();
    overdueNotifyTarget.value = row;
    overdueNotifyTargetEdit.value = row.ding_userid || "";
    overdueNotifyThresholdEdit.value = String(Math.max(1, Math.round((row.threshold_minutes ?? 60) / 60)));
    overdueNotifyPollIntervalEdit.value = String(row.poll_interval_minutes ?? "");
  } catch (e: unknown) {
    showToast("加载推送人失败", formatHttpError(e), "error");
  } finally {
    overdueNotifyTargetLoading.value = false;
  }
}

async function saveOverdueNotifyTarget() {
  const ding = overdueNotifyTargetEdit.value.trim();
  if (!ding) {
    showToast("请输入钉钉 ID", "", "warning");
    return;
  }
  const thresholdHours = Number(overdueNotifyThresholdEdit.value.trim());
  const interval = Number(overdueNotifyPollIntervalEdit.value.trim());
  if (!Number.isInteger(thresholdHours) || thresholdHours < 1) {
    showToast("请输入有效提醒阈值", "请填写大于 0 的整数小时", "warning");
    return;
  }
  if (!Number.isInteger(interval) || interval < 1) {
    showToast("请输入有效巡查间隔", "请填写大于 0 的整数分钟", "warning");
    return;
  }
  overdueNotifyTargetSaving.value = true;
  try {
    const row = await setMaintenanceOverdueNotifyTarget(ding, thresholdHours * 60, interval);
    overdueNotifyTarget.value = row;
    overdueNotifyTargetEdit.value = row.ding_userid || "";
    overdueNotifyThresholdEdit.value = String(Math.max(1, Math.round((row.threshold_minutes ?? 60) / 60)));
    overdueNotifyPollIntervalEdit.value = String(row.poll_interval_minutes ?? "");
    showToast("设置成功", "推送人、巡查间隔与提醒阈值已更新");
  } catch (e: unknown) {
    showToast("设置失败", formatHttpError(e), "error");
  } finally {
    overdueNotifyTargetSaving.value = false;
  }
}

function thresholdHoursDisplay(minutes: number): string {
  const mins = Number(minutes || 0);
  if (!Number.isFinite(mins) || mins <= 0) return "—";
  if (mins % 60 === 0) return `${mins / 60} 小时`;
  return `${mins} 分钟`;
}

async function load() {
  loading.value = true;
  try {
    const [itRows, dailyRows] = await Promise.all([
      maintenanceStore.ensureAllTickets("it"),
      maintenanceStore.ensureAllTickets("daily")
    ]);
    const byId = new Map<number, MaintenanceTicket>();
    for (const row of [...itRows, ...dailyRows]) {
      byId.set(row.id, row);
    }
    merged.value = Array.from(byId.values()).sort((a, b) => b.id - a.id);
  } catch (e: unknown) {
    merged.value = [];
    showToast("加载失败", formatHttpError(e), "error");
  } finally {
    loading.value = false;
  }
}

function refresh() {
  maintenanceStore.invalidateAllTickets();
  void load();
}

onActivated(() => {
  void load();
  void loadOverdueNotifyTarget();
});
</script>

<style scoped>
.stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.intro-card .card-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}

.card {
  background: #fff;
  border-radius: 18px;
  padding: 16px;
  box-shadow: 0 12px 32px rgba(15, 23, 42, 0.06);
}

.card-title {
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.card-sub {
  margin: 6px 0 0;
  font-size: 12px;
  color: #64748b;
  line-height: 1.55;
  max-width: 100%;
}

.text-btn {
  flex-shrink: 0;
  border: none;
  background: none;
  color: #059669;
  font-size: 14px;
  font-weight: 600;
  padding: 4px 0;
  cursor: pointer;
}

.text-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.seg {
  display: flex;
  gap: 8px;
  background: #fff;
  padding: 6px;
  border-radius: 16px;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
}

.seg-btn {
  flex: 1;
  border: none;
  border-radius: 12px;
  padding: 10px;
  font-size: 14px;
  font-weight: 600;
  color: #64748b;
  background: transparent;
}

.seg-btn.on {
  background: linear-gradient(135deg, #059669, #0d9488);
  color: #fff;
}

.muted {
  color: #94a3b8;
  font-size: 14px;
}

.tab-empty {
  margin-top: 8px;
}

.filter-empty {
  padding: 12px 0 4px;
}

.stale-panel {
  margin: 0 0 16px;
  padding: 14px 12px 12px;
  border-radius: 16px;
  background: #fff7ed;
  box-shadow: inset 0 0 0 1px #fed7aa;
}

.stale-head {
  margin-bottom: 10px;
}

.stale-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.stale-title {
  font-size: 15px;
  font-weight: 800;
  color: #9a3412;
}

.stale-count-pill {
  font-size: 13px;
  font-weight: 700;
  color: #fff;
  background: linear-gradient(135deg, #ea580c, #c2410c);
  padding: 4px 10px;
  border-radius: 999px;
}

.stale-sub {
  margin: 8px 0 0;
  font-size: 12px;
  line-height: 1.55;
  color: #7c2d12;
}

.stale-sub strong {
  font-weight: 800;
}

.stale-target-card {
  margin-bottom: 10px;
  padding: 10px 10px 8px;
  border-radius: 12px;
  background: #fff;
  box-shadow: inset 0 0 0 1px #fed7aa;
}

.stale-target-title {
  font-size: 13px;
  font-weight: 700;
  color: #9a3412;
}

.stale-target-loading {
  margin-top: 6px;
  font-size: 12px;
}

.stale-target-meta {
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.5;
  color: #475569;
  display: flex;
  flex-wrap: wrap;
  gap: 2px 6px;
}

.stale-target-meta-soft {
  color: #64748b;
}

.stale-target-edit {
  margin-top: 8px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.stale-target-input {
  flex: 1;
  min-width: 180px;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 8px 10px;
  font-size: 13px;
  box-sizing: border-box;
}

.stale-target-btn {
  border: none;
  border-radius: 10px;
  padding: 8px 12px;
  font-size: 13px;
  font-weight: 600;
  color: #fff;
  background: linear-gradient(135deg, #ea580c, #c2410c);
}

.stale-target-btn:disabled {
  opacity: 0.55;
}

.stale-target-hint {
  margin: 8px 0 0;
  font-size: 11px;
  line-height: 1.5;
  color: #64748b;
}

.stale-empty {
  padding: 8px 0 2px;
  font-size: 13px;
}

.stale-list-scroll {
  max-height: 12.5rem;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior: contain;
  padding-right: 4px;
  margin-right: -2px;
  scrollbar-gutter: stable;
}

.stale-line {
  padding: 10px 0;
  border-top: 1px solid rgba(234, 88, 12, 0.2);
}

.stale-line:first-of-type {
  border-top: none;
  padding-top: 0;
}

.stale-line-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 8px;
}

.stale-nday {
  margin-left: auto;
  font-size: 12px;
  font-weight: 700;
  color: #c2410c;
}

.stale-line-meta {
  margin-top: 4px;
  font-size: 12px;
  color: #64748b;
}

.stale-fault {
  margin-top: 4px;
  font-size: 13px;
  line-height: 1.45;
  color: #334155;
}

.text-clip {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.export-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 2px;
  margin-bottom: 8px;
}

.export-btn {
  border: none;
  border-radius: 14px;
  min-height: 44px;
  padding: 0 14px;
  font-size: 14px;
  font-weight: 600;
}

.secondary-btn.export-btn {
  border: 2px solid #0ea5e9;
  background: transparent;
  color: #0369a1;
}

.primary-btn.export-btn {
  background: linear-gradient(135deg, #059669, #0d9488);
  color: #fff;
}

.export-btn:disabled {
  opacity: 0.55;
}

.ticket-list-scroll {
  max-height: min(75vh, 46rem);
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior: contain;
  padding-right: 6px;
  margin-right: -2px;
  scrollbar-gutter: stable;
}

.ticket {
  padding: 14px 0;
  border-top: 1px solid #f1f5f9;
}

.ticket:first-child {
  border-top: none;
  padding-top: 4px;
}

.ticket-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}

.ticket-id-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.mono {
  font-family: ui-monospace, monospace;
  font-size: 13px;
  font-weight: 600;
  color: #0f172a;
}

.channel-pill {
  font-size: 11px;
  font-weight: 700;
  padding: 3px 8px;
  border-radius: 999px;
}

.channel-pill.ch-it {
  background: #e0f2fe;
  color: #0369a1;
}

.channel-pill.ch-daily {
  background: #fef3c7;
  color: #a16207;
}

.pill {
  font-size: 12px;
  font-weight: 600;
  padding: 4px 10px;
  border-radius: 999px;
  flex-shrink: 0;
}

.p-open {
  background: #fef3c7;
  color: #92400e;
}

.p-wait {
  background: #dbeafe;
  color: #1e40af;
}

.p-done {
  background: #d1fae5;
  color: #065f46;
}

.who {
  margin-top: 6px;
  font-size: 13px;
  font-weight: 600;
  color: #334155;
}

.meta {
  margin-top: 4px;
  font-size: 12px;
  color: #64748b;
}

.meta.mini-line {
  margin-top: 2px;
  font-size: 11px;
  opacity: 0.9;
}

.fault {
  margin-top: 8px;
  font-size: 14px;
  color: #475569;
  line-height: 1.5;
}

.result {
  margin-top: 10px;
  font-size: 13px;
  color: #475569;
}

.stars-line {
  margin-top: 8px;
  font-size: 13px;
  color: #059669;
  font-weight: 600;
}

.rating-comment-line {
  margin-top: 6px;
  font-size: 13px;
  line-height: 1.5;
  color: #475569;
}

.complete-extra {
  margin-top: 2px;
  padding: 0;
  border-radius: 16px;
  background: transparent;
  box-shadow: none;
}

.complete-extra-title {
  font-size: 14px;
  font-weight: 700;
  color: #0f766e;
  margin-bottom: 6px;
}

.complete-extra-hint {
  margin: 0 0 12px;
  font-size: 12px;
  line-height: 1.5;
  color: #64748b;
}

.complete-extra-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 12px;
}

@media (min-width: 520px) {
  .complete-extra-grid {
    grid-template-columns: 1fr 1fr;
  }
}

.extra-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.extra-label {
  font-size: 12px;
  font-weight: 600;
  color: #64748b;
}

.extra-input {
  width: 100%;
  box-sizing: border-box;
  border-radius: 12px;
  border: 1px solid #e2e8f0;
  padding: 10px 12px;
  font-size: 15px;
  background: #fff;
  color: #0f172a;
}

.duration-line {
  color: #0f766e;
  font-weight: 600;
}
</style>
