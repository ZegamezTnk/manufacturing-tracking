import pytest
from django.core.management import call_command
from rest_framework.test import APIClient


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def master_data(db):
    call_command("seed_master_data", verbosity=0)
