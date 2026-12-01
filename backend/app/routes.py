"""认证、图书、读者、借阅及文件上传接口。"""

from datetime import date, datetime, time
from io import BytesIO
from uuid import uuid4
from urllib.parse import quote
from fastapi.responses import Response
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from PIL import Image, UnidentifiedImageError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, lazyload
from .auth import admin_user, create_token, current_user, user_data
from .config import UPLOAD_DIR
from .database import get_db
from .exports import loan_workbook
from .models import Book, Category, Loan, User
from .schemas import BookInput, CategoryInput, LoanAction, LoanInput, LoginInput, PasswordInput, ProfileInput, UserInput
from .services import apply_loan, book_data, change_loan, loan_data, paginate, require_row

router = APIRouter(prefix="/api")


@router.post("/auth/login", tags=["账号认证"])
def login(body: LoginInput, db: Session = Depends(get_db)):
    """按项目要求使用明文密码校验账号。"""
    user = db.scalar(select(User).where(User.username == body.username))
    if user is None or user.password != body.password:
        raise HTTPException(401, "账号或密码错误")
    if not user.active:
        raise HTTPException(403, "账号已停用，请联系管理员")
    return {"token": create_token(user), "user": user_data(user)}


@router.get("/auth/me", tags=["账号认证"])
def me(user: User = Depends(current_user)):
    """获取当前登录账号资料。"""
    return user_data(user)


