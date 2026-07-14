"""Minimal Django settings for testing the printing app."""

SECRET_KEY = "nextora-test-secret-key"
DEBUG = True

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "printing",
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

PRINT_ENGINE_ENABLED = True
PRINT_ENGINE_URL = "http://127.0.0.1:9100"
PRINT_ENGINE_TIMEOUT = 3.0
PRINT_ENGINE_API_KEY = "nextora-secure-key"
AUTO_PRINT_RECEIPT = True
DEFAULT_PRINTER_PROFILE = "POS_Default"

ROOT_URLCONF = "printing.urls"
