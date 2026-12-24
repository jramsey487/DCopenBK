"""
Django settings for citiopen project.

Maintained for Django 5.2.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/topics/settings/

For the full list of settings and their values, see
https://docs.djangoproject.com/en/5.2/ref/settings/
"""

from pathlib import Path
from environs import Env
import os

env = Env()
env.read_env()

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

BACKEND_DIR = BASE_DIR  # rename variable for clarity
FRONTEND_DIR = BASE_DIR / "frontend"

# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/

# SECURITY WARNING: don't run with debug turned on in production!
# DEBUG defaults to False so an unset value is production-safe.
DEBUG = env.bool("DEBUG", default=False)

# A development-only key keeps local setup convenient. Production must supply
# SECRET_KEY explicitly; never silently start with a known fallback key.
_DEVELOPMENT_SECRET_KEY = "django-insecure-local-development-only-not-for-production"
SECRET_KEY = env.str("SECRET_KEY", default="").strip()
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = _DEVELOPMENT_SECRET_KEY
    else:
        from django.core.exceptions import ImproperlyConfigured

        raise ImproperlyConfigured(
            "SECRET_KEY must be set in the environment when DEBUG=False."
        )

ALLOWED_HOSTS = env.list(
    "ALLOWED_HOSTS",
    default=[
        "127.0.0.1",
        "localhost",
        "dcopenbk.fly.dev",
    ],
)

CSRF_TRUSTED_ORIGINS = env.list(
    "CSRF_TRUSTED_ORIGINS",
    default=[
        "https://dcopenbk.fly.dev",
    ],
)

# Application definition

INSTALLED_APPS = [
    # Third-party apps
    "rest_framework",
    "rest_framework.authtoken",
    "whitenoise.runserver_nostatic",
    "djoser",
    "import_export",
    "phonenumber_field",
    "storages",
    # Django apps
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Local apps
    "api.apps.ApiConfig",
    "accounts.apps.AccountsConfig",
    # "build",
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication"
    ],
    # "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAdminUser"],
    "DEFAULT_PERMISSION_CLASSES": ["api.permissions.IsChairperson"],
    "DEFAULT_THROTTLE_RATES": {
        "application-submit": "5/hour",
        "application-interest": "10/hour",
    },
}

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "api.middleware.TournamentTimezoneMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "citiopen.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # "DIRS": [],
        "DIRS": [FRONTEND_DIR / "build"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "citiopen.wsgi.application"


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

# Database configuration
# GitHub Actions uses its dedicated PostgreSQL service. Local development may
# use the documented local PostgreSQL default. Production must explicitly
# provide DATABASE_URL; it must never fall back to SQLite.
if os.environ.get("GITHUB_WORKFLOW"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": "github_actions",
            "USER": "postgres",
            "PASSWORD": "postgres",
            "HOST": "127.0.0.1",
            "PORT": "5432",
        }
    }
elif DEBUG:
    LOCAL_DATABASE_URL = env.str("DATABASE_URL", default="").strip()
    if LOCAL_DATABASE_URL:
        DATABASES = {"default": env.dj_db_url("DATABASE_URL")}
    else:
        # An explicitly empty variable is not treated as "unset" by environs.
        # Remove it so the documented local default can be applied.
        os.environ.pop("DATABASE_URL", None)
        DATABASES = {
            "default": env.dj_db_url(
                "DATABASE_URL",
                default="postgres://iosue:password@localhost/citiopen",
            )
        }
else:
    DATABASE_URL = env.str("DATABASE_URL", default="").strip()
    if not DATABASE_URL:
        from django.core.exceptions import ImproperlyConfigured

        raise ImproperlyConfigured(
            "DATABASE_URL must be set when DEBUG=False; refusing to use SQLite."
        )
    DATABASES = {"default": env.dj_db_url("DATABASE_URL")}


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    # {
    #     "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    # },
    # {
    #     "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    # },
    # {
    #     "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    # },
    # {
    #     "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    # },
]

