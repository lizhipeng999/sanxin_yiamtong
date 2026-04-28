import http from "./http";

export interface SystemMessage {
  id: number;
  title: string;
  content: string;
  message_type: string;
  related_type?: string | null;
  related_id?: number | null;
  warning_record_id?: number | null;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export async function fetchMyMessages(): Promise<SystemMessage[]> {
  const { data } = await http.get("/v1/messages/me");
  return data.data || [];
}

export async function markMessageRead(messageId: number): Promise<SystemMessage> {
  const { data } = await http.post(`/v1/messages/${messageId}/read`);
  return data.data;
}