@router.put("/auth/profile", tags=["账号认证"])
def update_profile(body: ProfileInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """仅更新本人姓名及联系方式。"""
    for key, value in body.model_dump().items():
        setattr(user, key, value)
    db.commit()
    return user_data(user)


@router.put("/auth/password", tags=["账号认证"])
def update_password(body: PasswordInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """验证原密码后更新本人密码。"""
    if user.password != body.old_password:
        raise HTTPException(400, "原密码错误")
    user.password = body.new_password
    db.commit()
    return {"message": "密码修改成功"}


@router.get("/users", tags=["读者管理"])
def list_users(q: str = "", page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=100), admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    """分页搜索读者账号。"""
    stmt = select(User).where(User.role == "reader")
    if q:
        stmt = stmt.where(or_(User.name.contains(q), User.username.contains(q), User.phone.contains(q)))
    return paginate(db, stmt.order_by(User.id.desc()), page, page_size, user_data)


@router.post("/users", tags=["读者管理"])
def create_user(body: UserInput, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    """创建默认密码为 123456 的读者。"""
    user = User(**body.model_dump(), password="123456", role="reader")
    db.add(user)
    db.commit()
    return user_data(user)


@router.put("/users/{user_id}", tags=["读者管理"])
def edit_user(user_id: int, body: UserInput, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    """修改读者资料及启停状态，禁止修改管理员。"""
    user = db.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None or user.role != "reader":
        raise HTTPException(404, "读者不存在")
    for key, value in body.model_dump().items():
        setattr(user, key, value)
    db.commit()
    return user_data(user)


@router.post("/users/{user_id}/reset-password", tags=["读者管理"])
def reset_password(user_id: int, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    """将指定读者的密码重置为测试默认密码。"""
    user = require_row(db, User, user_id)
    if user.role != "reader":
        raise HTTPException(403, "仅可重置读者密码")
    user.password = "123456"
    db.commit()
    return {"message": "密码已重置为 123456"}


@router.get("/categories", tags=["分类管理"])
def categories(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """列出分类及书目数量，供分类页面与筛选器使用。"""
    stmt = select(Category, func.count(Book.id)).outerjoin(Book).group_by(Category.id).order_by(Category.id)
    return [{"id": c.id, "name": c.name, "description": c.description, "book_count": count} for c, count in db.execute(stmt).all()]


@router.post("/categories", tags=["分类管理"])
def create_category(body: CategoryInput, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    """创建图书分类。"""
    category = Category(**body.model_dump())
    db.add(category)
    db.commit()
    return {"id": category.id, **body.model_dump()}


@router.put("/categories/{category_id}", tags=["分类管理"])
def edit_category(category_id: int, body: CategoryInput, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    """编辑图书分类。"""
    category = require_row(db, Category, category_id)
    for key, value in body.model_dump().items():
        setattr(category, key, value)
    db.commit()
    return {"id": category.id, **body.model_dump()}


@router.delete("/categories/{category_id}", tags=["分类管理"])
def delete_category(category_id: int, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    """仅删除未被书目引用的分类，数据库外键作为并发兜底。"""
    category = require_row(db, Category, category_id)
    if db.scalar(select(func.count()).select_from(Book).where(Book.category_id == category_id)):
        raise HTTPException(409, "该分类下仍有图书，不能删除")
    db.delete(category)
    db.commit()
    return {"message": "分类已删除"}


@router.get("/books", tags=["图书管理"])
def list_books(q: str = "", category_id: int | None = None, active: bool | None = None, page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=100), user: User = Depends(current_user), db: Session = Depends(get_db)):
    """分页查询书目，读者仅能看到已上架图书。"""
    stmt = select(Book)
    if user.role == "reader":
        stmt = stmt.where(Book.active.is_(True))
    elif active is not None:
        stmt = stmt.where(Book.active == active)
    if category_id:
        stmt = stmt.where(Book.category_id == category_id)
    if q:
        stmt = stmt.where(or_(Book.title.contains(q), Book.author.contains(q), Book.isbn.contains(q)))
    return paginate(db, stmt.order_by(Book.id.desc()), page, page_size, book_data)


@router.get("/books/{book_id}", tags=["图书管理"])
def get_book(book_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """查看图书详细信息。"""
    book = require_row(db, Book, book_id)
    if user.role == "reader" and not book.active:
        raise HTTPException(404, "图书已下架")
    return book_data(book)


@router.post("/books", tags=["图书管理"])
def create_book(body: BookInput, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    """新建书目，初始可借数量等于总册数。"""
    require_row(db, Category, body.category_id)
    book = Book(**body.model_dump(), available_copies=body.total_copies)
    db.add(book)
    db.commit()
    db.refresh(book)
    return book_data(book)


@router.put("/books/{book_id}", tags=["图书管理"])
def edit_book(book_id: int, body: BookInput, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    """锁定书目后根据在借册数重算可借库存。"""
    book = db.scalar(select(Book).options(lazyload('*')).where(Book.id == book_id).with_for_update().execution_options(populate_existing=True))
    if book is None:
        raise HTTPException(404, "图书不存在")
    require_row(db, Category, body.category_id)
    borrowed = book.total_copies - book.available_copies
    if body.total_copies < borrowed:
        raise HTTPException(409, f"总册数不能小于当前在借册数 {borrowed}")
    for key, value in body.model_dump().items():
        setattr(book, key, value)
    book.available_copies = body.total_copies - borrowed
    db.commit()
    db.refresh(book)
    return book_data(book)


@router.delete("/books/{book_id}", tags=["图书管理"])
def delete_book(book_id: int, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    """没有借阅历史时删除，否则下架以保留借阅关联。"""
    book = db.scalar(select(Book).options(lazyload('*')).where(Book.id == book_id).with_for_update())
    if book is None:
        raise HTTPException(404, "图书不存在")
    history = db.scalar(select(Loan.id).where(Loan.book_id == book_id).limit(1).with_for_update())
    if history:
        book.active = False
        message = "图书存在借阅历史，已下架并保留记录"
    else:
        db.delete(book)
        message = "图书已删除"
    db.commit()
    return {"message": message}


def loan_query(user: User, q: str = "", status: str = "", overdue: bool = False, start_date: date | None = None, end_date: date | None = None):
    """列表与导出共用筛选和记录归属检查，按申请日期包含首尾两天。"""
    if start_date and end_date and start_date > end_date:
        raise HTTPException(400, "开始日期不能晚于结束日期")
    stmt = select(Loan).join(Book, Loan.book_id == Book.id).join(User, Loan.user_id == User.id)
    if user.role == "reader":
        stmt = stmt.where(Loan.user_id == user.id)
    if status:
        if status not in ("pending", "borrowed", "returned", "rejected", "cancelled"):
            raise HTTPException(400, "无效借阅状态")
        stmt = stmt.where(Loan.status == status)
    if overdue:
        stmt = stmt.where(Loan.status == "borrowed", Loan.due_at < datetime.now())
    if q:
        stmt = stmt.where(or_(Book.title.contains(q), User.name.contains(q), User.username.contains(q)))
    if start_date:
        stmt = stmt.where(Loan.applied_at >= datetime.combine(start_date, time.min))
    if end_date:
        stmt = stmt.where(Loan.applied_at <= datetime.combine(end_date, time.max))
    return stmt.order_by(Loan.id.desc())


@router.get("/loans", tags=["借阅管理"])
def list_loans(q: str = "", status: str = "", overdue: bool = False, start_date: date | None = None, end_date: date | None = None, page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=100), user: User = Depends(current_user), db: Session = Depends(get_db)):
    """按权限、状态和关键词分页查询借阅记录。"""
    return paginate(db, loan_query(user, q, status, overdue, start_date, end_date), page, page_size, loan_data)


@router.get("/loans/export", tags=["借阅管理"])
def export_loans(q: str = "", status: str = "", overdue: bool = False, start_date: date | None = None, end_date: date | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """导出当前筛选结果的全部记录，读者仅可导出本人记录。"""
    loans = db.scalars(loan_query(user, q, status, overdue, start_date, end_date).execution_options(yield_per=500))
    content = loan_workbook(loans)
    filename = quote(f"借阅记录-{datetime.now():%Y%m%d-%H%M%S}.xlsx")
    return Response(content, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f"attachment; filename=loans.xlsx; filename*=UTF-8''{filename}",
                             "Cache-Control": "no-store"})

@router.post("/loans", tags=["借阅管理"])
def create_loan(body: LoanInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """读者申请借阅一本图书。"""
    return loan_data(apply_loan(db, user, body.book_id))


@router.post("/loans/{loan_id}/actions", tags=["借阅管理"])
def act_on_loan(loan_id: int, body: LoanAction, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """执行受权限及状态机约束的借阅操作。"""
    return loan_data(change_loan(db, user, loan_id, body.action, body.reason))


@router.post("/uploads", tags=["文件上传"])
async def upload_cover(file: UploadFile = File(...), admin: User = Depends(admin_user)):
    """校验大小、声明类型及实际图像内容，重新编码封面后保存。"""
    content = await file.read(5 * 1024 * 1024 + 1)
    await file.close()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(400, "图片大小不能超过 5 MB")
    allowed = {"JPEG": ("image/jpeg", "jpg"), "PNG": ("image/png", "png"), "WEBP": ("image/webp", "webp")}
    try:
        with Image.open(BytesIO(content)) as image:
            if image.format not in allowed or allowed[image.format][0] != file.content_type:
                raise HTTPException(400, "仅支持真实的 JPEG、PNG、WebP 图片")
            if image.width * image.height > 20_000_000:
                raise HTTPException(400, "图片分辨率过大")
            image.load()
            filename = f"{uuid4().hex}.{allowed[image.format][1]}"
            # 重新编码以清除图片内不需要的元数据和附加内容。
            image.save(UPLOAD_DIR / filename, format=image.format)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise HTTPException(400, "图片内容无效或已损坏")
    return {"url": f"/uploads/{filename}"}
