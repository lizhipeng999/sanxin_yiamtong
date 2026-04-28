import http from "./http";

export type FireEquipmentType = "\u706d\u706b\u5668" | "\u6d88\u9632\u6813";

/** 消火栓台账子项（与后端 component_key 一致） */
export const HYDRANT_COMPONENT_KEYS = [
  "\u8f6f\u7ba1\u76d8",
  "\u6c34\u7ba1",
  "\u706d\u706b\u56681",
  "\u706d\u706b\u56682",
  "\u706d\u706b\u56683"
] as const;
export type HydrantComponentKey = (typeof HYDRANT_COMPONENT_KEYS)[number];

/** 该子项质保到期可不填 */
export const HYDRANT_OPTIONAL_WARRANTY_KEY: HydrantComponentKey = "\u8f6f\u7ba1\u76d8";

export function isHydrantWarrantyOptional(componentKey: string): boolean {
  const k = componentKey.trim();
  return k === HYDRANT_OPTIONAL_WARRANTY_KEY || k === "\u8f6f\u7ba1";
}

export function isHydrantMarkerName(markerName: string): boolean {
  return /firehydrant/i.test(markerName.replace(/[\s_-]+/g, ""));
}

export interface FireEquipmentItem {
  id: number;
  name: string;
  equipment_type: FireEquipmentType;
  marker_name: string;
  component_key: string;
  location: string;
  production_date: string;
  warranty_until: string | null;
  created_at: string;
  updated_at: string;
}

function normalizeEquipmentType(raw: string): FireEquipmentType {
  const t = String(raw || "").trim();
  if (t === "\u706d\u706b\u5668") return "\u706d\u706b\u5668";
  // 兼容历史乱码数据：消防᪝（U+1A9D）=> 消防栓（U+6813）
  if (t === "\u6d88\u9632\u1a9d") return "\u6d88\u9632\u6813";
  return "\u6d88\u9632\u6813";
}

export interface FireEquipmentPayload {
  name: string;
  equipment_type: FireEquipmentType;
  marker_name: string;
  /** 灭火器固定 ""；消火栓为子项 key */
  component_key: string;
  location: string;
  production_date: string;
  warranty_until: string | null;
}

export async function fetchFireEquipments(markerNames?: string[]): Promise<FireEquipmentItem[]> {
  const { data } = await http.get<{ success: boolean; message: string; data: FireEquipmentItem[] }>("/v1/fire-equipments", {
    params: markerNames?.length ? { marker_names: markerNames } : undefined
  });
  return (data.data || []).map((row) => ({
    ...row,
    equipment_type: normalizeEquipmentType(row.equipment_type)
  }));
}

export async function createFireEquipment(payload: FireEquipmentPayload): Promise<FireEquipmentItem> {
  const { data } = await http.post<{ success: boolean; message: string; data: FireEquipmentItem }>("/v1/fire-equipments", payload);
  return {
    ...data.data,
    equipment_type: normalizeEquipmentType(data.data.equipment_type)
  };
}

export async function updateFireEquipment(id: number, payload: FireEquipmentPayload): Promise<FireEquipmentItem> {
  const { data } = await http.put<{ success: boolean; message: string; data: FireEquipmentItem }>(
    `/v1/fire-equipments/${id}`,
    payload
  );
  return {
    ...data.data,
    equipment_type: normalizeEquipmentType(data.data.equipment_type)
  };
}

export async function deleteFireEquipment(id: number): Promise<void> {
  await http.delete(`/v1/fire-equipments/${id}`);
}

/** 删除某 marker 下全部台账（消火栓多子项一次清空） */
export async function deleteFireEquipmentsByMarker(markerName: string): Promise<void> {
  await http.delete(`/v1/fire-equipments/by-marker/${encodeURIComponent(markerName)}`);
}
