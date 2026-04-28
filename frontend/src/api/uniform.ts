import http from "./http";
import { formatHttpErrorAsync } from "../utils/format";

export interface UniformStockRow {
  gender: string;
  size: number;
  style: string;
  current_stock: number;
  gender_label: string;
  style_label: string;
}

export interface UniformIssueOut {
  id: number;
  issue_date: string;
  receiver_name: string;
  receiver_department_name: string | null;
  gender: string;
  size: number;
  style: string;
  quantity: number;
  created_by_user_id: number | null;
  created_by_name: string | null;
  note: string | null;
  created_at: string;
}

export interface UniformBatchLineOut {
  gender: string;
  size: number;
  style: string;
  quantity: number;
}

export interface UniformBatchOutboundOut {
  id: number;
  created_by_user_id: number | null;
  created_by_name: string | null;
  outbound_date: string;
  note: string | null;
  created_at: string;
  lines: UniformBatchLineOut[];
}

export interface UniformInboundBatchOut {
  id: number;
  created_by_user_id: number | null;
  created_by_name: string | null;
  inbound_date: string;
  created_at: string;
  lines: UniformBatchLineOut[];
}

export async function fetchUniformStock(): Promise<UniformStockRow[]> {
  const { data } = await http.get("/v1/uniform/stock");
  return data.data || [];
}

export async function createUniformInbound(payload: {
  inbound_date: string;
  lines: { gender: string; size: number; style: string; quantity: number }[];
}): Promise<unknown> {
  const { data } = await http.post("/v1/uniform/inbound", payload);
  return data.data;
}

export async function previewUniformInboundExcel(file: File): Promise<{
  success: boolean;
  message?: string;
  data?: { valid?: boolean; message?: string; lines?: Record<string, unknown>[] };
}> {
  const fd = new FormData();
  fd.append("file", file);
  const { data } = await http.post("/v1/uniform/inbound/import-excel-preview", fd, {
    headers: { "Content-Type": "multipart/form-data" }
  });
  return { success: data.success, message: data.message, data: data.data };
}

export async function commitUniformInboundExcel(lines: Record<string, unknown>[]): Promise<void> {
  const { data } = await http.post<{
    success?: boolean;
    message?: string;
  }>("/v1/uniform/inbound/import-excel-commit", { lines });
  if (data && data.success === false) {
    throw new Error(data.message?.trim() || "Excel 入库未成功");
  }
}

export async function fetchUniformInboundBatches(params?: {
  creator_name?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
}): Promise<UniformInboundBatchOut[]> {
  const { data } = await http.get("/v1/uniform/inbound/batches", { params: params || {} });
  return data.data || [];
}

export async function downloadUniformInboundTemplate(): Promise<void> {
  const { data } = await http.get("/v1/uniform/inbound/template-excel", { responseType: "blob" });
  const url = URL.createObjectURL(new Blob([data]));
  const link = document.createElement("a");
  link.href = url;
  link.download = "uniform_inbound_template.xlsx";
  link.click();
  URL.revokeObjectURL(url);
}

export async function createUniformIssue(payload: {
  issue_date: string;
  receiver_name: string;
  receiver_department_name?: string;
  gender: string;
  size: number;
  style: string;
  quantity: number;
  note?: string;
}): Promise<UniformIssueOut> {
  const { data } = await http.post("/v1/uniform/issues", payload);
  return data.data;
}

export async function createUniformIssuesBatch(payload: {
  issue_date: string;
  receiver_name: string;
  receiver_department_name?: string;
  note?: string;
  lines: { gender: string; size: number; style: string; quantity: number }[];
}): Promise<UniformIssueOut[]> {
  const { data } = await http.post("/v1/uniform/issues/batch", payload);
  return data.data || [];
}

export async function fetchUniformIssuesQuery(params?: {
  receiver_name?: string;
  department_name?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
  /** 为 true 时后端不限制条数，返回全部匹配记录 */
  all_rows?: boolean;
}): Promise<UniformIssueOut[]> {
  const { data } = await http.get("/v1/uniform/issues/query", { params: params || {} });
  return data.data || [];
}

/** 工衣领用钉钉通知人（行政 / 系统管理员） */
export interface UniformIssueNotifyRecipient {
  ding_userid: string;
  name: string | null;
  department_name: string | null;
  position: string | null;
  source: string;
}

export async function fetchUniformIssueNotifyRecipients(): Promise<UniformIssueNotifyRecipient[]> {
  const { data } = await http.get("/v1/uniform/issue-notify-recipients");
  return data.data || [];
}

