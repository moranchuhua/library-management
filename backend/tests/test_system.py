"""认证、业务闭环、约束与真实 MySQL 并发集成测试。"""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from threading import Barrier

import pytest
from PIL import Image
from pydantic import ValidationError
from sqlalchemy import func, select, text

from app.config import UPLOAD_DIR
from app.models import Book, Loan, User
from app.schemas import BookInput


def apply(client, headers, book=1):
    """创建申请并断言成功。"""
    result = client.post('/api/loans', headers=headers, json={"book_id": book})
    assert result.status_code == 200, result.text
    return result.json()['id']


def action(client, headers, loan, value, reason=''):
    """调用借阅状态转换接口。"""
    return client.post(f'/api/loans/{loan}/actions', headers=headers, json={"action": value, "reason": reason})


def test_auth_and_permissions(env):
    """拒绝无令牌、错误密码、伪造令牌和读者管理权限越界。"""
    client, tokens, _ = env
    assert client.get('/api/books').status_code == 401
    assert client.post('/api/auth/login', json={"username": "admin", "password": "wrong"}).status_code == 401
    assert client.get('/api/books', headers={"Authorization": "Bearer invalid"}).status_code == 401
    for path in ('/api/users',):
        assert client.get(path, headers=tokens['reader01']).status_code == 403
    assert 'password' not in client.get('/api/auth/me', headers=tokens['admin']).json()
    assert client.post('/api/users', headers=tokens['reader01'], json={"username": "newuser", "name": "新读者"}).status_code == 403


def test_borrow_return_and_idempotence(env):
    """审批扣库存，归还恢复库存，重复操作不重复修改数量。"""
    client, tokens, factory = env
    loan = apply(client, tokens['reader01'])
    assert client.get('/api/books/1', headers=tokens['admin']).json()['available_copies'] == 2
    result = action(client, tokens['admin'], loan, 'approve')
    assert result.status_code == 200, result.text
    data = result.json()
    assert (datetime.fromisoformat(data['due_at']) - datetime.fromisoformat(data['borrowed_at'])).days == 30
    assert action(client, tokens['admin'], loan, 'approve').status_code == 409
    with factory() as db:
        assert db.get(Book, 1).available_copies == 1
    assert action(client, tokens['reader01'], loan, 'return').status_code == 403
    assert action(client, tokens['admin'], loan, 'return').status_code == 200
    assert action(client, tokens['admin'], loan, 'return').status_code == 409
    with factory() as db:
        assert db.get(Book, 1).available_copies == 2


def test_duplicate_and_quota(env):
    """重复申请和超过五个名额均被拒绝，取消后释放名额。"""
    client, tokens, _ = env
    first = apply(client, tokens['reader01'])
    assert client.post('/api/loans', headers=tokens['reader01'], json={"book_id": 1}).status_code == 409
    for book in range(2, 6):
        apply(client, tokens['reader01'], book)
    assert client.post('/api/loans', headers=tokens['reader01'], json={"book_id": 6}).status_code == 409
    assert action(client, tokens['reader01'], first, 'cancel').status_code == 200
    apply(client, tokens['reader01'], 6)


def test_cancel_reject_and_isolation(env):
    """读者不能取消他人申请、审批申请或读取他人借阅记录。"""
    client, tokens, _ = env
    loan = apply(client, tokens['reader01'])
    assert action(client, tokens['reader02'], loan, 'cancel').status_code == 403
    assert action(client, tokens['reader01'], loan, 'approve').status_code == 403
    assert client.get('/api/loans', headers=tokens['reader02']).json()['total'] == 0
    assert action(client, tokens['admin'], loan, 'reject').status_code == 400
    assert action(client, tokens['admin'], loan, 'reject', '资料待完善').status_code == 200
    assert action(client, tokens['reader01'], loan, 'cancel').status_code == 409
    assert client.get('/api/loans', headers=tokens['reader01']).json()['items'][0]['reject_reason'] == '资料待完善'
    apply(client, tokens['reader01'])


