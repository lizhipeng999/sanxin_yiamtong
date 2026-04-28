/** 办公用品模块内视为「管理员」的角色（可看到全部导航与入口） */
const OFFICE_MODULE_ADMIN_ROLES = new Set(["office_admin", "system_admin"]);

export function isOfficeModuleAdmin(roles?: string[] | null): boolean {
  if (!roles?.length) return false;
  return roles.some((r) => OFFICE_MODULE_ADMIN_ROLES.has(r));
}

/** 系统管理员：开发联调、临时赋权等高危入口仅对该角色开放 */
export function isSystemAdmin(roles?: string[] | null): boolean {
  if (!roles?.length) return false;
  return roles.includes("system_admin");
}
