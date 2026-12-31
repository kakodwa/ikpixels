import os
from pathlib import Path
from dotenv import load_dotenv
import dj_database_url
import cloudinary
import cloudinary.uploader
import cloudinary.api

BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from .env in the project root
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "django-insecure-ikpixels-malawi-2026-change-in-production",
)


DEBUG = os.environ.get("DJANGO_DEBUG", "True").lower() in ("true", "1", "yes")

ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "*").split(",")


PAYCHANGU_SECRET_KEY = os.environ.get("PAYCHANGU_SECRET_KEY", "")
PAYCHANGU_WEBHOOK_SECRET = os.environ.get("PAYCHANGU_WEBHOOK_SECRET", "")
PAYCHANGU_BASE_URL = "https://api.paychangu.com"

PAYCHANGU_MOCK = os.environ.get("PAYCHANGU_MOCK", "false").lower() == "true"

# Switch to "whm" when upgrading to Namecheap Reseller Hosting
HOSTING_PROVIDER = os.environ.get("HOSTING_PROVIDER", "manual")
# Set True to simulate cPanel/WHM provisioning without calling a live server
HOSTING_SANDBOX_MODE = os.environ.get("HOSTING_SANDBOX_MODE", "true").lower() in ("true", "1", "yes")

# Live WHM API credentials (only used when HOSTING_SANDBOX_MODE=False and HOSTING_PROVIDER="whm")
WHM_API_URL = os.environ.get("WHM_API_URL", "").strip()
WHM_USERNAME = os.environ.get("WHM_USERNAME", "").strip()
WHM_API_TOKEN = os.environ.get("WHM_API_TOKEN", "").strip()

NAMECHEAP_API_USER = os.environ.get("NAMECHEAP_API_USER", "").strip()
NAMECHEAP_API_KEY = os.environ.get("NAMECHEAP_API_KEY", "").strip()
NAMECHEAP_USERNAME = os.environ.get("NAMECHEAP_USERNAME", "").strip()
NAMECHEAP_CLIENT_IP = os.environ.get("NAMECHEAP_CLIENT_IP", "").strip()
NAMECHEAP_SANDBOX = os.environ.get("NAMECHEAP_SANDBOX", "false").lower() in ("true", "1", "yes")

NAMECHEAP_API_URL = (
    "https://api.sandbox.namecheap.com/xml.response"
    if NAMECHEAP_SANDBOX
    else "https://api.namecheap.com/xml.response"
)


# Currency conversion & domain pricing margin
USD_TO_MWK_RATE = float(os.environ.get("USD_TO_MWK_RATE", "5000.00"))
DOMAIN_PROFIT_MARGIN_MWK = float(os.environ.get("DOMAIN_PROFIT_MARGIN_MWK", "15000.00"))
DOMAIN_MARKUP_PERCENT = float(os.environ.get("DOMAIN_MARKUP_PERCENT", "20"))


EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"

EMAIL_HOST = "malatrade.com"
EMAIL_PORT = 465
EMAIL_USE_SSL = True
EMAIL_USE_TLS = False

EMAIL_HOST_USER = "support@malatrade.com"
EMAIL_HOST_PASSWORD = os.getenv("MAIL_PASSWORD", "")

DEFAULT_FROM_EMAIL = "MalaTrade Support <support@malatrade.com>"
EMAIL_TIMEOUT = 10



# Required for CSRF verification on Render HTTPS domains
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("CSRF_TRUSTED_ORIGINS", "https://*.onrender.com").split(",")
    if origin.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",

    "core",
    "accounts",
    "hosting",
    "billing",
    "payments",
    "support",

    "wallet",
    "ai_video",

    "corsheaders",
    "rest_framework",
    "rest_framework.authtoken",

    "cloudinary",
    "cloudinary_storage",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

CORS_ALLOW_ALL_ORIGINS = True

ROOT_URLCONF = "ikpixels_project.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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

WSGI_APPLICATION = "ikpixels_project.wsgi.application"
ASGI_APPLICATION = "ikpixels_project.asgi.application"

# Uses Neon PostgreSQL when DATABASE_URL is set; falls back to local SQLite otherwise
if os.environ.get("DATABASE_URL"):
    DATABASES = {
        "default": dj_database_url.config(
            conn_max_age=600,
            ssl_require=True,
        )
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "hosting:dashboard"
LOGOUT_REDIRECT_URL = "hosting:packages"


LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Blantyre"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Cloudinary Configuration (sets CLOUDINARY_STORAGE, CLOUDINARY_URL, and SDK config)
CLOUDINARY_CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME", "")
CLOUDINARY_API_KEY = os.environ.get("CLOUDINARY_API_KEY", "")
CLOUDINARY_API_SECRET = os.environ.get("CLOUDINARY_API_SECRET", "")

CLOUDINARY_STORAGE = {
    "CLOUD_NAME": CLOUDINARY_CLOUD_NAME,
    "API_KEY": CLOUDINARY_API_KEY,
    "API_SECRET": CLOUDINARY_API_SECRET,
}

if CLOUDINARY_CLOUD_NAME and CLOUDINARY_API_KEY and CLOUDINARY_API_SECRET:
    os.environ.setdefault(
        "CLOUDINARY_URL",
        f"cloudinary://{CLOUDINARY_API_KEY}:{CLOUDINARY_API_SECRET}@{CLOUDINARY_CLOUD_NAME}",
    )

cloudinary.config(
    cloud_name=CLOUDINARY_CLOUD_NAME,
    api_key=CLOUDINARY_API_KEY,
    api_secret=CLOUDINARY_API_SECRET,
    secure=True,
)


# AI Video Generation (Replicate & Cloudinary)
REPLICATE_API_TOKEN = os.environ.get("REPLICATE_API_TOKEN", "")

# Video retention defaults (hours/days)
AI_INPUT_IMAGE_RETENTION_HOURS = int(os.environ.get("AI_INPUT_IMAGE_RETENTION_HOURS", "24"))
AI_OUTPUT_VIDEO_RETENTION_DAYS = int(os.environ.get("AI_OUTPUT_VIDEO_RETENTION_DAYS", "7"))

# Django REST Framework defaults
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}

# Django 5.x Storage Backends
STORAGES = {
    "default": {
        "BACKEND": "cloudinary_storage.storage.MediaCloudinaryStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
        },
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": True,
        },
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"