def test_inventory_shortage(env):
    """待审批不预占库存，库存不足时保留申请，零库存禁止新申请。"""
    client, tokens, factory = env
    with factory() as db:
        book = db.get(Book, 1); book.total_copies = book.available_copies = 1; db.commit()
    first = apply(client, tokens['reader01'])
    second = apply(client, tokens['reader02'])
    assert action(client, tokens['admin'], first, 'approve').status_code == 200
    assert action(client, tokens['admin'], second, 'approve').status_code == 409
    assert client.post('/api/loans', headers=tokens['reader03'], json={"book_id": 1}).status_code == 409
    with factory() as db:
        assert db.get(Loan, second).status == 'pending'


def test_disabled_account_and_return(env):
    """停用立即阻止旧令牌和新登录，但管理员仍可归还其图书。"""
    client, tokens, factory = env
    loan = apply(client, tokens['reader01'])
    assert action(client, tokens['admin'], loan, 'approve').status_code == 200
    with factory() as db:
        db.get(User, 2).active = False; db.commit()
    assert client.get('/api/auth/me', headers=tokens['reader01']).status_code == 401
    assert client.post('/api/auth/login', json={"username": "reader01", "password": "123456"}).status_code == 403
    assert action(client, tokens['admin'], loan, 'return').status_code == 200


def test_book_edit_deletion_and_categories(env):
    """库存调整不可少于在借数，历史书目下架，关联分类不能删除。"""
    client, tokens, _ = env
    for name in ('reader01', 'reader02'):
        assert action(client, tokens['admin'], apply(client, tokens[name]), 'approve').status_code == 200
    body = {"title": "更新图书", "isbn": "TEST000000001", "author": "作者", "category_id": 1, "total_copies": 1}
    assert client.put('/api/books/1', headers=tokens['admin'], json=body).status_code == 409
    body['total_copies'] = 3
    assert client.put('/api/books/1', headers=tokens['admin'], json=body).json()['available_copies'] == 1
    assert client.delete('/api/categories/1', headers=tokens['admin']).status_code == 409
    assert client.delete('/api/books/1', headers=tokens['admin']).status_code == 200
    assert client.get('/api/books/1', headers=tokens['reader01']).status_code == 404
    assert client.get('/api/books/1', headers=tokens['admin']).json()['active'] is False
    assert client.delete('/api/books/10', headers=tokens['admin']).status_code == 200
    assert client.get('/api/books/10', headers=tokens['admin']).status_code == 404


def test_overdue_statistics_and_filters(env):
    """逾期动态计算，首页与记录筛选一致，读者统计隔离。"""
    client, tokens, factory = env
    loan = apply(client, tokens['reader01'])
    assert action(client, tokens['admin'], loan, 'approve').status_code == 200
    with factory() as db:
        db.get(Loan, loan).due_at = datetime.now() - timedelta(days=1); db.commit()
    result = client.get('/api/statistics', headers=tokens['reader01'])
    assert result.status_code == 200, result.text
    assert result.json()['counts']['overdue'] == 1
    assert len(result.json()['trend']) == 6
    assert client.get('/api/statistics', headers=tokens['reader02']).json()['counts']['borrowed'] == 0
    assert client.get('/api/loans?overdue=true', headers=tokens['admin']).json()['total'] == 1
    assert client.get('/api/books?q=测试图书1&page_size=1', headers=tokens['admin']).json()['total'] == 2
    assert client.get('/api/loans?status=invalid', headers=tokens['admin']).status_code == 400
    assert client.get('/api/books?page=0', headers=tokens['admin']).status_code == 422


def test_profile_password_and_reader_management(env):
    """本人资料与密码维护，以及管理员创建、编辑和重置读者密码。"""
    client, tokens, _ = env
    result = client.put('/api/auth/profile', headers=tokens['reader01'], json={"name": "新姓名", "phone": "13900000000", "email": "test@example.com"})
    assert result.json()['name'] == '新姓名'
    assert client.put('/api/auth/password', headers=tokens['reader01'], json={"old_password": "wrong", "new_password": "654321"}).status_code == 400
    assert client.put('/api/auth/password', headers=tokens['reader01'], json={"old_password": "123456", "new_password": "654321"}).status_code == 200
    assert client.post('/api/auth/login', json={"username": "reader01", "password": "654321"}).status_code == 200
    assert client.post('/api/users/2/reset-password', headers=tokens['admin']).status_code == 200
    body = {"username": "new_reader", "name": "新读者"}
    result = client.post('/api/users', headers=tokens['admin'], json=body)
    assert result.status_code == 200, result.text
    user_id = result.json()['id']
    assert client.post('/api/users', headers=tokens['admin'], json=body).status_code == 409
    body['active'] = False
    assert client.put(f'/api/users/{user_id}', headers=tokens['admin'], json=body).status_code == 200
    assert client.get('/api/users?q=new_reader', headers=tokens['admin']).json()['total'] == 1


