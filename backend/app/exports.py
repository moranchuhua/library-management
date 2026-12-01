"""生成借阅记录 Excel，文本按原文保存，不执行单元格公式。"""
from datetime import datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

STATUS_LABELS = {
    "pending": "待审批", "borrowed": "借阅中", "returned": "已归还",
    "rejected": "已驳回", "cancelled": "已取消",
}


def loan_workbook(loans):
    """包含表头、筛选、冻结行和可排序日期；空结果保留表头。"""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "借阅记录"
    sheet.append(["记录编号", "图书名称", "ISBN", "读者姓名", "读者账号", "申请时间",
                  "借出时间", "应还时间", "归还时间", "状态", "驳回原因"])
    now = datetime.now()
    for row_index, loan in enumerate(loans, 2):
        overdue = loan.status == "borrowed" and loan.due_at is not None and loan.due_at < now
        values = [loan.id, loan.book.title, loan.book.isbn, loan.user.name, loan.user.username,
                  loan.applied_at, loan.borrowed_at, loan.due_at, loan.returned_at,
                  "已逾期" if overdue else STATUS_LABELS[loan.status], loan.reject_reason]
        for column_index, value in enumerate(values, 1):
            if isinstance(value, str):
                value = ILLEGAL_CHARACTERS_RE.sub("", value)
            cell = sheet.cell(row_index, column_index, value)
            if isinstance(cell.value, str):
                cell.data_type = "s"
                cell.number_format = "@"
            elif isinstance(cell.value, datetime):
                cell.number_format = "yyyy-mm-dd hh:mm:ss"
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="956828")
    for index, width in enumerate([12, 36, 20, 16, 20, 22, 22, 22, 22, 14, 40], 1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    output = BytesIO()
    workbook.save(output)
    workbook.close()
    return output.getvalue()
