import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=""):
    return os.environ.get(name, default)


# Vercel sets VERCEL=1 and supplies VERCEL_URL for each deployment.
ON_VERCEL = env("VERCEL") == "1"
DEBUG = env("DEBUG", "0" if ON_VERCEL else "1").lower() in {"1", "true", "yes", "on"}

SECRET_KEY = env("SECRET_KEY", "dev-only-insecure-key-change-me")
if not DEBUG and (not SECRET_KEY or SECRET_KEY.startswith("dev-only")):
    raise RuntimeError("Set a strong SECRET_KEY environment variable for production.")

# Include explicitly configured hosts plus Vercel's deployment/production hostnames.
ALLOWED_HOSTS = [
    host.strip()
    for host in env("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]
for host_var in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_BRANCH_URL"):
    host = env(host_var).strip()
    if host:
        host = host.removeprefix("https://").removeprefix("http://").split("/")[0]
        if host not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(host)

# Also include the current known production URL as a safe fallback.
if "campushub-two-iota.vercel.app" not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append("campushub-two-iota.vercel.app")

CSRF_TRUSTED_ORIGINS = []
for host in ALLOWED_HOSTS:
    if host not in {"localhost", "127.0.0.1"}:
        CSRF_TRUSTED_ORIGINS.append(f"https://{host}")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "academics",
    "campus",
    "security",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "accounts.context.layout",
            ],
        },
    },
]

# Database priority:
# 1) DATABASE_URL (recommended for Vercel + managed PostgreSQL)
# 2) Existing MySQL environment variables
# 3) SQLite for local development only (Vercel filesystem is ephemeral)
DATABASE_URL = env("DATABASE_URL")
if DATABASE_URL:
    DATABASES = {
        "default": dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=env("DB_CONN_MAX_AGE", "0") and int(env("DB_CONN_MAX_AGE", "0")),
            conn_health_checks=True,
            ssl_require=not DEBUG,
        )
    }
elif env("DB_ENGINE", "sqlite").lower() == "mysql":
    import pymysql

    pymysql.version_info = (2, 2, 1, "final", 0)
    pymysql.install_as_MySQLdb()
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": env("DB_NAME", "campushub"),
            "USER": env("DB_USER", "root"),
            "PASSWORD": env("DB_PASSWORD"),
            "HOST": env("DB_HOST", "127.0.0.1"),
            "PORT": env("DB_PORT", "3306"),
            "OPTIONS": {"charset": "utf8mb4"},
        }
    }
else:
    SQLITE_PATH = BASE_DIR / "db.sqlite3"
    if ON_VERCEL:
        # The Vercel bundle (/var/task) is read-only, so SQLite cannot write sessions,
        # failed-login counters or new users there and every login fails. Copy the
        # bundled database to the writable /tmp folder once per function instance.
        # Changes made there are NOT permanent: set DATABASE_URL for real persistence.
        import shutil

        writable = Path("/tmp/campushub-db.sqlite3")
        if not writable.exists() and SQLITE_PATH.exists():
            shutil.copyfile(SQLITE_PATH, writable)
        SQLITE_PATH = writable
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": SQLITE_PATH,
        }
    }

AUTH_USER_MODEL = "accounts.User"
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:dashboard"
LOGOUT_REDIRECT_URL = "accounts:login"

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

FIELD_ENCRYPTION_KEY = env("FIELD_ENCRYPTION_KEY") or SECRET_KEY

if ON_VERCEL and not DATABASE_URL:
    # Each Vercel instance has its own /tmp copy of SQLite, so keep sessions in a signed
    # cookie; otherwise a request served by another instance would log the user out.
    SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"

SESSION_COOKIE_AGE = 60 * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True

DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Dhaka"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}
