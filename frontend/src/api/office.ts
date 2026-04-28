import http from "./http";

export interface OfficeItem {
  id: number;
  name: string;
  unit: string;
  model?: string | null;
  price: number;
  accounting_price: number;
  safety_stock: number;
  enabled: boolean;
  note?: string | null;
  created_at: string;
}

export interface OfficeItemPayload {
  name: string;
  unit: string;
  model?: string | null;
  price: number;
  accounting_price: number;
  safety_stock: number;
  enabled?: boolean;
  note?: string | null;
}

export interface OfficePurchaseRecord {
  id: number;
  item_id: number;
  purchaser_user_id?: number | null;
  purchase_date: string;
  quantity: number;
  unit_price: number;
  amount: number;
  note?: string | null;
  created_by_user_id?: number | null;
  created_at: string;
}

export interface OfficePurchasePayload {
  item_id: number;
  purchaser_user_id?: number | null;
  purchase_date: string;
  quantity: number;
  unit_price?: number | null;
  amount?: number | null;
  note?: string | null;
}

export interface OfficePurchaseLineCreate {
  item_id: number;
  quantity: number;
  unit_price?: number | null;
}

export interface OfficePurchaseBatchPayload {
  lines: OfficePurchaseLineCreate[];
  purchase_date: string;
  note?: string | null;
}

export interface OfficePurchaseRecordWithNames {
  id: number;
  item_id: number;
  item_name: string;
  quantity: number;
  unit_price: number;
  amount: number;
  purchase_date: string;
  created_by_name: string | null;
  created_at: string;
}

export interface OfficeIssueRecord {
  id: number;
  item_id: number;
  receiver_user_id?: number | null;
  receiver_department_id?: string | null;
  receiver_department_name?: string | null;
  issue_date: string;
  quantity: number;
  unit_price: number;
  amount: number;
  note?: string | null;
  created_by_user_id?: number | null;
  created_at: string;
}

export interface OfficeIssuePayload {
  item_id: number;
  receiver_user_id?: number | null;
  receiver_department_id?: string | null;
  receiver_department_name?: string | null;
  issue_date: string;
  quantity: number;
  unit_price?: number | null;
  amount?: number | null;
  note?: string | null;
}

export interface OfficeIssueLineCreate {
  item_id: number;
  quantity: number;
  unit_price?: number | null;
}

export interface OfficeIssueBatchPayload {
  lines: OfficeIssueLineCreate[];
  issue_date: string;
  note?: string | null;
}

export interface OfficeIssueRecordWithNames {
  id: number;
  item_id: number;
  item_name: string;
  quantity: number;
  unit_price: number;
  amount: number;
  issue_date: string;
  receiver_department_name?: string | null;
  created_by_name: string | null;
  created_at: string;
}

export interface OfficeCurrentStock {
  item_id: number;
  item_name: string;
  unit: string;
  model?: string | null;
  current_stock: number;
  safety_stock: number;
  needs_restock: boolean;
}

export interface DepartmentMonthlyStat {
  department_id: string;
  department_name?: string | null;
  stat_month: string;
  total_amount: number;
  user_count: number;
  avg_amount: number;
  threshold_amount: number;
  exceeded: boolean;
}

export interface OfficeWarningRecord {
  id: number;
  department_id: string;
  department_name?: string | null;
  stat_month: string;
  warning_type: string;
  total_amount: number;
  user_count: number;
  avg_amount: number;
  threshold_amount: number;
  created_at: string;
}

export async function fetchOfficeItems(): Promise<OfficeItem[]> {
  const { data } = await http.get("/v1/office-items");
  return data.data || [];
}

export async function createOfficeItem(payload: OfficeItemPayload): Promise<OfficeItem> {
  const { data } = await http.post("/v1/office-items", payload);
  return data.data;
}

export async function updateOfficeItem(id: number, payload: Partial<OfficeItemPayload>): Promise<OfficeItem> {
  const { data } = await http.put(`/v1/office-items/${id}`, payload);
  return data.data;
}

