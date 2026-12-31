"""Automated tests: fast password hashing and temporary uploads.

Uses a separate `test_` database on the server in DATABASE_URL.
"""

import tempfile

from .base import *  # noqa: F403

DEBUG = False
SECRET_KEY = 'test-only-key'
ALLOWED_HOSTS = ['testserver']
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
MEDIA_ROOT = tempfile.mkdtemp(prefix='assetguard-test-media-')
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}
# No tool is found here, so that no test can scan by accident. A test that starts its own containers names the program.
SCANNER_TOOLS_DIR = '/nonexistent'
SCANNER_TOOLS_USER = ''
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
