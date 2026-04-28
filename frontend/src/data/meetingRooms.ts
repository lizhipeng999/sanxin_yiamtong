/**
 * 会议室与电子工位图 seatMapDemo 中会议类房间一一对应：
 * 10F：1号会议室、2号会议室、3号会议室；11F：会议室。
 * room_id 与后端 meeting_room_bookings.room_id 一致。
 */
export interface MeetingRoomOption {
  id: number;
  floorLabel: "10F" | "11F";
  /** 与 seatMapDemo floors[].rooms[].name 一致 */
  shortName: string;
  /** 下拉与列表展示 */
  fullLabel: string;
  seatMapRoomId: string;
  markerName: string;
}

export const MEETING_ROOM_OPTIONS: MeetingRoomOption[] = [
  {
    id: 1,
    floorLabel: "11F",
    shortName: "会议室",
    fullLabel: "11F · 会议室",
    seatMapRoomId: "11f-workshop",
    markerName: "room_11f_workshop"
  },
  {
    id: 2,
    floorLabel: "10F",
    shortName: "1号会议室",
    fullLabel: "10F · 1号会议室",
    seatMapRoomId: "10f-meeting-main",
    markerName: "room_10f_meeting_main"
  },
  {
    id: 3,
    floorLabel: "10F",
    shortName: "2号会议室",
    fullLabel: "10F · 2号会议室",
    seatMapRoomId: "10f-east-2",
    markerName: "room_10f_east_2"
  },
  {
    id: 4,
    floorLabel: "10F",
    shortName: "3号会议室",
    fullLabel: "10F · 3号会议室",
    seatMapRoomId: "10f-east-3",
    markerName: "room_10f_east_3"
  }
];

export function meetingRoomLabelById(id: number): string {
  return MEETING_ROOM_OPTIONS.find((r) => r.id === id)?.fullLabel ?? `会议室 #${id}`;
}

/** 与 seatMapDemo 中 rooms[].id 一致 */
export function meetingRoomIdBySeatMapRoomId(seatMapRoomId: string): number | null {
  const opt = MEETING_ROOM_OPTIONS.find((r) => r.seatMapRoomId === seatMapRoomId);
  return opt?.id ?? null;
}

/** 与功能区标签 `data-marker-name` 一致，用于首页高亮当前查看的会议室点位 */
export function meetingGlbMarkerNameByRoomId(roomId: number): string | null {
  const opt = MEETING_ROOM_OPTIONS.find((r) => r.id === roomId);
  if (!opt) {
    return null;
  }
  for (const [glbName, meta] of Object.entries(MEETING_ZONE_GLB_MARKER_MAP)) {
    if (meta.seatMapRoomId === opt.seatMapRoomId) {
      return glbName;
    }
  }
  return null;
}

/**
 * 3D 模型「功能区」标签的 data-marker-name 与可预约会议室对应，
 * 用于点击标签打开当日占用甘特图（与 zoneNameMap 键一致）。
 */
export const MEETING_ZONE_GLB_MARKER_MAP: Record<string, { seatMapRoomId: string; label: string }> = {
  "11F-Meeting_Room": { seatMapRoomId: "11f-workshop", label: "会议室" },
  "F10-Meeting_Room_1": { seatMapRoomId: "10f-meeting-main", label: "1号会议室" },
  "F10-Meeting_Room_2": { seatMapRoomId: "10f-east-2", label: "2号会议室" },
  "F10-Meeting_Room_3": { seatMapRoomId: "10f-east-3", label: "3号会议室" }
};
