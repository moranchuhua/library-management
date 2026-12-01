"""使用独立 SQLite 与 MySQL 测试库验证 Excel 导出范围、权限及文件内容。"""
from datetime import datetime, timedelta
from io import BytesIO

import pytest
from openpyxl import load_workbook
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from main import app
from app.database import Base, get_db
from app.models import Book, Category, Loan, User


@pytest.fixture(params=["sqlite", "mysql"])
def export_env(request, tmp_path):
    """MySQL 验证实际数据库，SQLite 支持离线验证导出查询。"""
    if request.param == "mysql":
        yield request.getfixturevalue("env")
        return
    engine = create_engine(f"sqlite:///{(tmp_path / 'export.db').as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
        db.add(User(id=1, username="admin", password="123456", name="管理员", role="admin"))
        for index in (2, 3):
            db.add(User(id=index, username=f"reader{index - 1:02d}", password="123456", name=f"读者{index}", role="reader"))
        db.add(Category(id=1, name="测试分类"))
        db.flush()
        for index in (1, 2, 3):
            db.add(Book(id=index, title=f"测试图书{index}", isbn=f"TEST{index:09d}", author="作者", category_id=1))
        db.commit()

    def override_db():
        with factory() as db:
            yield db

    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    try:
        tokens = {}
        for name in ("admin", "reader01", "reader02"):
            result = client.post("/api/auth/login", json={"username": name, "password": "123456"})
            assert result.status_code == 200, result.text
            tokens[name] = {"Authorization": "Bearer " + result.json()["token"]}
        yield client, tokens, factory
    finally:
        client.close()
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous
        engine.dispose()


def export_sheet(client, headers, **params):
    response = client.get("/api/loans/export", headers=headers, params=params)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert "filename*=UTF-8''" in response.headers["content-disposition"]
    assert response.headers["cache-control"] == "no-store"
    workbook = load_workbook(BytesIO(response.content))
    return workbook.active


def test_export_all_pages_and_excel_types(export_env):
    client, tokens, factory = export_env
    applied = datetime(2026, 1, 2, 10, 30)
    with factory() as db:
        book = db.get(Book, 1)
        book.title = '=HYPERLINK("https://example.com")'
        book.isbn = "0012345678901"
        db.get(User, 2).name = "#N/A"
        db.add_all([Loan(user_id=2, book_id=1, status="rejected", applied_at=applied,
                         reject_reason="=1+1") for _ in range(105)])
        db.add_all([Loan(user_id=2, book_id=1, status="returned", applied_at=outside)
                    for outside in (datetime(2026, 1, 1, 23, 59, 59), datetime(2026, 1, 3))])
        db.commit()
    params = {"start_date": "2026-01-02", "end_date": "2026-01-02"}
    listed = client.get("/api/loans", headers=tokens["admin"], params={**params, "page_size": 10}).json()
    assert len(listed["items"]) == 10 and listed["total"] == 105
    sheet = export_sheet(client, tokens["admin"], **params)
    assert sheet.title == "借阅记录" and sheet.max_row == 106
    assert sheet["A2"].value == listed["items"][0]["id"]
    assert sheet["A106"].value < sheet["A2"].value
    assert sheet["C2"].value == "0012345678901" and sheet["C2"].data_type == "s"
    assert sheet["D2"].value == "#N/A" and sheet["D2"].data_type == "s"
    assert sheet["B2"].data_type == sheet["K2"].data_type == "s"
    assert sheet["K2"].value == "=1+1"
    assert sheet["F2"].value == applied and sheet["F2"].is_date
    assert sheet["G2"].value is None and sheet["J2"].value == "已驳回"
    assert sheet.freeze_panes == "A2" and sheet.auto_filter.ref == "A1:K106"


@pytest.mark.parametrize("params", [
    {}, {"q": "测试图书1"}, {"q": "读者2"}, {"q": "reader02"},
    {"status": "borrowed"}, {"status": "returned"}, {"status": "pending"},
    {"status": "rejected"}, {"status": "cancelled"}, {"overdue": True},
    {"q": "测试图书1", "status": "borrowed", "overdue": True},
    {"status": "returned", "overdue": True}, {"q": "无匹配结果"},
])
def test_export_filters_and_reader_isolation(export_env, params):
    client, tokens, factory = export_env
    now = datetime.now().replace(microsecond=0)
    with factory() as db:
        db.add_all([
            Loan(user_id=2, book_id=1, status="borrowed", borrowed_at=now - timedelta(days=31), due_at=now - timedelta(days=1)),
            Loan(user_id=3, book_id=1, status="borrowed", borrowed_at=now, due_at=now + timedelta(days=30)),
            Loan(user_id=2, book_id=2, status="returned", borrowed_at=now - timedelta(days=2), due_at=now + timedelta(days=28), returned_at=now),
            Loan(user_id=3, book_id=2, status="pending"),
            Loan(user_id=2, book_id=3, status="rejected", reject_reason="测试原因"),
            Loan(user_id=3, book_id=3, status="cancelled"),
        ])
        db.commit()
    for actor in ("admin", "reader01", "reader02"):
        expected = client.get("/api/loans", headers=tokens[actor], params=params).json()["items"]
        sheet = export_sheet(client, tokens[actor], **params)
        rows = list(sheet.iter_rows(min_row=2, values_only=True))
        assert [row[0] for row in rows] == [loan["id"] for loan in expected]
        if actor != "admin":
            assert all(row[4] == actor for row in rows)
        for row, loan in zip(rows, expected):
            assert row[9] == ("已逾期" if loan["overdue"] else {
                "pending": "待审批", "borrowed": "借阅中", "returned": "已归还",
                "rejected": "已驳回", "cancelled": "已取消",
            }[loan["status"]])
    assert sheet["A1"].value == "记录编号"


def test_export_authentication_and_invalid_status(export_env):
    client, tokens, factory = export_env
    assert client.get("/api/loans/export").status_code == 401
    assert client.get("/api/loans/export", headers={"Authorization": "Bearer invalid"}).status_code == 401
    assert client.get("/api/loans/export", headers=tokens["admin"], params={"status": "invalid"}).status_code == 400
    with factory() as db:
        db.get(User, 2).active = False
        db.commit()
    assert client.get("/api/loans/export", headers=tokens["reader01"]).status_code == 401


@pytest.mark.parametrize("params,indices", [
    ({}, [4, 3, 2, 1, 0]),
    ({"start_date": "2026-01-02"}, [4, 3, 2, 1]),
    ({"end_date": "2026-01-02"}, [2, 1, 0]),
    ({"start_date": "2026-01-02", "end_date": "2026-01-03"}, [3, 2, 1]),
    ({"start_date": "2026-01-02", "end_date": "2026-01-02"}, [2, 1]),
    ({"start_date": "2026-01-03", "end_date": "2026-01-03"}, [3]),
    ({"start_date": "2026-01-02", "end_date": "2026-01-03", "q": "测试图书1"}, [3, 1]),
    ({"start_date": "2026-01-02", "end_date": "2026-01-03", "status": "borrowed", "overdue": True}, [3]),
    ({"end_date": "2025-12-31"}, []),
])
def test_date_range_list_and_export(export_env, params, indices):
    """包含开始零点和结束当天最后一秒，排除次日零点，且保持角色隔离。"""
    client, tokens, factory = export_env
    dates = [datetime(2026, 1, 1, 23, 59, 59), datetime(2026, 1, 2),
             datetime(2026, 1, 2, 12), datetime(2026, 1, 3, 23, 59, 59), datetime(2026, 1, 4)]
    with factory() as db:
        loans = [Loan(user_id=3 if index == 2 else 2, book_id=2 if index == 2 else 1,
                      status="borrowed" if index == 3 else "returned", applied_at=applied,
                      due_at=datetime.now() - timedelta(days=1) if index == 3 else None)
                 for index, applied in enumerate(dates)]
        db.add_all(loans)
        db.commit()
        ids = [loan.id for loan in loans]
    for actor in ("admin", "reader01", "reader02"):
        expected = [ids[index] for index in indices
                    if actor == "admin" or (index == 2) == (actor == "reader02")]
        response = client.get("/api/loans", headers=tokens[actor], params=params)
        assert response.status_code == 200, response.text
        assert response.json()["total"] == len(expected)
        assert [loan["id"] for loan in response.json()["items"]] == expected
        sheet = export_sheet(client, tokens[actor], **params)
        assert [row[0] for row in sheet.iter_rows(min_row=2, values_only=True)] == expected


@pytest.mark.parametrize("params,code", [
    ({"start_date": "2026-01-03", "end_date": "2026-01-02"}, 400),
    ({"start_date": "invalid"}, 422),
    ({"end_date": "2026-02-30"}, 422),
])
def test_date_range_validation(export_env, params, code):
    client, tokens, _ = export_env
    for path in ("/api/loans", "/api/loans/export"):
        response = client.get(path, headers=tokens["admin"], params=params)
        assert response.status_code == code, response.text
        if code == 400:
            assert response.json()["detail"] == "开始日期不能晚于结束日期"