export async function lookupUniformIssueNotifyRecipient(dingUserid: string) {
  const { data } = await http.get("/v1/uniform/issue-notify-recipients/lookup", {
    params: { ding_userid: dingUserid.trim() }
  });
  return data.data as UniformIssueNotifyRecipient;
}

export async function addUniformIssueNotifyRecipients(dingUserids: string[]): Promise<number> {
  const { data } = await http.post("/v1/uniform/issue-notify-recipients", { ding_userids: dingUserids });
  return data.data?.added ?? 0;
}

export async function deleteUniformIssueNotifyRecipient(dingUserid: string): Promise<void> {
  await http.delete(`/v1/uniform/issue-notify-recipients/${encodeURIComponent(dingUserid)}`);
}

export async function createUniformBatchOutbound(payload: {
  outbound_date: string;
  note?: string;
  lines: { gender: string; size: number; style: string; quantity: number }[];
}): Promise<UniformBatchOutboundOut> {
  const { data } = await http.post("/v1/uniform/batch-outbounds", payload);
  return data.data;
}

export async function fetchUniformBatchOutbounds(params?: {
  creator_name?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
}): Promise<UniformBatchOutboundOut[]> {
  const { data } = await http.get("/v1/uniform/batch-outbounds", { params: params || {} });
  return data.data || [];
}

export async function previewUniformBatchExcel(file: File): Promise<{
  success: boolean;
  message?: string;
  data?: { valid?: boolean; message?: string; lines?: Record<string, unknown>[] };
}> {
  const fd = new FormData();
  fd.append("file", file);
  const { data } = await http.post("/v1/uniform/batch-outbounds/import-excel-preview", fd, {
    headers: { "Content-Type": "multipart/form-data" }
  });
  return { success: data.success, message: data.message, data: data.data };
}

export async function commitUniformBatchExcel(
  lines: Record<string, unknown>[],
  outbound_date: string
): Promise<void> {
  await http.post("/v1/uniform/batch-outbounds/import-excel-commit", { lines, outbound_date });
}

export interface UniformBatchExcelImportRecord {
  id: number;
  created_by_name?: string | null;
  created_at: string;
  total_rows: number;
  success_count: number;
  fail_count: number;
  items_summary?: string | null;
}

export type UniformInboundExcelImportRecord = UniformBatchExcelImportRecord;

export async function fetchUniformBatchExcelImportRecords(params?: {
  admin_name?: string;
  detail_keyword?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
}): Promise<UniformBatchExcelImportRecord[]> {
  const { data } = await http.get("/v1/uniform/batch-outbounds/excel-import-records", { params: params || {} });
  return data.data || [];
}

export async function fetchUniformInboundExcelImportRecords(params?: {
  admin_name?: string;
  detail_keyword?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
}): Promise<UniformInboundExcelImportRecord[]> {
  const { data } = await http.get("/v1/uniform/inbound/excel-import-records", { params: params || {} });
  return data.data || [];
}

export async function downloadUniformInboundExcelImportBackup(recordId: number): Promise<void> {
  const { data } = await http.get(`/v1/uniform/inbound/excel-import-records/${recordId}/excel`, {
    responseType: "blob"
  });
  const blob = data instanceof Blob ? data : new Blob([data]);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `uniform_inbound_excel_import_backup_${recordId}.xlsx`;
  link.click();
  URL.revokeObjectURL(url);
}

export async function downloadUniformBatchExcelImportBackup(recordId: number): Promise<void> {
  const { data } = await http.get(`/v1/uniform/batch-outbounds/excel-import-records/${recordId}/excel`, {
    responseType: "blob"
  });
  const blob = data instanceof Blob ? data : new Blob([data]);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `uniform_batch_excel_import_backup_${recordId}.xlsx`;
  link.click();
  URL.revokeObjectURL(url);
}

export async function downloadUniformBatchTemplate(): Promise<void> {
  const { data } = await http.get("/v1/uniform/batch-outbounds/template-excel", { responseType: "blob" });
  const url = URL.createObjectURL(new Blob([data]));
  const link = document.createElement("a");
  link.href = url;
  link.download = "uniform_batch_outbound_template.xlsx";
  link.click();
  URL.revokeObjectURL(url);
}

export async function downloadUniformStockExcel(): Promise<void> {
  try {
    const { data } = await http.get("/v1/uniform/batch-outbounds/export-stock-excel", { responseType: "blob" });
    const blob = data instanceof Blob ? data : new Blob([data]);
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "uniform_stock_summary.xlsx";
    link.style.display = "none";
    document.body.appendChild(link);
    link.click();
    window.setTimeout(() => {
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
    }, 250);
  } catch (e: unknown) {
    throw new Error(await formatHttpErrorAsync(e));
  }
}
