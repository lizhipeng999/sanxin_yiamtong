/** 与后端 uniform_service 一致 */

import { formatDateTime } from "./format";

export const UNIFORM_GENDERS = [
  { value: "male", label: "男工衣" },
  { value: "female", label: "女工衣" }
] as const;

export const UNIFORM_STYLES = [
  { value: "short", label: "短袖" },
  { value: "long", label: "长袖" }
] as const;

export function sizesForGender(gender: string): number[] {
  if (gender === "female") {
    return Array.from({ length: 45 - 34 + 1 }, (_, i) => i + 34);
  }
  return Array.from({ length: 48 - 35 + 1 }, (_, i) => i + 35);
}

export function genderLabel(g: string): string {
  return g === "female" ? "女工衣" : "男工衣";
}

export function styleLabel(s: string): string {
  return s === "long" ? "长袖" : "短袖";
}

export type UniformSkuLine = { gender: string; size: number; style: string; quantity: number };

export function formatUniformSkuLine(c: UniformSkuLine): string {
  return `${genderLabel(c.gender)} ${c.size}码 ${styleLabel(c.style)} × ${c.quantity}`;
}

/** Excel / 预览行（后端预览返回的 dict）转明细一行文案 */
export function detailLineFromUniformPreviewRow(row: Record<string, unknown>): string {
  const g = row.gender;
  const st = row.style;
  const sz = Number(row.size);
  const q = Number(row.quantity);
  if (typeof g !== "string" || typeof st !== "string" || !Number.isFinite(sz) || !Number.isFinite(q)) {
    return "（无法解析的明细行）";
  }
  return formatUniformSkuLine({ gender: g, size: sz, style: st, quantity: q });
}

export function detailLineFromInboundPreviewRow(row: Record<string, unknown>): string {
  const dt = row.inbound_date;
  if (typeof dt === "string" && dt.trim()) {
    return `${formatDateTime(dt)} · ${detailLineFromUniformPreviewRow(row)}`;
  }
  return detailLineFromUniformPreviewRow(row);
}
