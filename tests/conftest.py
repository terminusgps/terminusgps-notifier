import pytest
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.backends.signed_cookies import SessionStore

from terminusgps_notifier.forms import NotificationDispatchForm
from terminusgps_notifier.models import Profile


@pytest.fixture(scope="session")
def login_success():
    """Return value from a successful Wialon API session login."""
    return {
        "eid": "sid",
        "au": "test",
        "user": {"id": 1},
        "gis_sid": "gis_sid",
    }


@pytest.fixture(scope="session")
def logout_success():
    """Return value from a successful Wialon API session logout."""
    return {"error": 0}


@pytest.fixture(scope="session")
def logout_failure():
    """Return value from a failed Wialon API session logout."""
    return {"error": 1}


@pytest.fixture
def http_request(rf):
    """A basic, anonymous GET request with a Wialon session id set in its session."""
    request = rf.get("/")
    request.session = SessionStore()
    request.session.update({"wialon_sid": "abc123"})
    request.user = AnonymousUser()
    request._messages = FallbackStorage(request)
    return request


@pytest.fixture
def profile(db, admin_user):
    """
    A test user profile.

    """
    return Profile.objects.create(user=admin_user)


@pytest.fixture
def dispatch_form():
    """A valid notification dispatch form. (:py:meth:`dispatch_form.is_valid()` always returns :py:obj:`True`)"""
    return NotificationDispatchForm(
        {"unit_id": 1, "user_id": 1, "message": "test", "msg_time_int": 0}
    )
