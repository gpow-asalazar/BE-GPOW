"""
WSGI config for greenpowbackend project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/4.1/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

import environ

env = environ.Env()
# reading .env file
environ.Env.read_env()

enviroment = env('ACTIVE_ENV')

os.environ.setdefault('DJANGO_SETTINGS_MODULE', f'greenpowbackend.settings.{enviroment}')

application = get_wsgi_application()
