import { createRouter, createWebHashHistory, RouteRecordRaw } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { isOfficeModuleAdmin, isSystemAdmin } from "../utils/officeAccess";

const routes: RouteRecordRaw[] = [
  {
    path: "/",
    name: "LoginEntry",
    component: () => import("../views/LoginEntry.vue")
  },
  {
    path: "/home",
    name: "Home",
    component: () => import("../views/HomeView.vue")
  },
  {
    path: "/space",
    component: () => import("../views/space/SpaceLayout.vue"),
    children: [
      {
        path: "",
        name: "SpaceHome",
        component: () => import("../views/space/SpaceHomeView.vue")
      },
      {
        path: "meeting-rooms",
        name: "SpaceMeetingRooms",
        component: () => import("../views/space/SpaceMeetingRoomsView.vue")
      },
      {
        path: "fire-equipment",
        name: "SpaceFireEquipment",
        meta: { spaceAdminOnly: true },
        component: () => import("../views/space/SpaceFireEquipmentView.vue")
      },
      {
        path: "expiry-alerts",
        name: "SpaceExpiryAlerts",
        meta: { spaceAdminOnly: true },
        component: () => import("../views/space/SpaceExpiryAlertsView.vue")
      }
    ]
  },
  {
    path: "/office",
    component: () => import("../views/office/OfficeLayout.vue"),
    children: [
      {
        path: "",
        name: "OfficeHome",
        component: () => import("../views/office/OfficeHomeView.vue")
      },
      {
        path: "items",
        name: "OfficeItems",
        component: () => import("../views/office/OfficeItemsView.vue")
      },
      {
        path: "purchases",
        name: "OfficePurchases",
        component: () => import("../views/office/OfficePurchasesView.vue")
      },
      {
        path: "issues",
        name: "OfficeIssues",
        component: () => import("../views/office/OfficeIssuesView.vue")
      },
      {
        path: "batch-outbound",
        name: "OfficeBatchOutbound",
        component: () => import("../views/office/OfficeBatchOutboundView.vue")
      },
      {
        path: "stock",
        name: "OfficeStock",
        component: () => import("../views/office/OfficeStockView.vue")
      },
      {
        path: "stats",
        name: "OfficeStats",
        component: () => import("../views/office/OfficeStatsView.vue")
      },
      {
        path: "messages",
        name: "OfficeMessages",
        component: () => import("../views/office/MyMessagesView.vue")
      }
    ]
  },
  {
    path: "/maintenance",
    component: () => import("../views/maintenance/MaintenanceLayout.vue"),
    children: [
      {
        path: "",
        name: "MaintenanceHome",
        component: () => import("../views/maintenance/MaintenanceHomeView.vue")
      },
      {
        path: "apply",
        name: "MaintenanceApply",
        meta: { maintenanceChannel: "it" },
        component: () => import("../views/maintenance/MaintenanceApplyView.vue")
      },
      {
        path: "inbox",
        name: "MaintenanceInbox",
        component: () => import("../views/maintenance/MaintenanceInboxView.vue"),
        meta: {
          maintenanceInboxOnly: true,
          maintenanceNonAdminRedirect: "/maintenance/apply",
          maintenanceChannel: "it"
        }
      },
      {
        path: "daily-apply",
        name: "MaintenanceDailyApply",
        meta: { maintenanceChannel: "daily" },
        component: () => import("../views/maintenance/MaintenanceApplyView.vue")
      },
      {
        path: "daily-inbox",
        name: "MaintenanceDailyInbox",
        component: () => import("../views/maintenance/MaintenanceInboxView.vue"),
        meta: {
          maintenanceInboxOnly: true,
          maintenanceNonAdminRedirect: "/maintenance/daily-apply",
          maintenanceChannel: "daily"
        }
      },
      {
        path: "all-tickets-overview",
        name: "MaintenanceAllTicketsOverview",
        meta: { maintenanceSystemAdminOnly: true },
        component: () => import("../views/maintenance/MaintenanceAllTicketsOverviewView.vue")
      }
    ]
  },
  {
    path: "/uniform",
    component: () => import("../views/uniform/UniformLayout.vue"),
    redirect: "/uniform/home",
    children: [
      {
        path: "home",
        name: "UniformHome",
        component: () => import("../views/uniform/UniformHomeView.vue")
      },
      {
        path: "stock",
        name: "UniformStock",
        component: () => import("../views/uniform/UniformStockView.vue"),
        meta: { uniformAdminOnly: true }
      },
      {
        path: "issues",
        name: "UniformIssues",
        component: () => import("../views/uniform/UniformIssueView.vue")
      },
      {
        path: "batch-outbound",
        name: "UniformBatchOutbound",
        component: () => import("../views/uniform/UniformBatchOutboundView.vue"),
        meta: { uniformAdminOnly: true }
      },
      {
        path: "inbound",
        name: "UniformInbound",
        component: () => import("../views/uniform/UniformInboundView.vue"),
        meta: { uniformAdminOnly: true }
      }
    ]
  }
];

const router = createRouter({
  history: createWebHashHistory(),
  routes
});

/** 工衣模块：非行政账号不可进入库存/批量出库/录入（与 Tab、首页入口一致） */
router.beforeEach((to) => {
  const auth = useAuthStore();
  auth.loadFromStorage();
  const isLoginRoute = to.path === "/";
  if (!isLoginRoute && !auth.token) {
    return { path: "/" };
  }
  if (to.matched.some((record) => record.meta.uniformAdminOnly)) {
    if (!isOfficeModuleAdmin(auth.user?.roles)) {
      return { path: "/uniform/home" };
    }
  }
  if (to.matched.some((record) => record.meta.maintenanceInboxOnly)) {
    if (!isOfficeModuleAdmin(auth.user?.roles)) {
      const matched = to.matched.find((r) => r.meta.maintenanceNonAdminRedirect);
      const redirect = matched?.meta.maintenanceNonAdminRedirect;
      return { path: typeof redirect === "string" && redirect ? redirect : "/maintenance/apply" };
    }
  }
  if (to.matched.some((record) => record.meta.maintenanceSystemAdminOnly)) {
    if (!isSystemAdmin(auth.user?.roles)) {
      return { path: "/maintenance" };
    }
  }
  /** 电子卡位图：非 office_admin / system_admin 不可进入灭火用具页（首页与会议室预约开放） */
  if (to.matched.some((record) => record.meta.spaceAdminOnly)) {
    if (!isOfficeModuleAdmin(auth.user?.roles)) {
      return { path: "/space/meeting-rooms" };
    }
  }
  return true;
});

export default router;