export async function deleteOfficeItem(id: number): Promise<void> {
  await http.delete(`/v1/office-items/${id}`);
}

export async function fetchOfficePurchases(): Promise<OfficePurchaseRecord[]> {
  const { data } = await http.get("/v1/office-purchases");
  return data.data || [];
}

export async function createOfficePurchase(payload: OfficePurchasePayload): Promise<OfficePurchaseRecord> {
  const { data } = await http.post("/v1/office-purchases", payload);
  return data.data;
}

export async function createOfficePurchaseBatch(
  payload: OfficePurchaseBatchPayload
): Promise<OfficePurchaseRecord[]> {
  const { data } = await http.post("/v1/office-purchases/batch", payload);
  return data.data || [];
}

export async function fetchPurchaseRecordsQuery(params?: {
  creator_name?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
}): Promise<OfficePurchaseRecordWithNames[]> {
  const { data } = await http.get("/v1/office-purchases/query", { params: params || {} });
  return data.data || [];
}

export interface PurchaseImportPreviewLine {
  item_id: number;
  item_name: string;
  model: string;
  unit: string;
  quantity: number;
  unit_price: number;
  note?: string | null;
}

export interface OfficePurchaseImportRecord {
  id: number;
  created_by_name?: string | null;
  created_at: string;
  total_rows: number;
  success_count: number;
  fail_count: number;
}
/** 采购入库 Excel 模板 */
export async function downloadPurchaseImportTemplate(): Promise<void> {
  const { data } = await http.get("/v1/office-purchases/import-template-excel", { responseType: "blob" });
  const url = URL.createObjectURL(new Blob([data]));
  const link = document.createElement("a");
  link.href = url;
  link.download = "office_purchase_import_template.xlsx";
  link.click();
  URL.revokeObjectURL(url);
}
/** 采购入库 Excel 预览 */
export async function importPurchaseExcelPreview(
  file: File
): Promise<{ success: boolean; message: string; data?: { lines: PurchaseImportPreviewLine[]; missing: string[] } }> {
  const formData = new FormData();
  formData.append("file", file);
  const { data } = await http.post("/v1/office-purchases/import-excel-preview", formData, {
    headers: { "Content-Type": "multipart/form-data" }
  });
  return data;
}

export async function importPurchaseExcelCommit(lines: PurchaseImportPreviewLine[]): Promise<{
  success: boolean;
  message: string;
  data?: any;
}> {
  const { data } = await http.post("/v1/office-purchases/import-excel-commit", {
    lines: lines.map((l) => ({
      item_id: l.item_id,
      item_name: l.item_name,
      model: l.model ?? "/",
      unit: l.unit ?? "",
      quantity: l.quantity,
      unit_price: l.unit_price,
      note: l.note ?? null
    }))
  });
  return data;
}

export async function downloadPurchaseStockExcel(): Promise<void> {
  const { data } = await http.get("/v1/office-purchases/export-stock-excel", { responseType: "blob" });
  const url = URL.createObjectURL(new Blob([data]));
  const link = document.createElement("a");
  link.href = url;
  link.download = "office_stock_inventory.xlsx";
  link.click();
  URL.revokeObjectURL(url);
}

export async function fetchPurchaseImportRecords(params?: {
  admin_name?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
}): Promise<OfficePurchaseImportRecord[]> {
  const { data } = await http.get("/v1/office-purchases/import-records", { params: params || {} });
  return data.data || [];
}

export async function downloadPurchaseImportBackupExcel(recordId: number): Promise<void> {
  const { data } = await http.get(`/v1/office-purchases/import-records/${recordId}/excel`, { responseType: "blob" });
  const url = URL.createObjectURL(new Blob([data]));
  const link = document.createElement("a");
  link.href = url;
  link.download = `purchase_import_backup_${recordId}.xlsx`;
  link.click();
  URL.revokeObjectURL(url);
}

