"""Production. The default for WSGI/ASGI servers and the Docker image."""

import dj_database_url

from .base import *  # noqa: F403
from .base import config

DEBUG = False

# No defaults: starting without these is an error.
SECRET_KEY = config('SECRET_KEY')
DATABASES = {'default': config('DATABASE_URL', cast=dj_database_url.parse)}
