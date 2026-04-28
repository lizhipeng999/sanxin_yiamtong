import http from "./http";

export type MeetingBookingStatus = "active" | "cancelled";

export interface MeetingRoomBooking {
  id: number;
  room_id: number;
  room_name: string;
  user_id: number | null;
  borrower_name: string | null;
  department_id: string | null;
  department_name: string | null;
  start_at: string;
  end_at: string;
  submitted_at: string;
  status: MeetingBookingStatus;
  cancelled_at: string | null;
}

export interface MeetingDayScheduleItem {
  id: number;
  borrower_name: string | null;
  department_name: string | null;
  start_at: string;
  end_at: string;
  status: MeetingBookingStatus;
  submitted_at: string;
}

export async function createMeetingRoomBooking(payload: {
  room_id: number;
  start_at: string;
  end_at: string;
}): Promise<MeetingRoomBooking> {
  const { data } = await http.post("/v1/meeting-room-bookings", payload);
  return data.data;
}

export async function queryMeetingRoomBookings(params?: {
  department_name?: string;
  borrower_name?: string;
  submitted_from?: string;
  submitted_to?: string;
  booking_from?: string;
  booking_to?: string;
  room_id?: number;
  include_cancelled?: boolean;
  limit?: number;
}): Promise<MeetingRoomBooking[]> {
  const { data } = await http.get("/v1/meeting-room-bookings/query", { params: params || {} });
  return data.data || [];
}

export async function fetchMeetingDaySchedule(params: {
  day: string;
  room_id: number;
  include_cancelled?: boolean;
}): Promise<MeetingDayScheduleItem[]> {
  const { data } = await http.get("/v1/meeting-room-bookings/day-schedule", { params });
  return data.data || [];
}

export async function cancelMeetingRoomBooking(bookingId: number): Promise<MeetingRoomBooking> {
  const { data } = await http.post(`/v1/meeting-room-bookings/${bookingId}/cancel`);
  return data.data;
}
