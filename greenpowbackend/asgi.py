"""
ASGI config for greenpowbackend project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/4.1/howto/deployment/asgi/
"""

from django.core.asgi import get_asgi_application
import os

import environ

env = environ.Env()
# reading .env file
environ.Env.read_env()

enviroment = env('ACTIVE_ENV')


os.environ.setdefault('DJANGO_SETTINGS_MODULE',
                      f'greenpowbackend.settings.{enviroment}')

application = get_asgi_application()
