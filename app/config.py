"""应用配置：全部通过环境变量覆盖，便于本地复现与测试。"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'lab_reserve.db'}")
# 生产环境必须通过环境变量注入；默认值仅用于本地开发。
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret-please-change-in-production")
SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", "86400"))

COOKIE_NAME = "lab_session"
RESERVATION_MAX_HOURS = float(os.getenv("RESERVATION_MAX_HOURS", "4"))
RESERVATION_MIN_MINUTES = int(os.getenv("RESERVATION_MIN_MINUTES", "30"))
RESERVATION_MAX_ACTIVE = int(os.getenv("RESERVATION_MAX_ACTIVE", "3"))
