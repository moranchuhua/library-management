"""借阅事务及数据序列化，集中实现库存和状态转换规则。"""

from datetime import datetime, timedelta
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, lazyload
from .models import Book, Loan, User

ACTIVE_STATUSES = ("pending", "borrowed")


def book_data(book: Book):
    """返回图书及其分类名称。"""
    data = {column.name: getattr(book, column.name) for column in Book.__table__.columns}
    data["category_name"] = book.category.name
    return data


def loan_data(loan: Loan):
    """返回借阅详情，并动态计算逾期和剩余天数。"""
    now = datetime.now()
    data = {column.name: getattr(loan, column.name) for column in Loan.__table__.columns}
    data.update(book_title=loan.book.title, book_isbn=loan.book.isbn, user_name=loan.user.name, username=loan.user.username)
    data["overdue"] = loan.status == "borrowed" and loan.due_at is not None and loan.due_at < now
    data["remaining_days"] = (loan.due_at.date() - now.date()).days if loan.status == "borrowed" and loan.due_at else None
    return data


def require_row(db: Session, model, row_id: int):
    """查询指定记录，不存在时返回统一的中文错误。"""
    row = db.get(model, row_id)
    if row is None:
        raise HTTPException(404, "记录不存在")
    return row


def apply_loan(db: Session, actor: User, book_id: int):
    """先锁定读者，再锁定书目，串行校验名额并创建申请。"""
    if actor.role != "reader":
        raise HTTPException(403, "仅读者可以提交借阅申请")
    # 所有借阅操作统一按“读者 → 图书 → 借阅”顺序加锁，避免锁顺序反转。
    reader = db.scalar(select(User).where(User.id == actor.id).with_for_update().execution_options(populate_existing=True))
    if not reader.active:
        raise HTTPException(403, "账号已停用")
    book = db.scalar(select(Book).options(lazyload('*')).where(Book.id == book_id).with_for_update().execution_options(populate_existing=True))
    if book is None or not book.active:
        raise HTTPException(404, "图书不存在或已下架")
    if book.available_copies < 1:
        raise HTTPException(409, "暂无可借库存")
    # 锁定查询使用当前读，避免 MySQL 可重复读事务中的旧快照。
    active = db.scalars(select(Loan.book_id).where(Loan.user_id == reader.id, Loan.status.in_(ACTIVE_STATUSES)).with_for_update()).all()
    if book_id in active:
        raise HTTPException(409, "该图书已有待审批或在借记录")
    if len(active) >= 5:
        raise HTTPException(409, "最多同时申请或借阅 5 本图书")
    loan = Loan(user_id=reader.id, book_id=book_id, status="pending")
    db.add(loan)
    db.commit()
    db.refresh(loan)
    return loan


def change_loan(db: Session, actor: User, loan_id: int, action: str, reason: str):
    """校验操作身份与原状态，以事务完成审批、取消或归还。"""
    snapshot = require_row(db, Loan, loan_id)
    if action == "cancel":
        if actor.role != "reader" or snapshot.user_id != actor.id:
            raise HTTPException(403, "只能取消自己的待审批申请")
    elif actor.role != "admin":
        raise HTTPException(403, "此操作需要管理员权限")
    reader = db.scalar(select(User).where(User.id == snapshot.user_id).with_for_update().execution_options(populate_existing=True))
    book = db.scalar(select(Book).options(lazyload('*')).where(Book.id == snapshot.book_id).with_for_update().execution_options(populate_existing=True))
    loan = db.scalar(select(Loan).options(lazyload('*')).where(Loan.id == loan_id).with_for_update().execution_options(populate_existing=True))
    expected = "borrowed" if action == "return" else "pending"
    if loan.status != expected:
        raise HTTPException(409, "记录状态已变化，请刷新后操作")
    now = datetime.now()
    if action == "approve":
        if not reader.active or not book.active:
            raise HTTPException(409, "读者已停用或图书已下架，无法借出")
        if book.available_copies < 1:
            raise HTTPException(409, "库存不足，申请仍保留待审批状态")
        book.available_copies -= 1
        loan.status, loan.borrowed_at, loan.due_at = "borrowed", now, now + timedelta(days=30)
        loan.approved_by = actor.id
    elif action == "return":
        book.available_copies += 1
        loan.status, loan.returned_at = "returned", now
    elif action == "reject":
        if not reason.strip():
            raise HTTPException(400, "请填写驳回原因")
        loan.status, loan.reject_reason, loan.approved_by = "rejected", reason, actor.id
    else:
        loan.status = "cancelled"
    db.commit()
    db.refresh(loan)
    return loan


def paginate(db: Session, stmt, page: int, page_size: int, serializer):
    """统一列表分页结构，避免将所有数据一次传输到前端。"""
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).unique().all()
    return {"items": [serializer(row) for row in rows], "total": total, "page": page, "page_size": page_size}
