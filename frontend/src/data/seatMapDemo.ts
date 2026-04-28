export type SeatMapPointType = "desk" | "device" | "area";
export type SeatMapPointStatus =
  | "normal"
  | "warning"
  | "repair"
  | "empty"
  | "pending_repair"
  | "pending_daily_repair"
  | "pending_mixed_repair";

export interface SeatMapAction {
  id: string;
  label: string;
  kind: "route" | "toast";
  value: string;
  emphasis?: boolean;
}

export interface SeatMapPoint {
  id: string;
  markerName?: string;
  type: SeatMapPointType;
  status: SeatMapPointStatus;
  name: string;
  subtitle: string;
  description: string;
  x: number;
  z: number;
  width: number;
  depth: number;
  height?: number;
  owner?: string;
  extraInfo?: Array<{ label: string; value: string }>;
  actions: SeatMapAction[];
  /** ?????????????????????????????????????? */
  fireLedger?: { kind: "extinguisher" | "hydrant"; markerName: string };
}

export interface SeatMapZone {
  id: string;
  name: string;
  x: number;
  z: number;
  width: number;
  depth: number;
}

export interface SeatMapRoom {
  id: string;
  markerName?: string;
  name: string;
  type: "meeting" | "wc" | "supply" | "office" | "service";
  x: number;
  z: number;
  width: number;
  depth: number;
  height?: number;
  doorSide?: "north" | "south" | "east" | "west";
  doorSize?: number;
}

export interface SeatMapOutlinePoint {
  x: number;
  z: number;
}

export interface SeatMapSceneBinding {
  floorMarker: string;
  glbAssetName?: string;
}

export interface SeatMapFloor {
  id: string;
  name: string;
  accent: string;
  subtitle: string;
  zones: SeatMapZone[];
  rooms: SeatMapRoom[];
  outline?: SeatMapOutlinePoint[];
  sceneBinding?: SeatMapSceneBinding;
  points: SeatMapPoint[];
}

function desk(id: string, markerName: string, x: number, z: number): SeatMapPoint {
  return {
    id,
    markerName,
    type: "desk",
    status: "normal",
    name: `${id} \u5de5\u4f4d`,
    subtitle: "",
    description: "",
    x,
    z,
    width: 1.05,
    depth: 0.78,
    height: 0.38,
    actions: []
  };
}

export const seatMapDemoFloors: SeatMapFloor[] = [
  {
    id: "f10",
    name: "10F",
    accent: "\u8fc7\u6e21\u573a\u666f",
    subtitle: "10F \u6a21\u578b\u5df2\u5207\u6362\u4e3a 10F_8",
    sceneBinding: {
      floorMarker: "F10_ROOT",
      glbAssetName: "10F_8"
    },
    zones: [
      { id: "10f-core", name: "\u4e2d\u592e\u5de5\u4f4d\u5c9b", x: 0, z: 0, width: 10, depth: 6 }
    ],
    outline: [
      { x: -11, z: -6 },
      { x: 11, z: -6 },
      { x: 11, z: 6 },
      { x: -11, z: 6 }
    ],
    rooms: [
      { id: "10f-meeting-main", markerName: "room_10f_meeting_main", name: "1\u53f7\u4f1a\u8bae\u5ba4", type: "meeting", x: -7.8, z: 0.1, width: 3.8, depth: 4.2 },
      { id: "10f-east-2", markerName: "room_10f_east_2", name: "2\u53f7\u4f1a\u8bae\u5ba4", type: "meeting", x: 8, z: 0.6, width: 2.2, depth: 2.3 },
      { id: "10f-east-3", markerName: "room_10f_east_3", name: "3\u53f7\u4f1a\u8bae\u5ba4", type: "meeting", x: 8, z: 3.4, width: 2.2, depth: 2.1 }
    ],
    points: [
      desk("desk-a01", "10F-SEAT-A01", -1.5, -1),
      desk("desk-a02", "10F-SEAT-A02", 0, -1),
      desk("desk-a03", "10F-SEAT-A03", 1.5, -1)
    ]
  },
  {
    id: "f11",
    name: "11F",
    accent: "\u8fc7\u6e21\u573a\u666f",
    subtitle: "11F \u6a21\u578b\u5df2\u5207\u6362\u4e3a 11F_9",
    sceneBinding: {
      floorMarker: "F11_ROOT",
      glbAssetName: "11F_9"
    },
    zones: [
      { id: "11f-core", name: "\u5f00\u653e\u5de5\u4f4d\u5c9b", x: 0, z: 0, width: 10, depth: 6 }
    ],
    outline: [
      { x: -11, z: -6 },
      { x: 11, z: -6 },
      { x: 11, z: 6 },
      { x: -11, z: 6 }
    ],
    rooms: [
      { id: "11f-workshop", markerName: "room_11f_workshop", name: "\u4f1a\u8bae\u5ba4", type: "meeting", x: -3.7, z: -2, width: 4, depth: 2.3 }
    ],
    points: [
      desk("desk-b01", "11F-SEAT-B01", -1.5, -1),
      desk("desk-b02", "11F-SEAT-B02", 0, -1),
      desk("desk-b03", "11F-SEAT-B03", 1.5, -1)
    ]
  }
];
