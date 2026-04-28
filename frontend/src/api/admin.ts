import http from "./http";

export interface RoleUser {
  user_id: number;
  ding_userid: string;
  name?: string | null;
  department_id?: string | null;
  department_name?: string | null;
  roles: string[];
}

export async function fetchRoleUsers(): Promise<RoleUser[]> {
  const { data } = await http.get("/v1/admin/roles/users");
  return data.data || [];
}

export async function assignRole(userId: number, roleCode: string): Promise<void> {
  await http.post("/v1/admin/roles/assign", {
    user_id: userId,
    role_code: roleCode
  });
}

export async function bootstrapMyRoles(): Promise<{ user_id: number; granted_roles: string[] }> {
  const { data } = await http.post("/v1/admin/roles/bootstrap-me");
  return data.data;
}

export async function revokeMyRoles(): Promise<{ user_id: number; revoked_roles: string[] }> {
  const { data } = await http.post("/v1/admin/roles/revoke-me");
  return data.data;
}