export interface BatchOutboundImportRecord {
  id: number;
  created_by_name?: string | null;
  created_at: string;
  total_rows: number;
  success_count: number;
  fail_count: number;
}

export interface OutboundImportPreviewLine {
  item_id: number;
  item_name: string;
  model: string;
  unit: string;
  quantity: number;
  unit_price: number;
  note?: string | null;
}

export async function fetchBatchOutboundImportRecords(params?: {
  admin_name?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
}): Promise<BatchOutboundImportRecord[]> {
  const { data } = await http.get("/v1/office-batch-outbounds/import-records", { params: params || {} });
  return data.data || [];
}

export async function importBatchOutboundPreview(
  file: File
): Promise<{ success: boolean; message: string; data?: { lines: OutboundImportPreviewLine[]; missing: string[] } }> {
  const formData = new FormData();
  formData.append("file", file);
  const { data } = await http.post("/v1/office-batch-outbounds/import-excel-preview", formData, {
    headers: { "Content-Type": "multipart/form-data" }
  });
  return data;
}

export async function importBatchOutboundCommit(lines: OutboundImportPreviewLine[]): Promise<{
  success: boolean;
  message: string;
  data?: any;
}> {
  const { data } = await http.post("/v1/office-batch-outbounds/import-excel-commit", {
    lines: lines.map((l) => ({
      item_id: l.item_id,
      item_name: l.item_name,
      model: l.model || "/",
      unit: l.unit || "",
      quantity: l.quantity,
      unit_price: l.unit_price,
      note: l.note || null
    }))
  });
  return data;
}

export async function downloadBatchOutboundTemplate(): Promise<void> {
  const { data } = await http.get("/v1/office-batch-outbounds/template-excel", { responseType: "blob" });
  const url = URL.createObjectURL(new Blob([data]));
  const link = document.createElement("a");
  link.href = url;
  link.download = "batch_outbound_import_template.xlsx";
  link.click();
  URL.revokeObjectURL(url);
}

export async function downloadStockExcel(): Promise<void> {
  const { data } = await http.get("/v1/office-batch-outbounds/export-stock-excel", { responseType: "blob" });
  const url = URL.createObjectURL(new Blob([data]));
  const link = document.createElement("a");
  link.href = url;
  link.download = "stock_summary.xlsx";
  link.click();
  URL.revokeObjectURL(url);
}

export async function downloadBatchOutboundImportBackupExcel(recordId: number): Promise<void> {
  const { data } = await http.get(`/v1/office-batch-outbounds/import-records/${recordId}/excel`, {
    responseType: "blob"
  });
  const url = URL.createObjectURL(new Blob([data]));
  const link = document.createElement("a");
  link.href = url;
  link.download = `batch_outbound_import_backup_${recordId}.xlsx`;
  link.click();
  URL.revokeObjectURL(url);
}

export async function fetchOfficeIssues(): Promise<OfficeIssueRecord[]> {
  const { data } = await http.get("/v1/office-issues");
  return data.data || [];
}

export async function createOfficeIssue(payload: OfficeIssuePayload): Promise<OfficeIssueRecord> {
  const { data } = await http.post("/v1/office-issues", payload);
  return data.data;
}

export async function createOfficeIssueBatch(
  payload: OfficeIssueBatchPayload
): Promise<OfficeIssueRecord[]> {
  const { data } = await http.post("/v1/office-issues/batch", payload);
  return data.data || [];
}

export async function fetchIssueRecordsQuery(params?: {
  creator_name?: string;
  department_name?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
  /** 为 true 时后端不限制条数，返回全部匹配记录 */
  all_rows?: boolean;
}): Promise<OfficeIssueRecordWithNames[]> {
  const { data } = await http.get("/v1/office-issues/query", { params: params || {} });
  return data.data || [];
}

/** 领用登记钉钉工作通知接收人（行政/系统管理员） */
export interface IssueNotifyRecipient {
  ding_userid: string;
  name?: string | null;
  department_name?: string | null;
  position?: string | null;
  source: string;
}

