"""生成可直接在 MySQL 8 导入的中文演示数据 SQL。"""
from pathlib import Path

import json

CATALOG_PATH = Path(__file__).with_name("book_catalog.json")
BOOKS = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def validate_catalog():
    """在生成 SQL 前验证版本资料、ISBN 校验位及本地封面。"""
    from datetime import date

    seen = set()
    for book in BOOKS:
        isbn = book["isbn"]
        if len(isbn) != 13 or not isbn.isdigit() or isbn in seen:
            raise ValueError(f"ISBN 无效或重复：{isbn}")
        if sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(isbn)) % 10:
            raise ValueError(f"ISBN 校验位不正确：{isbn}")
        seen.add(isbn)
        date.fromisoformat(book["publish_date"])
        if not book["publisher"] or not book["author"] or not book["source"]:
            raise ValueError(f"书目资料不完整：{isbn}")
        cover = Path(__file__).resolve().parents[2] / book["cover"].lstrip("/")
        if not cover.is_file():
            raise ValueError(f"缺少封面：{cover}")


def quote(value):
    """转义固定演示文本中的 SQL 字符。"""
    return "'" + str(value).replace("'", "''") + "'"


def main():
    """生成真实版本书目及演示读者、相对日期借阅数据。"""
    validate_catalog()
    lines = ["-- 仅向空库导入，密码统一 123456。书目来源见 scripts/book_catalog.json，年月日期按当月 1 日入库。", "USE library_management;", "START TRANSACTION;"]
    lines.append("INSERT INTO users (id,username,password,name,role,phone,email) VALUES (1,'admin','123456','图书管理员','admin','','admin@example.com');")
    names = ["林知夏", "陈书言", "李明", "王悦", "赵晨", "刘雨桐", "周子涵", "吴思远", "徐安宁", "孙嘉禾"]
    for index, name in enumerate(names, 1):
        lines.append(f"INSERT INTO users (id,username,password,name,role,phone,email) VALUES ({index + 1},'reader{index:02d}','123456',{quote(name)},'reader','1380000{index:04d}','reader{index:02d}@example.com');")
    for index, name in enumerate(["文学小说", "计算机技术", "历史文化", "自然科学", "经济管理", "艺术设计", "哲学社科", "心理成长"], 1):
        lines.append(f"INSERT INTO categories (id,name,description) VALUES ({index},{quote(name)},{quote('探索' + name + '领域的经典与新知')});")
    for book in BOOKS:
        fields = ("id", "title", "isbn", "author", "publisher", "publish_date", "category_id", "description", "cover")
        values = ",".join(quote(book[key]) for key in fields)
        lines.append(f"INSERT INTO books ({','.join(fields)},total_copies,available_copies) VALUES ({values},5,5);")
    # 历史归还记录覆盖近六个月，借期均为 30 天。
    for month in range(6):
        for offset in range(4):
            book_id = month * 4 + offset + 1
            user_id = (month + offset) % 10 + 2
            borrowed = f"DATE_SUB(DATE_SUB(NOW(), INTERVAL {month} MONTH), INTERVAL {offset + 10} DAY)"
            lines.append(f"INSERT INTO loans (user_id,book_id,status,applied_at,borrowed_at,due_at,returned_at,approved_by) VALUES ({user_id},{book_id},'returned',DATE_SUB({borrowed},INTERVAL 1 DAY),{borrowed},DATE_ADD({borrowed},INTERVAL 30 DAY),DATE_ADD({borrowed},INTERVAL 5 DAY),1);")
    for index, days in enumerate([35, 32, 20, 15, 8, 2], 1):
        lines.append(f"INSERT INTO loans (user_id,book_id,status,applied_at,borrowed_at,due_at,approved_by) VALUES ({index + 1},{index},'borrowed',DATE_SUB(NOW(),INTERVAL {days + 1} DAY),DATE_SUB(NOW(),INTERVAL {days} DAY),DATE_ADD(DATE_SUB(NOW(),INTERVAL {days} DAY),INTERVAL 30 DAY),1);")
    for user_id, book_id, status in [(2, 7, "pending"), (3, 8, "pending"), (4, 9, "pending"), (5, 10, "pending"), (2, 11, "cancelled"), (3, 12, "rejected")]:
        reason = "读者资料需要补充，请联系管理员" if status == "rejected" else ""
        approved = "1" if status == "rejected" else "NULL"
        lines.append(f"INSERT INTO loans (user_id,book_id,status,applied_at,reject_reason,approved_by) VALUES ({user_id},{book_id},'{status}',DATE_SUB(NOW(),INTERVAL 1 DAY),{quote(reason)},{approved});")
    lines.append("UPDATE books SET available_copies=total_copies-(SELECT COUNT(*) FROM loans WHERE loans.book_id=books.id AND loans.status='borrowed');")
    lines.append("COMMIT;")
    (Path(__file__).resolve().parents[1] / "sql" / "seed.sql").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("seed.sql 已生成")


if __name__ == "__main__":
    main()
