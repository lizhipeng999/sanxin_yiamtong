from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# 在此处导入所有模型，以便 Base.metadata.create_all 能够看到它们
from app.models.role import Role  # noqa: F401
from app.models.user_role import UserRole  # noqa: F401
from app.models.system_message import SystemMessage  # noqa: F401
from app.models.office_item import OfficeItem  # noqa: F401
from app.models.office_purchase_record import OfficePurchaseRecord  # noqa: F401
from app.models.office_issue_notify_extra import OfficeIssueNotifyExtra  # noqa: F401
from app.models.office_issue_record import OfficeIssueRecord  # noqa: F401
from app.models.office_monthly_dept_stat_offset import OfficeMonthlyDeptStatOffset  # noqa: F401
from app.models.office_monthly_user_stat_offset import OfficeMonthlyUserStatOffset  # noqa: F401
from app.models.office_stock_snapshot import OfficeStockSnapshot  # noqa: F401
from app.models.office_warning_record import OfficeWarningRecord  # noqa: F401
from app.models.office_batch_outbound import OfficeBatchOutbound  # noqa: F401
from app.models.office_item_import_record import OfficeItemImportRecord  # noqa: F401
from app.models.office_item_create_record import OfficeItemCreateRecord  # noqa: F401
from app.models.office_purchase_import_record import OfficePurchaseImportRecord  # noqa: F401
from app.models.office_batch_outbound_import_record import OfficeBatchOutboundImportRecord  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.seat_assignment import SeatAssignment  # noqa: F401
from app.models.maintenance_overdue_notify_target import MaintenanceOverdueNotifyTarget  # noqa: F401
from app.models.uniform_batch_excel_import_record import UniformBatchExcelImportRecord  # noqa: F401
from app.models.uniform_inbound_excel_import_record import UniformInboundExcelImportRecord  # noqa: F401
from app.models.meeting_room_booking import MeetingRoomBooking  # noqa: F401
from app.models.fire_equipment import FireEquipment  # noqa: F401
