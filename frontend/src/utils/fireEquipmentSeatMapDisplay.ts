import type { SeatMapPoint } from "../data/seatMapDemo";
import {
  HYDRANT_COMPONENT_KEYS,
  isHydrantMarkerName,
  isHydrantWarrantyOptional,
  type FireEquipmentItem
} from "../api/fireEquipment";

/**
 * 与 SeatMapHero 消防抽屉展示一致；保存台账后可用最新 rows 刷新 selectedPoint。
 */
export function computeFireSeatMapDisplayFromRows(
  markerName: string,
  rows: FireEquipmentItem[],
  options?: { extinguisherLabelFallback?: string }
): Pick<SeatMapPoint, "name" | "subtitle" | "description" | "extraInfo" | "fireLedger"> {
  if (isHydrantMarkerName(markerName)) {
    const byCk = new Map(rows.map((r) => [r.component_key || "", r]));
    const extraInfo = HYDRANT_COMPONENT_KEYS.map((k) => {
      const r = byCk.get(k);
      const baseOk = Boolean(r?.location?.trim() && r.production_date);
      const warrantyOk = isHydrantWarrantyOptional(k) ? true : Boolean(r?.warranty_until);
      const filled = baseOk && warrantyOk;
      const warrantyText =
        isHydrantWarrantyOptional(k) && !r?.warranty_until ? "\u672a\u586b\u5199" : r?.warranty_until || "\u672a\u5f55\u5165";
      const value = filled
        ? `\u4f4d\u7f6e\uff1a${r!.location} \uff5c \u751f\u4ea7\uff1a${r!.production_date} \uff5c \u8d28\u4fdd\uff1a${warrantyText}`
        : "\u672a\u5f55\u5165";
      return { label: k, value };
    });
    extraInfo.push({ label: "marker_name", value: markerName });
    return {
      name: markerName,
      subtitle: "\u6d88\u9632\u6813",
      description: `\u7c7b\u578b\uff1a\u6d88\u9632\u6813\uff08\u8f6f\u7ba1\u76d8\u3001\u6c34\u7ba1\u3001\u706d\u706b\u56681\u3001\u706d\u706b\u56682\u3001\u706d\u706b\u56683\uff09\u3002\u6a21\u578b\u70b9\u4f4d\uff1a${markerName}\u3002`,
      extraInfo,
      fireLedger: { kind: "hydrant", markerName }
    };
  }
  const ledger = rows.find((r) => !r.component_key) ?? rows[0];
  const objName = ledger?.name || markerName;
  const location = ledger?.location || "\u672a\u5f55\u5165";
  const productionDate = ledger?.production_date || "\u672a\u5f55\u5165";
  const warrantyUntil = ledger?.warranty_until ?? "\u672a\u5f55\u5165";
  const fireTypeLabel = ledger?.equipment_type || options?.extinguisherLabelFallback || "\u706d\u706b\u5668";
  return {
    name: objName,
    subtitle: fireTypeLabel,
    description: `\u7c7b\u578b\uff1a${fireTypeLabel}\u3002\u6a21\u578b\u70b9\u4f4d\uff1a${markerName}\u3002`,
    extraInfo: [
      { label: "\u4f4d\u7f6e\u4fe1\u606f", value: location },
      { label: "\u751f\u4ea7\u65e5\u671f", value: productionDate },
      { label: "\u8d28\u4fdd\u5230\u671f", value: warrantyUntil },
      { label: "marker_name", value: markerName }
    ],
    fireLedger: { kind: "extinguisher", markerName }
  };
}
