"""Settings shared by every environment.

Values that differ per machine come from environment variables or a local .env
file; see .env.example.
"""

from pathlib import Path

import dj_database_url
from decouple import Csv, config
from django.contrib.messages import constants as message_levels

BASE_DIR = Path(__file__).resolve().parent.parent.parent

# The name shown on every page.
PRODUCT_NAME = 'Ariba AssetGuard'

ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='localhost,127.0.0.1', cast=Csv())

# Origins (scheme included) trusted for POST requests when behind an HTTPS proxy.
CSRF_TRUSTED_ORIGINS = config('CSRF_TRUSTED_ORIGINS', default='', cast=Csv())


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'procrastinate.contrib.django',
    # Local apps
    'core',
    'apps.accounts',
    'apps.dashboard',
    'apps.teams',
    'apps.assets',
    'apps.targets',
    'apps.vulnerabilities',
    'apps.scans',
    'apps.reports',
    'apps.audit',
    'apps.notifications',
    'apps.settings',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'core.middleware.csp.content_security_policy',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'core.middleware.origin.OriginMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'apps.settings.middleware.site_settings',
    'django.contrib.messages.middleware.MessageMiddleware',
    'apps.accounts.middleware.PasswordChangeRequiredMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'builtins': ['core.permissions.tags'],
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.product',
                'apps.notifications.context_processors.unread_notifications',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

# The default is the development database started by `make db-up`.
DATABASES = {
    'default': config(
        'DATABASE_URL',
        default='postgres://assetguard:assetguard@127.0.0.1:5433/assetguard',
        cast=dj_database_url.parse,
    )
}


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = 'en-us'

TIME_ZONE = config('TIME_ZONE', default='Asia/Dhaka')

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']

STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage'},
}

MEDIA_URL = '/media/'
MEDIA_ROOT = config('MEDIA_ROOT', default=str(BASE_DIR / 'media'))

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Custom user model
AUTH_USER_MODEL = 'accounts.User'

AUTHENTICATION_BACKENDS = [
    # The only one: another backend would not know about end dates and the sign-in limit.
    'apps.accounts.backends.EmailBackend',
]

# Login settings
LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'dashboard:dashboard'
LOGOUT_REDIRECT_URL = 'accounts:login'

# Bootstrap calls its error style "danger"
MESSAGE_TAGS = {message_levels.ERROR: 'danger'}

# Email, for invitations and forgotten passwords. Off until a server and SITE_URL are set.
EMAIL_BACKEND = config('EMAIL_BACKEND', default='django.core.mail.backends.smtp.EmailBackend')
EMAIL_HOST = config('EMAIL_HOST', default='')
EMAIL_PORT = config('EMAIL_PORT', default=587, cast=int)
EMAIL_HOST_USER = config('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD', default='')
EMAIL_USE_SSL = config('EMAIL_USE_SSL', default=False, cast=bool)
EMAIL_USE_TLS = config('EMAIL_USE_TLS', default=not EMAIL_USE_SSL, cast=bool)
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = config('DEFAULT_FROM_EMAIL', default=EMAIL_HOST_USER or 'assetguard@localhost')
# Links in emails start with this. The address of the request is not used, because a visitor can forge it.
SITE_URL = config('SITE_URL', default='').rstrip('/')
EMAIL_ENABLED = bool(SITE_URL and (EMAIL_HOST or 'smtp' not in EMAIL_BACKEND))
# Networks of AssetGuard itself, never scanned even when a target includes them.
OWN_NETWORKS = config('OWN_NETWORKS', default='', cast=Csv())
# Job queue, used through core/jobs.py. Failed jobs stay visible to administrators.
PROCRASTINATE_IMPORT_PATHS = ['scanner.tasks']  # imported by workers only
PROCRASTINATE_WORKER_DEFAULTS = {'delete_jobs': 'successful'}
# Where `make tools` puts the scanning tools.
SCANNER_TOOLS_USER = config('SCANNER_TOOLS_USER', default='')  # run tools as this user; the Docker image sets it
SCANNER_TOOLS_DIR = config('SCANNER_TOOLS_DIR', default=str(BASE_DIR / '.tools'))
PASSWORD_RESET_TIMEOUT = 86400  # 24 hours

# Session settings
SESSION_COOKIE_AGE = 86400  # 24 hours
SESSION_EXPIRE_AT_BROWSER_CLOSE = False

# Security settings
SECURE_SSL_REDIRECT = config('SECURE_SSL_REDIRECT', default=False, cast=bool)
CSRF_COOKIE_SECURE = config('CSRF_COOKIE_SECURE', default=False, cast=bool)
SESSION_COOKIE_SECURE = config('SESSION_COOKIE_SECURE', default=False, cast=bool)

# Enable only behind a proxy that always sets (and never forwards from clients)
# the X-Forwarded-Proto header.
USE_X_FORWARDED_PROTO = config('USE_X_FORWARDED_PROTO', default=False, cast=bool)
if USE_X_FORWARDED_PROTO:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Enable only behind a proxy that adds the visitor's address to X-Forwarded-For.
USE_X_FORWARDED_FOR = config('USE_X_FORWARDED_FOR', default=False, cast=bool)

# Logging: everything to stderr, where Docker/systemd/Gunicorn collect it.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {'format': '%(asctime)s %(levelname)s %(name)s: %(message)s'},
    },
    'handlers': {
        'console': {'class': 'logging.StreamHandler', 'formatter': 'standard'},
    },
    'root': {
        'handlers': ['console'],
        'level': config('LOG_LEVEL', default='INFO'),
    },
    'loggers': {
        'django': {'handlers': ['console'], 'level': 'INFO', 'propagate': False},
        # Otherwise every command lists the scheduled jobs.
        'procrastinate.blueprints': {'level': 'WARNING'},
        'procrastinate.periodic': {'level': 'WARNING'},
    },
}