def test_category_crud_and_constraints(env):
    """分类支持增改删，重复名称返回冲突提示。"""
    client, tokens, _ = env
    result = client.post('/api/categories', headers=tokens['admin'], json={"name": "新分类"})
    assert result.status_code == 200
    category_id = result.json()['id']
    assert client.post('/api/categories', headers=tokens['admin'], json={"name": "新分类"}).status_code == 409
    assert client.put(f'/api/categories/{category_id}', headers=tokens['admin'], json={"name": "更新分类"}).status_code == 200
    assert client.delete(f'/api/categories/{category_id}', headers=tokens['admin']).status_code == 200


def test_upload_content_size_and_permissions(env):
    """上传限制覆盖权限、伪装图片、超大文件和正常图片。"""
    client, tokens, _ = env
    fake = {"file": ('fake.png', b'not a real image', 'image/png')}
    assert client.post('/api/uploads', headers=tokens['reader01'], files=fake).status_code == 403
    assert client.post('/api/uploads', headers=tokens['admin'], files=fake).status_code == 400
    assert client.post('/api/uploads', headers=tokens['admin'], files={"file": ('large.png', b'x' * (5 * 1024 * 1024 + 1), 'image/png')}).status_code == 400
    image = BytesIO(); Image.new('RGB', (20, 30), 'teal').save(image, format='PNG')
    result = client.post('/api/uploads', headers=tokens['admin'], files={"file": ('cover.png', image.getvalue(), 'image/png')})
    assert result.status_code == 200, result.text
    url = result.json()['url']
    try:
        assert client.get(url).status_code == 200
    finally:
        (UPLOAD_DIR / Path(url).name).unlink(missing_ok=True)


def test_concurrent_approval_inventory(env):
    """两个读者争用最后一本库存，只有一次审批成功。"""
    client, tokens, factory = env
    with factory() as db:
        book = db.get(Book, 1); book.total_copies = book.available_copies = 1; db.commit()
    loans = [apply(client, tokens[name]) for name in ('reader01', 'reader02')]
    barrier = Barrier(2)

    def approve(loan):
        """同时发起审批请求以验证 MySQL 行锁。"""
        barrier.wait(timeout=10)
        return action(client, tokens['admin'], loan, 'approve').status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(approve, loans)) == [200, 409]
    with factory() as db:
        assert db.get(Book, 1).available_copies == 0
        assert db.scalar(select(func.count()).select_from(Loan).where(Loan.status == 'borrowed')) == 1


def test_concurrent_personal_quota(env):
    """读者已有四个申请时并发提交两本书，只允许新增一本。"""
    client, tokens, factory = env
    for book in range(1, 5):
        apply(client, tokens['reader01'], book)
    barrier = Barrier(2)

    def submit(book):
        """同时申请不同图书，验证读者行锁保护个人名额。"""
        barrier.wait(timeout=10)
        return client.post('/api/loans', headers=tokens['reader01'], json={"book_id": book}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(submit, (5, 6))) == [200, 409]
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Loan).where(Loan.user_id == 2)) == 5


def test_concurrent_duplicate_return(env):
    """并发归还同一记录，仅恢复一次库存。"""
    client, tokens, factory = env
    loan = apply(client, tokens['reader01'])
    assert action(client, tokens['admin'], loan, 'approve').status_code == 200
    barrier = Barrier(2)

    def return_book(_):
        """同时归还同一记录以验证状态锁。"""
        barrier.wait(timeout=10)
        return action(client, tokens['admin'], loan, 'return').status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(return_book, range(2))) == [200, 409]
    with factory() as db:
        assert db.get(Book, 1).available_copies == 2


def test_concurrent_different_readers_and_books(env):
    """不同读者同时申请不同图书都应成功，不能受到空申请范围的间隙锁影响。"""
    client, tokens, _ = env
    barrier = Barrier(4)

    def submit(index):
        """并行提交不同读者的独立申请。"""
        barrier.wait(timeout=10)
        return client.post('/api/loans', headers=tokens[f'reader{index:02d}'], json={"book_id": index}).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(submit, range(1, 5))) == [200, 200, 200, 200]


