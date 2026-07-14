import os

# Disable background monitoring threads during all tests to prevent thread leaks and closed-log writes
os.environ["NEXTORA_SKIP_MONITORING"] = "1"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "printing.tests.settings")
