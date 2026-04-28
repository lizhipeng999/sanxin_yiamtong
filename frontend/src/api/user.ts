import http from "./http";

export interface CurrentUser {
  id: number;
  ding_userid: string;
  name: string;
  mobile?: string | null;
  avatar?: string | null;
  department_id?: string | null;
  department_name?: string | null;
  department_names?: string[];
  department_full_name?: string | null;
  position?: string | null;
  political_affiliation?: string | null;
  cadre?: string | null;
  internal_phone?: string | null;
  created_at: string;
  roles?: string[];
}

export async function fetchCurrentUser(): Promise<CurrentUser> {
  const { data } = await http.get<{ success: boolean; message: string; data: CurrentUser }>(
    "/v1/users/me"
  );
  return data.data;
}

export async function fetchSeatMapProfiles(limit = 8): Promise<CurrentUser[]> {
  const { data } = await http.get<{ success: boolean; message: string; data: CurrentUser[] }>(
    "/v1/users/seat-map-profiles",
    {
      params: { limit }
    }
  );
  return data.data || [];
}

export async function fetchUsersByNames(names: string[]): Promise<CurrentUser[]> {
  const cleaned = [...new Set(names.map((n) => n.trim()).filter(Boolean))];
  if (!cleaned.length) {
    return [];
  }
  const q = new URLSearchParams();
  for (const n of cleaned) {
    q.append("names", n);
  }
  const { data } = await http.get<{ success: boolean; message: string; data: CurrentUser[] }>(
    `/v1/users/by-names?${q.toString()}`
  );
  return data.data || [];
}

export async function fetchUsersByDingUserids(dingUserids: string[]): Promise<CurrentUser[]> {
  if (!dingUserids.length) {
    return [];
  }
  const query = new URLSearchParams();
  for (const id of dingUserids) {
    if (id && id.trim()) {
      query.append("ding_userids", id.trim());
    }
  }
  if (!query.toString()) {
    return [];
  }
  const { data } = await http.get<{ success: boolean; message: string; data: CurrentUser[] }>(
    `/v1/users/by-ding-userids?${query.toString()}`
  );
  return data.data || [];
}

