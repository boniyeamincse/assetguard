"""Local development. The default for manage.py."""

from .base import *  # noqa: F403
from .base import config

DEBUG = True
SECRET_KEY = config('SECRET_KEY', default='insecure-development-only-key')
