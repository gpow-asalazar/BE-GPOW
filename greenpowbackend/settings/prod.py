import os
import environ
from .base import *

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
# reading .env file
environ.Env.read_env()


DEBUG = False

# SECURITY WARNING: update this to your production domain(s)
ALLOWED_HOSTS = ['gpowbackend-prod-njh2ovljqq-uc.a.run.app',
                 'gpowfront-prod-njh2ovljqq-uc.a.run.app', 'platform.greenpow.cloud', 'api.greenpow.cloud']

CORS_ALLOWED_ORIGINS = [
    'https://gpowfront-prod-njh2ovljqq-uc.a.run.app',
    'https://platform.greenpow.cloud',
    'https://api.greenpow.cloud'
]

CSRF_TRUSTED_ORIGINS = [
    "https://api.greenpow.cloud"
]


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

# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/4.1/howto/static-files/

STATIC_ROOT = os.path.join(BASE_DIR.parent, "static")
STATIC_URL = 'static/'
