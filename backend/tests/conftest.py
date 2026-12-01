"""在真实 MySQL 的随机独立测试库执行测试，不修改正式演示库。"""
import sys
from pathlib import Path
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import app
from app.database import database_url, get_db
from app.models import Book, Category, User


@pytest.fixture(scope="session")
def test_engine():
    """创建专用随机库，直接执行交付的建表 SQL，结束后仅删除该测试库。"""
    name = "library_test_" + uuid4().hex[:12]
    server = create_engine(database_url.set(database=None), connect_args={"connect_timeout": 5})
    schema = (Path(__file__).resolve().parents[1] / "sql/schema.sql").read_text(encoding="utf-8").replace("library_management", name)
    with server.connect() as connection:
        for statement in schema.split(";"):
            if statement.strip():
                connection.execute(text(statement))
        connection.commit()
    engine = create_engine(database_url.set(database=name), pool_size=12, max_overflow=10, pool_pre_ping=True, isolation_level="READ COMMITTED")
    yield engine
    engine.dispose()
    # 名称完全由固定前缀和 UUID 生成，绝不接收外部数据库名称。
    with server.connect() as connection:
        connection.execute(text(f"DROP DATABASE `{name}`"))
        connection.commit()
    server.dispose()


@pytest.fixture()
def env(test_engine):
    """每个场景重置独立测试库，并替换请求依赖为测试会话。"""
    factory = sessionmaker(bind=test_engine, expire_on_commit=False, autoflush=False)
    with test_engine.begin() as connection:
        for table in ("loans", "books", "categories", "users"):
            connection.execute(text(f"DELETE FROM {table}"))
    with factory() as db:
        db.add(User(id=1, username="admin", password="123456", name="管理员", role="admin"))
        for index in range(2, 12):
            db.add(User(id=index, username=f"reader{index - 1:02d}", password="123456", name=f"读者{index}", role="reader"))
        db.add(Category(id=1, name="测试分类", description=""))
        db.flush()
        for index in range(1, 11):
            db.add(Book(id=index, title=f"测试图书{index}", isbn=f"TEST{index:09d}", author="测试作者", category_id=1, total_copies=2, available_copies=2))
        db.commit()

    def override_db():
        """每个并发请求使用独立 MySQL 连接和事务。"""
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    tokens = {}
    for name in ("admin", "reader01", "reader02", "reader03", "reader04", "reader05", "reader06"):
        result = client.post("/api/auth/login", json={"username": name, "password": "123456"})
        assert result.status_code == 200, result.text
        tokens[name] = {"Authorization": "Bearer " + result.json()["token"]}
    yield client, tokens, factory
    client.close()
    app.dependency_overrides.clear()
