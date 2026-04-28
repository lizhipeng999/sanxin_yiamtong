import type { MaintenanceTicket } from "../api/maintenance";

export type MaintenanceTicketTimeField = "created" | "expected" | "handled";

export type AppliedMaintenanceTicketSearch = {
  fault: string;
  result: string;
  timeField: MaintenanceTicketTimeField;
  timeStart: string;
  timeEnd: string;
  /** 以下为已完成工单可选补充条件；未传或为空时不生效 */
  channel?: "" | "it" | "daily";
  ratingMin?: number | null;
  ratingMax?: number | null;
  durationMinMinutes?: number | null;
  durationMaxMinutes?: number | null;
};

function beijingLocalInputToMs(localDatetime: string): number | null {
  const t = localDatetime.trim();
  if (!t) return null;
  const m = t.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/);
  if (!m) return null;
  const y = Number(m[1]);
  const mo = Number(m[2]);
  const d = Number(m[3]);
  const h = Number(m[4]);
  const min = Number(m[5]);
  const sec = m[6] != null ? Number(m[6]) : 0;
  return Date.UTC(y, mo - 1, d, h - 8, min, sec);
}

function parseTicketIsoMs(value: string | null | undefined): number | null {
  if (!value?.trim()) return null;
  const v = value.trim();
  const isoLike = v.includes(" ") ? v.replace(" ", "T") : v;
  let d: Date;
  if (/[zZ]|[+-]\d{2}:?\d{2}$/.test(isoLike)) {
    d = new Date(isoLike);
  } else if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(isoLike)) {
    d = new Date(`${isoLike}Z`);
  } else {
    d = new Date(v);
  }
  return Number.isNaN(d.getTime()) ? null : d.getTime();
}

function ticketTimeMsForField(t: MaintenanceTicket, field: MaintenanceTicketTimeField): number | null {
  const raw = field === "created" ? t.created_at : field === "expected" ? t.expected_repair_at : t.handled_at;
  return parseTicketIsoMs(raw);
}

/** 按「已应用」的查询条件过滤工单列表（条件为空则不过滤该项） */
export function filterMaintenanceTicketsBySearch(
  tickets: MaintenanceTicket[],
  applied: AppliedMaintenanceTicketSearch
): MaintenanceTicket[] {
  const faultKw = applied.fault.trim().toLowerCase();
  const resultKw = applied.result.trim().toLowerCase();
  const startMs = beijingLocalInputToMs(applied.timeStart);
  const endMs = beijingLocalInputToMs(applied.timeEnd);
  const useTime = startMs != null || endMs != null;
  const field = applied.timeField;
  const channel = applied.channel ?? "";
  const ratingMin = applied.ratingMin ?? null;
  const ratingMax = applied.ratingMax ?? null;
  const durationMinMinutes = applied.durationMinMinutes ?? null;
  const durationMaxMinutes = applied.durationMaxMinutes ?? null;

  return tickets.filter((t) => {
    if (faultKw && !t.fault_description.toLowerCase().includes(faultKw)) {
      return false;
    }
    if (resultKw && !(t.handler_result ?? "").toLowerCase().includes(resultKw)) {
      return false;
    }
    if (useTime) {
      const ms = ticketTimeMsForField(t, field);
      if (ms == null) {
        return false;
      }
      if (startMs != null && ms < startMs) {
        return false;
      }
      if (endMs != null && ms > endMs) {
        return false;
      }
    }
    if (channel === "it" && t.channel === "daily") return false;
    if (channel === "daily" && t.channel !== "daily") return false;

    if (ratingMin != null || ratingMax != null) {
      const r = t.rating;
      if (ratingMin != null && (r == null || r < ratingMin)) return false;
      if (ratingMax != null && (r == null || r > ratingMax)) return false;
    }

    const useDur = durationMinMinutes != null || durationMaxMinutes != null;
    if (useDur) {
      const mins = closedTicketResolutionMinutes(t);
      if (mins == null) return false;
      if (durationMinMinutes != null && mins < durationMinMinutes) return false;
      if (durationMaxMinutes != null && mins > durationMaxMinutes) return false;
    }
    return true;
  });
}

/** 已结案工单：从提交到评价结案所经历的分钟数（含首尾分钟，向下取整） */
export function closedTicketResolutionMinutes(t: MaintenanceTicket): number | null {
  if (t.status !== "closed") return null;
  const startMs = parseTicketIsoMs(t.created_at);
  const endMs = parseTicketIsoMs(t.rated_at);
  if (startMs == null || endMs == null) return null;
  const diff = Math.floor((endMs - startMs) / 60_000);
  if (!Number.isFinite(diff) || diff < 0) return null;
  return diff;
}

/**
 * 将总分钟数格式化为「X天Y小时Z分钟」（有上级单位时显式写出 0，保证精确到分钟）。
 */
export function formatResolutionDurationFromMinutes(totalMinutes: number): string {
  if (!Number.isFinite(totalMinutes) || totalMinutes < 0) return "—";
  const tm = Math.floor(totalMinutes);
  if (tm === 0) return "0分钟";
  const d = Math.floor(tm / 1440);
  const h = Math.floor((tm % 1440) / 60);
  const m = tm % 60;
  if (d > 0) {
    return `${d}天${h}小时${m}分钟`;
  }
  if (h > 0) {
    return `${h}小时${m}分钟`;
  }
  return `${m}分钟`;
}