def test_concurrent_duplicate_application(env):
    """同一读者同时申请相同图书，数据库中只保留一个待审批申请。"""
    client, tokens, factory = env
    barrier = Barrier(2)

    def submit(_):
        """并行提交同一书目的重复申请。"""
        barrier.wait(timeout=10)
        return client.post('/api/loans', headers=tokens['reader01'], json={"book_id": 1}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(submit, range(2))) == [200, 409]
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Loan).where(Loan.user_id == 2, Loan.book_id == 1)) == 1


def test_seed_sql_is_consistent(env, test_engine):
    """在独立空测试库执行交付的初始 SQL，验证数据量、状态和库存。"""
    client, tokens, _ = env
    seed = (Path(__file__).resolve().parents[1] / 'sql/seed.sql').read_text(encoding='utf-8').replace('library_management', test_engine.url.database)
    with test_engine.begin() as connection:
        for table in ('loans', 'books', 'categories', 'users'):
            connection.execute(text(f'DELETE FROM {table}'))
        for statement in seed.split(';'):
            if statement.strip():
                connection.execute(text(statement))
        assert connection.execute(text('SELECT COUNT(*) FROM books')).scalar() == 30
        assert connection.execute(text('SELECT COUNT(*) FROM users')).scalar() == 11
        assert connection.execute(text('SELECT COUNT(*) FROM categories')).scalar() == 8
        assert connection.execute(text('SELECT COUNT(DISTINCT status) FROM loans')).scalar() == 5
        assert connection.execute(text("SELECT COUNT(*) FROM books b WHERE b.available_copies <> b.total_copies-(SELECT COUNT(*) FROM loans l WHERE l.book_id=b.id AND l.status='borrowed')")).scalar() == 0

    # 按真实版本核对初始化内容，并复现管理员保留原封面编辑保存的请求。
    catalog = json.loads((Path(__file__).resolve().parents[1] / 'scripts/book_catalog.json').read_text(encoding='utf-8'))
    assert len(catalog) == 30
    assert len({book['isbn'] for book in catalog}) == len(catalog)
    for expected in catalog:
        isbn = expected['isbn']
        assert len(isbn) == 13 and isbn.isdigit()
        assert sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(isbn)) % 10 == 0
        with Image.open(UPLOAD_DIR / 'book-covers' / f'{isbn}.jpg') as image:
            image.verify()
        response = client.get(f"/api/books/{expected['id']}", headers=tokens['admin'])
        assert response.status_code == 200, response.text
        actual = response.json()
        for key in ('title', 'isbn', 'author', 'publisher', 'publish_date', 'category_id', 'description', 'cover'):
            assert actual[key] == expected[key], (expected['id'], key)
        cover = client.get(actual['cover'])
        assert cover.status_code == 200
        assert cover.headers['content-type'] == 'image/jpeg'
        payload = {key: actual[key] for key in BookInput.model_fields}
        saved = client.put(f"/api/books/{expected['id']}", headers=tokens['admin'], json=payload)
        assert saved.status_code == 200, saved.text
        assert saved.json()['cover'] == expected['cover']
        assert saved.json()['available_copies'] == actual['available_copies']


def test_cover_paths_reject_external_and_traversal():
    """新馆藏封面与原上传路径可保存，外站和目录穿越仍被拒绝。"""
    payload = dict(title='封面校验', isbn='9787506365437', author='余华', category_id=1)
    valid = ['', '/uploads/book-covers/9787506365437.jpg']
    valid.extend(f"/uploads/{'a' * 32}.{ext}" for ext in ('jpg', 'png', 'webp'))
    for cover in valid:
        assert BookInput(**payload, cover=cover).cover == cover
    invalid = [
        'https://example.com/cover.jpg', '//example.com/cover.jpg',
        '/uploads/book-covers/../secret.jpg', '/uploads/../secret.jpg',
        '/uploads/book-covers/%2e%2e/secret.jpg', '/uploads/book-covers/123.jpg',
        '/uploads/book-covers/9787506365437.jpg/extra', '/uploads/arbitrary.jpg',
        '/uploads/book-covers/9787506365437.svg',
    ]
    for cover in invalid:
        with pytest.raises(ValidationError):
            BookInput(**payload, cover=cover)
