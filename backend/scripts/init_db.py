"""读取 SQL 初始化数据库，仅向空库写入测试数据。"""
import sys
from pathlib import Path
import pymysql

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import settings


def main():
    """创建缺失表并导入初始数据，已有业务数据时拒绝覆盖。"""
    sql_dir = Path(__file__).resolve().parents[1] / "sql"
    try:
        if settings.mysql_database != "library_management":
            raise ValueError("初始化脚本要求 MYSQL_DATABASE=library_management")
        connection = pymysql.connect(host=settings.mysql_host, port=settings.mysql_port, user=settings.mysql_user,
                                     password=settings.mysql_password, charset="utf8mb4", connect_timeout=5)
        with connection:
            with connection.cursor() as cursor:
                for statement in (sql_dir / "schema.sql").read_text(encoding="utf-8").split(";"):
                    if statement.strip():
                        cursor.execute(statement)
                for table in ("users", "categories", "books", "loans"):
                    cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
                    if cursor.fetchone()[0]:
                        raise ValueError("数据库已有业务数据，已停止导入，未覆盖已有数据")
                for statement in (sql_dir / "seed.sql").read_text(encoding="utf-8").split(";"):
                    if statement.strip():
                        cursor.execute(statement)
            connection.commit()
        print("数据库初始化完成：1 个管理员、10 个读者、8 个分类、30 种图书及借阅记录。")
    except (pymysql.MySQLError, ValueError) as exc:
        print(f"初始化失败：{exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
