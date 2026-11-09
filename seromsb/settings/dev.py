"""Desarrollo local. Es el entorno por defecto de manage.py."""
from .base import *  # noqa: F401,F403
from .base import env_bool, env_list

DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
