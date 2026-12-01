"""FastAPI 入口：中间件、异常处理、静态资源及健康检查。"""
import logging
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from app.config import UPLOAD_DIR, settings
from app.database import engine, get_db
from app.routes import router
from app import statistics  # 注册首页统计路由。

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """启动时检查现有数据库，不创建或清空业务表。"""
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1 FROM users LIMIT 1"))
        logger.info("MySQL 连接正常：%s:%s/%s", settings.mysql_host, settings.mysql_port, settings.mysql_database)
    except SQLAlchemyError:
        logger.error("数据库连接或表检查失败，请核对 MySQL 地址、账号权限，并运行初始化脚本。")
    yield
    engine.dispose()


app = FastAPI(title="Python 图书管理系统", description="图书、读者与借阅管理接口", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")
app.include_router(router)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    """将请求验证错误统一为中文提示，并指出出错字段。"""
    fields = list(dict.fromkeys(str(error["loc"][-1]) for error in exc.errors()))
    return JSONResponse(status_code=422, content={"detail": "输入不符合要求，请检查：" + "、".join(fields)})


@app.exception_handler(IntegrityError)
async def integrity_error(request: Request, exc: IntegrityError):
    """将数据库约束冲突转换为中文业务提示。"""
    return JSONResponse(status_code=409, content={"detail": "数据冲突：账号、ISBN 或分类名称重复，或关联数据仍在使用"})


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    """数据库不可用时返回提示，不暴露内部信息。"""
    logger.error("数据库请求失败：%s", type(exc).__name__)
    return JSONResponse(status_code=503, content={"detail": "数据库暂不可用，请检查 MySQL 连接及初始化状态"})


@app.get("/api/health", tags=["系统状态"])
def health(db: Session = Depends(get_db)):
    """检查数据库连接及业务表是否就绪。"""
    db.execute(text("SELECT 1 FROM users LIMIT 1"))
    return {"status": "ok", "database": "connected"}
