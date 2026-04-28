import http from "./http";

/** 与后端 maintenance_tickets.channel 一致 */
export type MaintenanceChannel = "it" | "daily";

export interface MaintenanceTicket {
  id: number;
  applicant_user_id: number;
  applicant_name: string;
  applicant_department: string | null;
  floor: string;
  seat_number: string;
  seat_slot_key?: string | null;
  channel?: MaintenanceChannel | string;
  fault_description: string;
  expected_repair_at: string;
  status: string;
  handler_result: string | null;
  handled_by_user_id: number | null;
  handled_at: string | null;
  rating: number | null;
  rated_at: string | null;
  /** 用户评价备注（选填） */
  rating_comment?: string | null;
  created_at: string;
  updated_at: string | null;
}

export interface MaintenanceTicketCreatePayload {
  floor: string;
  seat_number: string;
  fault_description: string;
  expected_repair_at: string;
  /** 与电子卡位图工位一致时传入，用于地图「待维修」展示 */
  seat_slot_key?: string | null;
  channel?: MaintenanceChannel;
}

export interface MaintenanceSeatOverlayItem {
  seat_slot_key: string;
  status: string;
  /** 该工位是否存在未结案的 IT / 日常维修工单（用于卡位图颜色与文案） */
  has_it?: boolean;
  has_daily?: boolean;
}

export interface MaintenanceNotifyRecipient {
  ding_userid: string;
  name: string | null;
  department_name: string | null;
  position: string | null;
  source: string;
}

/** 检索接口返回（无 source 字段，与领用通知 lookup 一致） */
export interface MaintenanceNotifyLookup {
  ding_userid: string;
  name: string | null;
  department_name: string | null;
  position: string | null;
}

export interface MaintenanceOverdueNotifyTarget {
  ding_userid: string;
  name: string | null;
  department_name: string | null;
  position: string | null;
  threshold_minutes: number;
  poll_interval_minutes: number;
  source: string;
}

export async function createMaintenanceTicket(payload: MaintenanceTicketCreatePayload): Promise<MaintenanceTicket> {
  const { data } = await http.post<{ data: MaintenanceTicket }>("/v1/maintenance/tickets", payload);
  return data.data;
}

export async function fetchMyMaintenanceTickets(
  channel: MaintenanceChannel = "it"
): Promise<MaintenanceTicket[]> {
  const { data } = await http.get<{ data: MaintenanceTicket[] }>("/v1/maintenance/tickets/mine", {
    params: { channel }
  });
  return data.data || [];
}

export async function fetchMaintenanceSeatOverlay(): Promise<MaintenanceSeatOverlayItem[]> {
  const { data } = await http.get<{ data: MaintenanceSeatOverlayItem[] }>("/v1/maintenance/tickets/seat-overlay");
  return data.data || [];
}

export async function fetchAllMaintenanceTickets(
  channel: MaintenanceChannel = "it"
): Promise<MaintenanceTicket[]> {
  const { data } = await http.get<{ data: MaintenanceTicket[] }>("/v1/maintenance/tickets/all", {
    params: { channel }
  });
  return data.data || [];
}

export async function completeMaintenanceTicket(
  ticketId: number,
  handlerResult: string
): Promise<MaintenanceTicket> {
  const { data } = await http.patch<{ data: MaintenanceTicket }>(
    `/v1/maintenance/tickets/${ticketId}/complete`,
    { handler_result: handlerResult }
  );
  return data.data;
}

export async function rateMaintenanceTicket(
  ticketId: number,
  rating: number,
  ratingComment?: string | null
): Promise<MaintenanceTicket> {
  const body: { rating: number; rating_comment?: string } = { rating };
  const c = ratingComment?.trim();
  if (c) body.rating_comment = c;
  const { data } = await http.patch<{ data: MaintenanceTicket }>(`/v1/maintenance/tickets/${ticketId}/rate`, body);
  return data.data;
}

export async function lookupMaintenanceNotifyRecipient(dingUserid: string): Promise<MaintenanceNotifyLookup> {
  const { data } = await http.get<{ data: MaintenanceNotifyLookup }>(
    "/v1/maintenance/notify-recipients/lookup",
    { params: { ding_userid: dingUserid.trim() } }
  );
  return data.data;
}

export async function fetchMaintenanceNotifyRecipients(
  channel: MaintenanceChannel = "it"
): Promise<MaintenanceNotifyRecipient[]> {
  const { data } = await http.get<{ data: MaintenanceNotifyRecipient[] }>("/v1/maintenance/notify-recipients", {
    params: { channel }
  });
  return data.data || [];
}

export async function addMaintenanceNotifyRecipients(dingUserids: string[]): Promise<number> {
  const { data } = await http.post<{ data: { added: number } }>("/v1/maintenance/notify-recipients", {
    ding_userids: dingUserids
  });
  return data.data?.added ?? 0;
}

export async function deleteMaintenanceNotifyRecipient(dingUserid: string): Promise<void> {
  await http.delete(`/v1/maintenance/notify-recipients/${encodeURIComponent(dingUserid)}`);
}

export async function fetchMaintenanceOverdueNotifyTarget(): Promise<MaintenanceOverdueNotifyTarget> {
  const { data } = await http.get<{ data: MaintenanceOverdueNotifyTarget }>("/v1/maintenance/overdue-notify-target");
  return data.data;
}

export async function setMaintenanceOverdueNotifyTarget(
  dingUserid: string,
  thresholdMinutes: number,
  pollIntervalMinutes: number
): Promise<MaintenanceOverdueNotifyTarget> {
  const { data } = await http.put<{ data: MaintenanceOverdueNotifyTarget }>("/v1/maintenance/overdue-notify-target", {
    ding_userid: dingUserid.trim(),
    threshold_minutes: thresholdMinutes,
    poll_interval_minutes: pollIntervalMinutes
  });
  return data.data;
}
