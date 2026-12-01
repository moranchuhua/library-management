-- MySQL 8 建库建表，不删除已有数据。
CREATE DATABASE IF NOT EXISTS library_management CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE library_management;
CREATE TABLE IF NOT EXISTS users (
 id INT PRIMARY KEY AUTO_INCREMENT,
 username VARCHAR(50) NOT NULL UNIQUE COMMENT '登录账号',
 password VARCHAR(128) NOT NULL COMMENT '演示要求使用明文密码',
 name VARCHAR(50) NOT NULL,
 role VARCHAR(20) NOT NULL DEFAULT 'reader',
 phone VARCHAR(30) NOT NULL DEFAULT '',
 email VARCHAR(100) NOT NULL DEFAULT '',
 active BOOLEAN NOT NULL DEFAULT TRUE,
 created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CONSTRAINT ck_user_role CHECK (role IN ('admin', 'reader'))
) ENGINE=InnoDB COMMENT='用户账号';
CREATE TABLE IF NOT EXISTS categories (
 id INT PRIMARY KEY AUTO_INCREMENT,
 name VARCHAR(50) NOT NULL UNIQUE,
 description VARCHAR(255) NOT NULL DEFAULT ''
) ENGINE=InnoDB COMMENT='图书分类';
CREATE TABLE IF NOT EXISTS books (
 id INT PRIMARY KEY AUTO_INCREMENT,
 title VARCHAR(200) NOT NULL,
 isbn VARCHAR(30) NOT NULL UNIQUE,
 author VARCHAR(100) NOT NULL,
 publisher VARCHAR(100) NOT NULL DEFAULT '',
 publish_date DATE NULL,
 category_id INT NOT NULL,
 cover VARCHAR(255) NOT NULL DEFAULT '',
 description TEXT NOT NULL,
 total_copies INT NOT NULL DEFAULT 1,
 available_copies INT NOT NULL DEFAULT 1,
 active BOOLEAN NOT NULL DEFAULT TRUE,
 created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CONSTRAINT fk_book_category FOREIGN KEY (category_id) REFERENCES categories(id),
 CONSTRAINT ck_book_copies CHECK (total_copies >= 1 AND available_copies >= 0 AND available_copies <= total_copies)
) ENGINE=InnoDB COMMENT='图书书目与库存';
CREATE TABLE IF NOT EXISTS loans (
 id INT PRIMARY KEY AUTO_INCREMENT,
 user_id INT NOT NULL,
 book_id INT NOT NULL,
 status VARCHAR(20) NOT NULL DEFAULT 'pending',
 applied_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 borrowed_at DATETIME NULL,
 due_at DATETIME NULL,
 returned_at DATETIME NULL,
 approved_by INT NULL,
 reject_reason VARCHAR(255) NOT NULL DEFAULT '',
 INDEX ix_loans_user_id (user_id),
 INDEX ix_loans_book_id (book_id),
 INDEX ix_loans_status (status),
 INDEX ix_loans_borrowed_at (borrowed_at),
 INDEX ix_loans_due_at (status, due_at),
 CONSTRAINT fk_loan_user FOREIGN KEY (user_id) REFERENCES users(id),
 CONSTRAINT fk_loan_book FOREIGN KEY (book_id) REFERENCES books(id),
 CONSTRAINT fk_loan_admin FOREIGN KEY (approved_by) REFERENCES users(id),
 CONSTRAINT ck_loan_status CHECK (status IN ('pending', 'borrowed', 'returned', 'rejected', 'cancelled'))
) ENGINE=InnoDB COMMENT='借阅申请与历史记录';
