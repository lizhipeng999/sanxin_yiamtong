export function formatMoney(value?: number | null): string {
  const amount = Number(value ?? 0);
  return amount.toFixed(2);
}

export function formatDateTime(value?: string | null): string {
  if (!value) {
    return "-";
  }
  // 兼容 2026-03-31T13:58:00+08:00，避免把时区截进切片里
  const core = value.match(/^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}(?::\d{2})?)/);
  if (core) {
    return `${core[1]} ${core[2]}`;
  }
  return value.replace("T", " ").replace(/[Zz]$|([+-])(\d{2}):?(\d{2})$/, "").trim().slice(0, 19);
}

export function monthLabel(value?: string | null): string {
  if (!value) {
    return "";
  }
  const [year, month] = value.split("-");
  return `${year}年${month}月`;
}

export function nowLocalInputValue(): string {
  const date = new Date();
  const offset = date.getTimezoneOffset();
  return new Date(date.getTime() - offset * 60000).toISOString().slice(0, 16);
}

/**
 * 将后端返回的 ISO / SQLite 时间统一按「北京时间」展示。
 * 无 Z / 无偏移的串按 UTC naive 解析（与后端 maintenance 底库存储一致）。
 */
export function formatDateTimeAsiaShanghai(value?: string | null): string {
  if (!value) return "-";
  const raw = value.trim();
  const isoLike = raw.includes(" ") ? raw.replace(" ", "T") : raw;
  let d: Date;
  if (/[zZ]|[+-]\d{2}:?\d{2}$/.test(isoLike)) {
    d = new Date(isoLike);
  } else if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(isoLike)) {
    d = new Date(`${isoLike}Z`);
  } else {
    d = new Date(raw);
  }
  if (Number.isNaN(d.getTime())) return formatDateTime(value);

  const parts = new Intl.DateTimeFormat("en", {
    timeZone: "Asia/Shanghai",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false
  }).formatToParts(d);
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? "";
  const pad = (x: string, n = 2) => x.padStart(n, "0");
  return `${get("year")}-${pad(get("month"))}-${pad(get("day"))} ${pad(get("hour"))}:${pad(get("minute"))}:${pad(get("second"))}`;
}

/** datetime-local 默认值：当前北京时间（与时区无关） */
export function nowBeijingInputValue(): string {
  const parts = new Intl.DateTimeFormat("en", {
    timeZone: "Asia/Shanghai",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false
  }).formatToParts(new Date());
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? "";
  const pad = (x: string) => x.padStart(2, "0");
  return `${get("year")}-${pad(get("month"))}-${pad(get("day"))}T${pad(get("hour"))}:${pad(get("minute"))}`;
}

/**
 * 将时间戳解析为 Date（与 formatDateTimeAsiaShanghai 一致，兼容后端 naive UTC 串）。
 */
function parseTimeValueToDate(value: string): Date | null {
  const raw = value.trim();
  if (!raw) return null;
  const isoLike = raw.includes(" ") ? raw.replace(" ", "T") : raw;
  let d: Date;
  if (/[zZ]|[+-]\d{2}:?\d{2}$/.test(isoLike)) {
    d = new Date(isoLike);
  } else if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(isoLike)) {
    d = new Date(`${isoLike}Z`);
  } else {
    d = new Date(raw);
  }
  return Number.isNaN(d.getTime()) ? null : d;
}

function beijingYmdFromDate(d: Date): { y: number; m: number; day: number } {
  const parts = new Intl.DateTimeFormat("en", {
    timeZone: "Asia/Shanghai",
    year: "numeric",
    month: "2-digit",
    day: "2-digit"
  }).formatToParts(d);
  const g = (t: string) => Number(parts.find((p) => p.type === t)?.value ?? 0);
  return { y: g("year"), m: g("month"), day: g("day") };
}

function beijingDateToEpochDay(ymd: { y: number; m: number; day: number }): number {
  return Math.floor(Date.UTC(ymd.y, ymd.m - 1, ymd.day) / 86_400_000);
}

/**
 * 自提交时刻起、按北京时间的「自然日」计数（含提交日与今日）：同日内为 1 天，每跨 0 点加 1 天。
 * 当返回值 >= 3 时，表示已跨越 3 个自然日（含提交当日）。
 */
export function beijingInclusiveNaturalDaysSince(createdAtIso: string, ref: Date = new Date()): number | null {
  const created = parseTimeValueToDate(createdAtIso);
  if (!created) return null;
  const cYmd = beijingYmdFromDate(created);
  const nYmd = beijingYmdFromDate(ref);
  return beijingDateToEpochDay(nYmd) - beijingDateToEpochDay(cYmd) + 1;
}

/**
 * 将「北京时间墙钟」的 datetime-local 转为 UTC ISO，发给后端。
 * 中国内地无 DST，固定按 UTC+8 换算。
 */
export function beijingWallTimeToUtcIso(localDatetime: string): string {
  const m = localDatetime.trim().match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/);
  if (!m) {
    return new Date(localDatetime).toISOString();
  }
  const y = Number(m[1]);
  const mo = Number(m[2]);
  const d = Number(m[3]);
  const h = Number(m[4]);
  const min = Number(m[5]);
  const s = m[6] != null ? Number(m[6]) : 0;
  return new Date(Date.UTC(y, mo - 1, d, h - 8, min, s)).toISOString();
}

export function formatHttpError(error: unknown): string {
  const e = error as {
    response?: { status?: number; data?: { detail?: unknown; message?: string } };
    message?: string;
  };
  const status = e?.response?.status;
  const d = e?.response?.data?.detail;
  if (status === 404) {
    const raw = typeof d === "string" ? d.trim() : "";
    if (!raw || /^not\s*found$/i.test(raw)) {
      return "接口不存在（404）。常见原因：① 用 npm run dev 打开 http://localhost:5173；② 后端需为当前仓库代码并重启（若 http://127.0.0.1:8001/openapi.json 里搜不到 uniform，说明跑的是旧进程）；③ ngrok 暴露 Vite 时需重启前端以加载最新 vite.config（allowedHosts）。无代理时可设 VITE_API_BASE=http://127.0.0.1:8001/api。";
    }
  }
  if (typeof d === "string" && d.trim()) return d;
  if (Array.isArray(d)) {
    const parts = d.map((x: { msg?: string }) => x?.msg).filter(Boolean);
    if (parts.length) return parts.join("；");
  }
  const m = e?.response?.data?.message;
  if (typeof m === "string" && m.trim()) return m;
  if (e?.message && String(e.message).trim()) return String(e.message);
  return "请求失败";
}

/** axios `responseType: "blob"` 时，4xx 的 JSON 详情在 Blob 里，需异步读出后再展示 */
export async function formatHttpErrorAsync(error: unknown): Promise<string> {
  const base = formatHttpError(error);
  if (base !== "请求失败") return base;
  const e = error as { response?: { data?: unknown } };
  const data = e?.response?.data;
  if (data instanceof Blob && data.size < 65536) {
    try {
      const t = await data.text();
      const j = JSON.parse(t) as { detail?: unknown; message?: string };
      if (typeof j.detail === "string" && j.detail.trim()) return j.detail.trim();
      if (Array.isArray(j.detail)) {
        const parts = j.detail.map((x: { msg?: string }) => x?.msg).filter(Boolean);
        if (parts.length) return parts.join("；");
      }
      if (typeof j.message === "string" && j.message.trim()) return j.message.trim();
    } catch {
      /* ignore */
    }
  }
  return base;
}
