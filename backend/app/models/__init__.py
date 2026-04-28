from app.models.maintenance_notify_extra import MaintenanceNotifyExtra
from app.models.maintenance_overdue_notify_target import MaintenanceOverdueNotifyTarget
from app.models.maintenance_ticket import MaintenanceTicket
from app.models.office_issue_notify_extra import OfficeIssueNotifyExtra
from app.models.office_issue_record import OfficeIssueRecord
from app.models.office_monthly_dept_stat_offset import OfficeMonthlyDeptStatOffset
from app.models.office_monthly_user_stat_offset import OfficeMonthlyUserStatOffset
from app.models.office_item import OfficeItem
from app.models.office_item_import_record import OfficeItemImportRecord
from app.models.office_item_create_record import OfficeItemCreateRecord
from app.models.office_batch_outbound_import_record import OfficeBatchOutboundImportRecord
from app.models.office_purchase_import_record import OfficePurchaseImportRecord
from app.models.office_purchase_record import OfficePurchaseRecord
from app.models.office_stock_snapshot import OfficeStockSnapshot
from app.models.office_warning_record import OfficeWarningRecord
from app.models.role import Role
from app.models.system_message import SystemMessage
from app.models.user import User
from app.models.seat_assignment import SeatAssignment
from app.models.user_role import UserRole
from app.models.uniform_issue_notify_extra import UniformIssueNotifyExtra
from app.models.uniform_batch_outbound import UniformBatchOutbound
from app.models.uniform_batch_outbound_line import UniformBatchOutboundLine
from app.models.uniform_batch_excel_import_record import UniformBatchExcelImportRecord
from app.models.uniform_inbound_excel_import_record import UniformInboundExcelImportRecord
from app.models.uniform_inbound_line import UniformInboundLine
from app.models.uniform_issue_record import UniformIssueRecord
from app.models.fire_equipment import FireEquipment

__all__ = [
    "MaintenanceNotifyExtra",
    "MaintenanceOverdueNotifyTarget",
    "MaintenanceTicket",
    "OfficeIssueNotifyExtra",
    "OfficeIssueRecord",
    "OfficeMonthlyDeptStatOffset",
    "OfficeMonthlyUserStatOffset",
    "OfficeItem",
    "OfficeItemCreateRecord",
    "OfficeItemImportRecord",
    "OfficeBatchOutboundImportRecord",
    "OfficePurchaseImportRecord",
    "OfficePurchaseRecord",
    "OfficeStockSnapshot",
    "OfficeWarningRecord",
    "Role",
    "SystemMessage",
    "User",
    "SeatAssignment",
    "UserRole",
    "UniformIssueNotifyExtra",
    "UniformBatchOutbound",
    "UniformBatchOutboundLine",
    "UniformBatchExcelImportRecord",
    "UniformInboundExcelImportRecord",
    "UniformInboundLine",
    "UniformIssueRecord",
    "FireEquipment",
]
