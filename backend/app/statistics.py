"""首页统计，管理员看全局，读者仅看本人。"""
from datetime import datetime
from fastapi import Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .auth import current_user
from .database import get_db
from .models import Book, Category, Loan, User
from .routes import router
from .services import loan_data


@router.get("/statistics", tags=["首页统计"])
def statistics(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """聚合统计卡片、近六个月趋势、分类分布及近期借阅。"""
    is_admin = user.role == "admin"
    conditions = [] if is_admin else [Loan.user_id == user.id]

    def count_loans(*extra):
        """按照当前用户可见范围统计借阅条数。"""
        return db.scalar(select(func.count()).select_from(Loan).where(*conditions, *extra)) or 0

    now = datetime.now()
    counts = {
        "book_titles": db.scalar(select(func.count()).select_from(Book).where(Book.active.is_(True))) or 0,
        "book_copies": db.scalar(select(func.coalesce(func.sum(Book.total_copies), 0)).where(Book.active.is_(True))),
        "readers": db.scalar(select(func.count()).select_from(User).where(User.role == "reader")) or 0,
        "borrowed": count_loans(Loan.status == "borrowed"),
        "pending": count_loans(Loan.status == "pending"),
        "overdue": count_loans(Loan.status == "borrowed", Loan.due_at < now),
        "returned": count_loans(Loan.status == "returned"),
    }
    month_keys = []
    for offset in range(5, -1, -1):
        value = now.year * 12 + now.month - 1 - offset
        month_keys.append((value // 12, value % 12 + 1))
    start = datetime(*month_keys[0], 1)
    year_expr, month_expr = func.extract("year", Loan.borrowed_at), func.extract("month", Loan.borrowed_at)
    rows = db.execute(select(year_expr, month_expr, func.count()).where(*conditions, Loan.borrowed_at >= start).group_by(year_expr, month_expr)).all()
    month_counts = {(int(y), int(m)): count for y, m, count in rows}
    trend = [{"month": f"{y}-{m:02d}", "count": month_counts.get((y, m), 0)} for y, m in month_keys]
    if is_admin:
        distribution = db.execute(select(Category.name, func.count(Book.id)).outerjoin(Book, (Book.category_id == Category.id) & Book.active.is_(True)).group_by(Category.id)).all()
    else:
        distribution = db.execute(select(Category.name, func.count(Loan.id)).join(Book, Book.category_id == Category.id).join(Loan, Loan.book_id == Book.id).where(Loan.user_id == user.id).group_by(Category.id)).all()
    recent = db.scalars(select(Loan).where(*conditions).order_by(Loan.applied_at.desc()).limit(5)).unique().all()
    due_soon = db.scalars(select(Loan).where(*conditions, Loan.status == "borrowed").order_by(Loan.due_at).limit(5)).unique().all()
    return {"counts": counts, "trend": trend, "categories": [{"name": name, "value": count} for name, count in distribution], "recent": [loan_data(item) for item in recent], "due_soon": [loan_data(item) for item in due_soon]}
