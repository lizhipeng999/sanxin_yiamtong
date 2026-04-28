import { seatMapDemoFloors } from "../data/seatMapDemo";

/** 楼层：去空格、大写；支持「10楼」「11楼」→ 10F / 11F */
export function normalizeFloorInput(raw: string): string {
  const t = raw.trim().replace(/\s+/g, "");
  if (!t) {
    return "";
  }
  const m = /^(\d+)\s*楼$/i.exec(t);
  if (m) {
    return `${m[1]}F`;
  }
  return t.toUpperCase();
}

/** 座位号：去空格与连字符、大写，与合法表内格式对齐 */
export function normalizeSeatInput(raw: string): string {
  return raw.trim().replace(/-/g, "").replace(/\s+/g, "").toUpperCase();
}

export function canonicalFloorSeatKey(floor: string, seat: string): string {
  return `${normalizeFloorInput(floor)}|${normalizeSeatInput(seat)}`;
}

/**
 * 电子卡位图中允许报修的楼层+座位组合（演示楼层 desk + 工位分配表中的 slot）。
 */
export function buildValidFloorSeatKeySet(assignments: Record<string, string>): Set<string> {
  const out = new Set<string>();
  const add = (floor: string, seat: string) => {
    const f = normalizeFloorInput(floor);
    const s = normalizeSeatInput(seat);
    if (f && s) {
      out.add(`${f}|${s}`);
    }
  };
  for (const floor of seatMapDemoFloors) {
    for (const p of floor.points) {
      if (p.type !== "desk") {
        continue;
      }
      const labels = seatSlotLabelsFromKey(p.id);
      if (labels) {
        add(labels.floor, labels.seat_number);
      }
    }
  }
  for (const slotKey of Object.keys(assignments)) {
    const labels = seatSlotLabelsFromKey(slotKey);
    if (labels) {
      add(labels.floor, labels.seat_number);
    }
  }
  return out;
}

export function isKnownFloorSeat(set: Set<string>, floor: string, seat: string): boolean {
  if (!set.size) {
    return false;
  }
  return set.has(canonicalFloorSeatKey(floor, seat));
}

/** 手填楼层+座位若能对应卡位 slot，则返回 key（优先工位分配表中的 key，用于地图待维修态） */
export function resolveSeatSlotKeyForFloorSeat(
  assignments: Record<string, string>,
  floor: string,
  seat: string
): string | null {
  const target = canonicalFloorSeatKey(floor, seat);
  const assignMatches: string[] = [];
  for (const slotKey of Object.keys(assignments)) {
    const labels = seatSlotLabelsFromKey(slotKey);
    if (labels && canonicalFloorSeatKey(labels.floor, labels.seat_number) === target) {
      assignMatches.push(slotKey);
    }
  }
  if (assignMatches.length === 1) {
    return assignMatches[0] ?? null;
  }
  const demoMatches: string[] = [];
  for (const fl of seatMapDemoFloors) {
    for (const p of fl.points) {
      if (p.type !== "desk") {
        continue;
      }
      const labels = seatSlotLabelsFromKey(p.id);
      if (labels && canonicalFloorSeatKey(labels.floor, labels.seat_number) === target) {
        demoMatches.push(p.id);
      }
    }
  }
  if (assignMatches.length === 0 && demoMatches.length === 1) {
    return demoMatches[0] ?? null;
  }
  return null;
}

export function findSeatSlotKeyForDingUserid(assignments: Record<string, string>, dingUserid: string): string | null {
  const d = dingUserid.trim();
  if (!d) {
    return null;
  }
  for (const [key, val] of Object.entries(assignments)) {
    if (val?.trim() === d) {
      return key;
    }
  }
  return null;
}

function floorShortLabel(floorId: string): string {
  if (floorId === "f10") {
    return "10F";
  }
  if (floorId === "f11") {
    return "11F";
  }
  return floorId.replace(/^f/i, "").toUpperCase() || floorId;
}

/**
 * 将卡位图工位 slot（与 seat-assignments 的 key 一致）转为报修表单展示用楼层、座位号。
 */
export function seatSlotLabelsFromKey(seatSlotKey: string): { floor: string; seat_number: string } | null {
  const k = seatSlotKey.trim();
  if (!k) {
    return null;
  }
  const m10 = /^desk-10f-seat-(.+)$/.exec(k);
  if (m10) {
    return { floor: "10F", seat_number: m10[1].replace(/-/g, "").toUpperCase() };
  }
  const m11 = /^desk-11f-seat-(.+)$/.exec(k);
  if (m11) {
    return { floor: "11F", seat_number: m11[1].replace(/-/g, "").toUpperCase() };
  }
  for (const floor of seatMapDemoFloors) {
    const p = floor.points.find((pt) => pt.type === "desk" && pt.id === k);
    if (p) {
      const seatNum = p.name.replace(/\s*工位$/, "").trim();
      return { floor: floorShortLabel(floor.id), seat_number: seatNum };
    }
  }
  return null;
}