DOMAIN = env.str("DOMAIN", default="dcopenbk.fly.dev")
SITE_BASE_URL = env.str("SITE_BASE_URL", default=f"https://{DOMAIN}")
SITE_NAME = "Mubadala DC Open Ballcrew"
DJOSER = {
    "USER_ID_FIELD": "username",
    "LOGIN_FIELD": "email",
    "SEND_ACTIVATION_EMAIL": False,
    "ACTIVATION_URL": "activate/{uid}/{token}",
    "SET_PASSWORD_RETYPE": True,
    "PASSWORD_CHANGED_EMAIL_CONFIRMATION": True,
    "PASSWORD_RESET_CONFIRM_URL": "reset-password/{uid}/{token}",  # React route reset link
    # Use the same response for known and unknown addresses to prevent account enumeration.
    "PASSWORD_RESET_SHOW_EMAIL_NOT_FOUND": False,
    # DCopenBK provisions accounts through the chairperson-only
    # /accounts/register workflow. Restrict Djoser's parallel /accounts/users/
    # registration route to the same role instead of its package default AllowAny.
    "PERMISSIONS": {
        "user_create": ["api.permissions.IsChairperson"],
    },
    "SERIALIZERS": {
        "token_create": "accounts.serializers.CustomTokenCreateSerializer",
    },
    "EMAIL": {
        "password_reset": "accounts.emails.PasswordResetEmail",
        "password_changed_confirmation": "accounts.emails.PasswordChangedConfirmationEmail",
    },
}
# EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
EMAIL_BACKEND = "api.utils.private_email_backend.PrivateRecipientEmailBackend"
EMAIL_HOST = "smtp.gmail.com"
EMAIL_PORT = 587
# The ballcrew's main shared Gmail account. The app logs in to SMTP with it
# (this needs 2-step verification on the account + an app password), sends
# all email from it, and replies land in its inbox.
EMAIL_HOST_USER = env.str("EMAIL_HOST_USER", default="mdetennis.ballcrew@gmail.com")
# Set as an environment variable / Fly secret (and in your local .env) --
# never commit it. See: fly secrets set EMAIL_HOST_PASSWORD=...
EMAIL_HOST_PASSWORD = env.str("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = True
# Don't let a stuck mail server hang a request or background thread forever.
EMAIL_TIMEOUT = 10
# Where replies to application confirmations go (same account by default).
SUPPORT_EMAIL = env.str("SUPPORT_EMAIL", default=EMAIL_HOST_USER)
DEFAULT_FROM_EMAIL = env.str(
    "DEFAULT_FROM_EMAIL", default=f"{SITE_NAME} <{SUPPORT_EMAIL}>"
)


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = "en-us"

TIME_ZONE = "America/New_York"

USE_I18N = True

USE_TZ = True  # Store datetimes as UTC-aware values; display them in TIME_ZONE.


USE_R2_STORAGE = env.bool("USE_R2_STORAGE", default=not DEBUG)

# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/
# Source assets live in api/static/ (and the frontend build). collectstatic
# writes hashed/compressed output to staticfiles/ — do not commit that folder.

STATIC_URL = "/static/"
# The frontend build is optional during backend-only local development.
# When present (including in production images), Django serves its assets.
_FRONTEND_STATIC_DIR = FRONTEND_DIR / "build/root/static"
STATICFILES_DIRS = (
    [_FRONTEND_STATIC_DIR] if _FRONTEND_STATIC_DIR.is_dir() else []
)
STATIC_ROOT = BASE_DIR / "staticfiles"
# Django 5.2 uses STORAGES instead of the legacy file-storage settings.
STORAGES = {
    "default": {
        "BACKEND": (
            "storages.backends.s3boto3.S3Boto3Storage"
            if USE_R2_STORAGE
            else "django.core.files.storage.FileSystemStorage"
        ),
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}
WHITENOISE_ROOT = FRONTEND_DIR / "build/root"

# User-uploaded files (e.g. ballcrew application headshots)
# https://docs.djangoproject.com/en/5.2/topics/files/
#
# Fly.io's container filesystem is ephemeral -- anything written to local
# disk is lost on every redeploy or machine restart (no volume is currently
# mounted; see fly.toml). So uploads go to Cloudflare R2 (S3-compatible
# object storage) instead of MEDIA_ROOT whenever USE_R2_STORAGE is on,
# which defaults to "on whenever DEBUG is off" so local dev still just
# writes to disk without needing R2 credentials.
#
# Required env vars in production (set as Fly secrets, not in .env):
#   R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET_NAME, R2_ENDPOINT_URL
# Optional:
#   R2_PUBLIC_DOMAIN (a custom domain / Cloudflare CDN domain for the bucket,
#   if you don't want to serve files via presigned URLs)
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"  # local/dev fallback only


# Note: these are read with default=None (not required) even though
# production always sets them as Fly secrets. That's because
# `collectstatic` runs during the Docker *build* step (Dockerfile), and
# Fly only injects secrets into the *running* container at deploy time --
# they don't exist yet during the build. collectstatic never touches
# DEFAULT_FILE_STORAGE (only STATICFILES_STORAGE/WhiteNoise), so it's safe
# for these to be blank at build time; real values are present by the time
# the app actually starts serving requests.
if USE_R2_STORAGE:
    # R2 is configured as the default upload backend in STORAGES below.
    AWS_ACCESS_KEY_ID = env.str("R2_ACCESS_KEY_ID", default=None)
    AWS_SECRET_ACCESS_KEY = env.str("R2_SECRET_ACCESS_KEY", default=None)
    AWS_STORAGE_BUCKET_NAME = env.str("R2_BUCKET_NAME", default=None)
    AWS_S3_ENDPOINT_URL = env.str("R2_ENDPOINT_URL", default=None)
    AWS_S3_CUSTOM_DOMAIN = env.str("R2_PUBLIC_DOMAIN", default=None)
    AWS_DEFAULT_ACL = None  # R2 doesn't support canned ACLs the way S3 does
    AWS_QUERYSTRING_AUTH = False  # serve plain URLs, not presigned/expiring ones
    AWS_S3_FILE_OVERWRITE = False

# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Production runs on ephemeral Fly machines. Send logs to stdout/stderr so
# Fly captures them in its centralized application logs instead of writing
# unrotated files that disappear on restart.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "console": {
            "format": "{asctime} {levelname} {name}: {message}",
            "style": "{",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "level": "INFO",
            "formatter": "console",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
    "loggers": {
        "django": {
            "level": "INFO",
            "propagate": True,
        },
        "api.notifications": {
            "level": "INFO",
            "propagate": True,
        },
        "api.ticket_emails": {
            "level": "INFO",
            "propagate": True,
        },
    },
}

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "django_cache_table",
    }
}