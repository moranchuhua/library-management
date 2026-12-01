"""统一读取环境变量，并定位项目资源目录。"""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]
UPLOAD_DIR = ROOT_DIR / "uploads"


class Settings(BaseSettings):
    """数据库、认证及跨域配置，支持 backend/.env 覆盖。"""

    mysql_host: str = "10.80.31.1"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = ""
    mysql_database: str = "library_management"
    jwt_secret: str = "library-management-graduation-demo-change-in-production"
    jwt_expire_hours: int = 8
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    model_config = SettingsConfigDict(env_file=ROOT_DIR / "backend" / ".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