export interface IssueNotifyLookup {
  ding_userid: string;
  name?: string | null;
  department_name?: string | null;
  position?: string | null;
}

export async function fetchIssueNotifyRecipients(): Promise<IssueNotifyRecipient[]> {
  const { data: body } = await http.get("/v1/office-issues/notify-recipients");
  const raw = body as { data?: IssueNotifyRecipient[] | null };
  if (!raw || !Array.isArray(raw.data)) return [];
  return raw.data;
}

export async function lookupIssueNotifyRecipient(dingUserid: string): Promise<IssueNotifyLookup> {
  const { data } = await http.get<{ success: boolean; data: IssueNotifyLookup }>(
    "/v1/office-issues/notify-recipients/lookup",
    { params: { ding_userid: dingUserid.trim() } }
  );
  return data.data;
}

export async function addIssueNotifyRecipients(dingUserids: string[]): Promise<{ added: number }> {
  const { data } = await http.post<{ success: boolean; data: { added: number } }>(
    "/v1/office-issues/notify-recipients",
    { ding_userids: dingUserids }
  );
  return data.data;
}

export async function deleteIssueNotifyRecipient(dingUserid: string): Promise<void> {
  await http.delete(`/v1/office-issues/notify-recipients/${encodeURIComponent(dingUserid.trim())}`);
}

export async function fetchCurrentStock(): Promise<OfficeCurrentStock[]> {
  const { data } = await http.get("/v1/office-reports/current-stock");
  return data.data || [];
}

export interface OfficeItemCreateRecord {
  id: number;
  item_id?: number | null;
  created_by_name?: string | null;
  created_at: string;
  item_name: string;
  unit: string;
  model?: string | null;
  price: number;
  accounting_price: number;
  safety_stock: number;
  note?: string | null;
}

export async function fetchCreateRecords(params?: {
  creator_name?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
}): Promise<OfficeItemCreateRecord[]> {
  const { data } = await http.get("/v1/office-items/create-records", { params: params || {} });
  return data.data || [];
}

export interface OfficeItemImportRecord {
  id: number;
  created_by_name?: string | null;
  created_at: string;
  total_rows: number;
  success_count: number;
  fail_count: number;
}

export async function fetchImportRecords(params?: {
  admin_name?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
}): Promise<OfficeItemImportRecord[]> {
  const { data } = await http.get("/v1/office-items/import-records", { params: params || {} });
  return data.data || [];
}

export interface ItemImportPreviewLine {
  name: string;
  unit: string;
  model: string;
  price: number;
  accounting_price: number;
  safety_stock: number;
  note?: string | null;
  enabled?: boolean;
}

export async function importOfficeItemsPreview(
  file: File
): Promise<{ success: boolean; message: string; data?: { lines: ItemImportPreviewLine[]; duplicates: string[] } }> {
  const formData = new FormData();
  formData.append("file", file);
  const { data } = await http.post("/v1/office-items/import-excel-preview", formData, {
    headers: { "Content-Type": "multipart/form-data" }
  });
  return data;
}

export async function importOfficeItemsCommit(lines: ItemImportPreviewLine[]): Promise<{
  success: boolean;
  message: string;
  data?: any;
}> {
  const { data } = await http.post("/v1/office-items/import-excel-commit", {
    lines: lines.map((l) => ({
      name: l.name,
      unit: l.unit,
      model: l.model || "/",
      price: l.price,
      accounting_price: l.accounting_price,
      safety_stock: l.safety_stock,
      note: l.note || null,
      enabled: l.enabled !== false
    }))
  });
  return data;
}

export async function downloadOfficeItemsTemplate(): Promise<void> {
  const { data } = await http.get("/v1/office-items/template-excel", { responseType: "blob" });
  const url = URL.createObjectURL(new Blob([data]));
  const link = document.createElement("a");
  link.href = url;
  link.download = "office_items_template.xlsx";
  link.click();
  URL.revokeObjectURL(url);
}

