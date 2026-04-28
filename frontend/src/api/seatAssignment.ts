import http from "./http";

export async function fetchSeatAssignments(): Promise<Record<string, string>> {
  const { data } = await http.get<{ success: boolean; message: string; data: Record<string, string> | null }>(
    "/v1/seat-assignments"
  );
  return data.data || {};
}

export async function putSeatAssignment(
  seatSlotKey: string,
  dingUserid: string
): Promise<{ success: boolean; message: string; data: { seat_slot_key: string; ding_userid: string } | null }> {
  const { data } = await http.put<{
    success: boolean;
    message: string;
    data: { seat_slot_key: string; ding_userid: string } | null;
  }>(`/v1/seat-assignments/${encodeURIComponent(seatSlotKey)}`, {
    ding_userid: dingUserid.trim()
  });
  return data;
}

export async function deleteSeatAssignment(
  seatSlotKey: string
): Promise<{ success: boolean; message: string; data: { removed: string } | null }> {
  const { data } = await http.delete<{ success: boolean; message: string; data: { removed: string } | null }>(
    `/v1/seat-assignments/${encodeURIComponent(seatSlotKey)}`
  );
  return data;
}
