import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.backends.signed_cookies import SessionStore
from django.test import Client, RequestFactory

from terminusgps_notifier.models import Profile


@pytest.fixture(scope="session")
def login_success():
    return {
        "eid": "sid",
        "au": "test",
        "user": {"id": 1},
        "gis_sid": "gis_sid",
    }


@pytest.fixture(scope="session")
def logout_success():
    return {"error": 0}


@pytest.fixture(scope="session")
def logout_failure():
    return {"error": 1}


@pytest.fixture(scope="function")
def http_request():
    factory = RequestFactory()
    request = factory.get("/")
    request.session = SessionStore()
    request.session.update({"wialon_sid": "abc123"})
    request.user = AnonymousUser()
    request._messages = FallbackStorage(request)
    return request


@pytest.fixture(scope="session")
def client():
    """Creates a test HTTP client."""
    return Client()


@pytest.fixture(scope="function")
def profile(django_user_model):
    user = django_user_model.objects.create_user(
        username="testuser", password="super_secure_password1!"
    )
    return Profile.objects.create(user=user)
