from pydantic import BaseModel


class DevDeptMonthlyDisplayResetIn(BaseModel):
    """开发联调：指定部门在统计月内展示用领用金额归零（不删领用记录）。"""

    stat_month: str | None = None
    department_id: str | None = None
    department_name: str | None = None
