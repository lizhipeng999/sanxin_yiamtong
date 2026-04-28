import http from "./http";

export interface LoginUser {
  id: number;
  name: string;
}

export interface LoginResponse {
  token: string;
  user: LoginUser;
}

export interface DingTalkLoginPayload {
  authCode: string;
}

export interface DevLoginPayload {
  username: string;
}

export async function dingtalkLogin(payload: DingTalkLoginPayload): Promise<LoginResponse> {
  const { data } = await http.post<{ success: boolean; message: string; data: LoginResponse }>(
    "/v1/auth/dingtalk/login",
    payload
  );
  if (!data?.success || !data?.data) {
    throw new Error(data?.message || "钉钉登录失败");
  }
  return data.data;
}

export async function devLogin(payload: DevLoginPayload): Promise<LoginResponse> {
  const { data } = await http.post<{ success: boolean; message: string; data: LoginResponse }>(
    "/v1/auth/dev-login",
    payload
  );
  if (!data?.success || !data?.data) {
    throw new Error(data?.message || "开发登录失败");
  }
  return data.data;
}
