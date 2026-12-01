"""创建 MySQL 连接及请求级数据库会话。"""

from sqlalchemy import URL, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from .config import settings

database_url = URL.create(
    "mysql+pymysql", username=settings.mysql_user, password=settings.mysql_password,
    host=settings.mysql_host, port=settings.mysql_port, database=settings.mysql_database,
    query={"charset": "utf8mb4"},
)
# 读已提交配合显式行锁：既保护库存，也避免不同读者申请时的范围间隙锁冲突。
engine = create_engine(database_url, pool_pre_ping=True, isolation_level="READ COMMITTED", connect_args={"connect_timeout": 5})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """所有 ORM 模型的公共基类。"""


def get_db():
    """每个请求使用独立会话，结束或失败时释放连接并回滚未提交事务。"""
    with SessionLocal() as db:
        yield db
