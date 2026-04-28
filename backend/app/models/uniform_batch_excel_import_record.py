"""工衣批量出库 Excel 导入记录与备份。"""
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text

from app.db.base import Base
from app.utils.china_time import now_cn_naive


class UniformBatchExcelImportRecord(Base):
    __tablename__ = "uniform_batch_excel_import_records"

    id = Column(Integer, primary_key=True, index=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_by_name = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=now_cn_naive, nullable=False)
    backup_file_path = Column(String(512), nullable=False)
    total_rows = Column(Integer, nullable=False, default=0)
    success_count = Column(Integer, nullable=False, default=0)
    fail_count = Column(Integer, nullable=False, default=0)
    error_summary = Column(Text, nullable=True)
    items_summary = Column(Text, nullable=True)
