import type { FireEquipmentItem } from "../api/fireEquipment";

export type FireExpiryAlert = {
  id: string;
  floor: "10F" | "11F";
  marker_name: string;
  equipment_type: "灭火器" | "消防栓";
  item_label: string;
  location: string;
  production_date: string;
  warranty_until: string;
  days_left: number;
};

const ALERT_WINDOW_DAYS = 40;

function parseDate(value?: string | null): Date | null {
  if (!value) return null;
  const d = new Date(`${value}T00:00:00`);
  if (Number.isNaN(d.getTime())) return null;
  return d;
}

function inferFloor(markerName: string): "10F" | "11F" | null {
  if (/^10f-/i.test(markerName)) return "10F";
  if (/^11f-/i.test(markerName)) return "11F";
  return null;
}

function startOfToday(): Date {
  const now = new Date();
  return new Date(now.getFullYear(), now.getMonth(), now.getDate());
}

function daysDiff(start: Date, end: Date): number {
  const MS_PER_DAY = 24 * 60 * 60 * 1000;
  return Math.ceil((end.getTime() - start.getTime()) / MS_PER_DAY);
}

export function buildFireExpiryAlerts(rows: FireEquipmentItem[]): FireExpiryAlert[] {
  const today = startOfToday();
  const out: FireExpiryAlert[] = [];
  for (const row of rows) {
    const floor = inferFloor(row.marker_name || "");
    if (!floor) continue;
    const warranty = parseDate(row.warranty_until);
    if (!warranty) continue;
    const left = daysDiff(today, warranty);
    if (left < 0 || left > ALERT_WINDOW_DAYS) continue;
    const component = (row.component_key || "").trim();
    const itemLabel = row.equipment_type === "消防栓" ? component || "子项" : "整件";
    out.push({
      id: `${row.id}|${row.warranty_until || ""}`,
      floor,
      marker_name: row.marker_name,
      equipment_type: row.equipment_type,
      item_label: itemLabel,
      location: row.location || "未录入",
      production_date: row.production_date || "未录入",
      warranty_until: row.warranty_until || "",
      days_left: left
    });
  }
  return out.sort((a, b) => a.days_left - b.days_left || a.marker_name.localeCompare(b.marker_name, "zh-Hans-CN"));
}

