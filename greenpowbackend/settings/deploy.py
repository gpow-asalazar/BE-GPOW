import os

from .staging import *


def csv_env(name, default=""):
    return [value.strip() for value in os.getenv(name, default).split(",") if value.strip()]


DEBUG = False
ALLOWED_HOSTS = csv_env("ALLOWED_HOSTS", "184-107-171-12.sslip.io")
CORS_ALLOWED_ORIGINS = csv_env(
    "CORS_ALLOWED_ORIGINS", "https://184-107-171-12.sslip.io"
)
CSRF_TRUSTED_ORIGINS = csv_env(
    "CSRF_TRUSTED_ORIGINS", "https://184-107-171-12.sslip.io"
)

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

