import os
import sys
from pathlib import Path
import dj_database_url
from dotenv import load_dotenv
from botocore.config import Config
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env.local")
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = 'django-insecure-70&5sc*cpp8snyumh*#+gb%o-5qfvw)*fcljw6#pq*k8*x-@pe'
DEBUG = True
ALLOWED_HOSTS = ['misra.onrender.com', 'localhost', '127.0.0.1', 'misra.pythonanywhere.com']


INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'accounts',
    'posts',
    'interactions',
    'chat',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]


ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

SUPABASE_REST_MODE = os.environ.get("SUPABASE_REST_MODE", "").lower() in {
    "1",
    "true",
    "yes",
}
if SUPABASE_REST_MODE:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.dummy",
        }
    }
    SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
    AUTHENTICATION_BACKENDS = ["accounts.supabase_auth.SupabaseAuthBackend"]
else:
    SUPABASE_DB_URL = os.environ.get("SUPABASE_DB_URL", "")
    if not SUPABASE_DB_URL:
        raise ImproperlyConfigured(
            "Set SUPABASE_DB_URL or enable SUPABASE_REST_MODE."
        )

    DATABASES = {
        "default": dj_database_url.parse(SUPABASE_DB_URL, conn_max_age=0),
    }
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
    if DATABASES["default"]["ENGINE"] != "django.db.backends.postgresql":
        raise ImproperlyConfigured("SUPABASE_DB_URL must use PostgreSQL.")

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 4},
    },
]

LANGUAGE_CODE = 'ru'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

B2_SETTINGS = {
    "key_id": os.environ.get("B2_KEY_ID", ""),
    "application_key": os.environ.get("B2_APPLICATION_KEY", ""),
    "bucket_name": os.environ.get("B2_BUCKET_NAME", ""),
    "endpoint_url": os.environ.get("B2_ENDPOINT_URL", ""),
    "region_name": os.environ.get("B2_REGION_NAME", ""),
}
RUNNING_TESTS = "test" in sys.argv
B2_STORAGE_ENABLED = (
    not RUNNING_TESTS
    and os.environ.get("B2_STORAGE_ENABLED", "").lower()
    in {
        "1",
        "true",
        "yes",
    }
)
if B2_STORAGE_ENABLED:
    missing_b2_settings = [
        name for name, value in B2_SETTINGS.items() if not value
    ]
    if missing_b2_settings:
        raise ImproperlyConfigured(
            "Incomplete Backblaze B2 configuration. Set: "
            + ", ".join(f"B2_{name.upper()}" for name in missing_b2_settings)
        )

    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                "access_key": B2_SETTINGS["key_id"],
                "secret_key": B2_SETTINGS["application_key"],
                "bucket_name": B2_SETTINGS["bucket_name"],
                "endpoint_url": B2_SETTINGS["endpoint_url"],
                "region_name": B2_SETTINGS["region_name"],
                "querystring_auth": True,
                "file_overwrite": False,
                "client_config": Config(
                    signature_version="s3v4",
                    request_checksum_calculation="when_required",
                    response_checksum_validation="when_required",
                ),
            },
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }

LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'accounts:my-profile'
LOGOUT_REDIRECT_URL = 'accounts:login'

EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

STATIC_ROOT = BASE_DIR / 'staticfiles'
CSRF_TRUSTED_ORIGINS = [
    'https://misra.onrender.com',
    'https://misra.pythonanywhere.com',
]


GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
SUPABASE_URL = os.environ.get("NEXT_PUBLIC_SUPABASE_URL", "")
SUPABASE_PUBLISHABLE_KEY = os.environ.get(
    "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY", ""
)
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")