export async function downloadOfficeItemsExcel(): Promise<void> {
  const { data } = await http.get("/v1/office-items/export-excel", { responseType: "blob" });
  const url = URL.createObjectURL(new Blob([data]));
  const link = document.createElement("a");
  link.href = url;
  link.download = "office_items.xlsx";
  link.click();
  URL.revokeObjectURL(url);
}

export async function downloadImportBackupExcel(recordId: number): Promise<void> {
  const { data } = await http.get(`/v1/office-items/import-records/${recordId}/excel`, { responseType: "blob" });
  const url = URL.createObjectURL(new Blob([data]));
  const link = document.createElement("a");
  link.href = url;
  link.download = `import_backup_${recordId}.xlsx`;
  link.click();
  URL.revokeObjectURL(url);
}

export async function fetchDepartmentMonthlyStats(statMonth?: string): Promise<DepartmentMonthlyStat[]> {
  const { data } = await http.get("/v1/office-reports/dept-monthly-stats", {
    params: statMonth ? { stat_month: statMonth } : {}
  });
  return data.data || [];
}

export async function fetchMyMonthlyAmount(statMonth?: string): Promise<number> {
  const { data } = await http.get("/v1/office-reports/my-monthly-amount", {
    params: statMonth ? { stat_month: statMonth } : {}
  });
  return data.data?.my_amount ?? 0;
}

export async function fetchMyDepartmentUserCount(): Promise<number> {
  const { data } = await http.get("/v1/office-reports/my-department-user-count");
  return data.data?.user_count ?? 0;
}

export async function triggerWarningCheck(
  statMonth?: string,
  thresholdAmount = 30
): Promise<OfficeWarningRecord[]> {
  const { data } = await http.post("/v1/office-reports/check-warnings", {
    stat_month: statMonth || undefined,
    threshold_amount: thresholdAmount
  });
  return data.data || [];
}

export async function syncOfficeMessages(): Promise<{
  low_stock_item_count: number;
  orphan_messages_cleared: number;
  dept_warning_count: number;
}> {
  const { data } = await http.post("/v1/office-reports/sync-messages");
  return (
    data.data ?? {
      low_stock_item_count: 0,
      orphan_messages_cleared: 0,
      dept_warning_count: 0
    }
  );
}

/** 开发环境：部门展示用月度领用归零（不删领用记录），并清该部门该月超标预警消息 */
export async function devResetDeptMonthlyDisplay(payload: {
  stat_month?: string;
  department_id?: string;
  department_name?: string;
}): Promise<{
  stat_month: string;
  department_id: string;
  department_name: string | null;
  users_offset_updated: number;
  dept_offset_amount: number;
  warning_records_cleared: number;
}> {
  const { data } = await http.post("/v1/office-reports/dev-reset-dept-monthly-display", payload);
  return data.data;
}

export interface BatchOutboundLineCreate {
  item_id: number;
  quantity: number;
}

export interface BatchOutboundCreate {
  lines: BatchOutboundLineCreate[];
  outbound_date: string;
  note?: string | null;
}

export interface BatchOutboundLineOut {
  item_id: number;
  item_name: string;
  unit: string;
  quantity: number;
  unit_price: number;
  amount: number;
}

export interface BatchOutboundOut {
  id: number;
  created_by_user_id: number | null;
  created_by_name: string | null;
  outbound_date: string;
  note: string | null;
  created_at: string;
  lines: BatchOutboundLineOut[];
}

export async function createBatchOutbound(payload: BatchOutboundCreate): Promise<BatchOutboundOut> {
  const { data } = await http.post("/v1/office-batch-outbounds", payload);
  return data.data;
}

export async function fetchBatchOutbounds(params?: {
  creator_name?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
}): Promise<BatchOutboundOut[]> {
  const { data } = await http.get("/v1/office-batch-outbounds", { params: params || {} });
  return data.data || [];
}
