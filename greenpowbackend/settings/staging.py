import os
import environ
from .base import *

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
# reading .env file
environ.Env.read_env()

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

ALLOWED_HOSTS = ['gpowbackend-njh2ovljqq-uc.a.run.app',
                 'gpowfront-njh2ovljqq-uc.a.run.app', 'staging.greenpow.network', 'api.greenpow.network']

# api.greenpow.network added to load django admin
CORS_ALLOWED_ORIGINS = [
    'https://gpowfront-njh2ovljqq-uc.a.run.app',
    'https://staging.greenpow.network',
    'https://api.greenpow.network'
]

CSRF_TRUSTED_ORIGINS = [
    "https://api.greenpow.network"
]

# Use django-environ to parse the connection string
# DATABASES = {"default": env.db()}

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': env('DB_NAME_DEV'),
        'USER': env('DB_USER_DEV'),
        'PASSWORD': env('DB_PASSWORD_DEV'),
        'HOST': env('DB_HOST_DEV'),
        'PORT': env('DB_PORT_DEV'),
    }
}

STATIC_ROOT = os.path.join(BASE_DIR.parent, "static")
STATIC_URL = 'static/'
