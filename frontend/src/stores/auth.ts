import { defineStore } from "pinia";

export interface UserInfo {
  id: number;
  name: string;
  ding_userid?: string;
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
  created_at?: string;
  roles?: string[];
}

interface AuthState {
  token: string | null;
  user: UserInfo | null;
}

export const useAuthStore = defineStore("auth", {
  state: (): AuthState => ({
    token: null,
    user: null
  }),
  actions: {
    setAuth(token: string, user: UserInfo) {
      this.token = token;
      this.user = user;
      localStorage.setItem("token", token);
      localStorage.setItem("user", JSON.stringify(user));
    },
    loadFromStorage() {
      const token = localStorage.getItem("token");
      const userStr = localStorage.getItem("user");
      if (token && userStr) {
        this.token = token;
        this.user = JSON.parse(userStr) as UserInfo;
      }
    },
    clear() {
      this.token = null;
      this.user = null;
      localStorage.removeItem("token");
      localStorage.removeItem("user");
    },
    patchUser(partial: Partial<UserInfo>) {
      if (!this.user) return;
      this.user = { ...this.user, ...partial };
      localStorage.setItem("user", JSON.stringify(this.user));
    }
  }
});

