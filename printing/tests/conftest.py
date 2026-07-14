import os
import django
from django.core.management import call_command
import pytest

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "printing.tests.settings")
django.setup()


@pytest.fixture(autouse=True)
def setup_django_db():
    call_command("migrate", interactive=False, verbosity=0)
    yield
