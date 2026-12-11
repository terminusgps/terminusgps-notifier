from unittest.mock import Mock, patch

import pytest
import wialon.api
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.backends.signed_cookies import SessionStore
from django.http import Http404, HttpResponse
from django.test import RequestFactory

import terminusgps_notifier.decorators
from terminusgps_notifier.decorators import (
    get_wialon_api_token_from_user,
    persistent_wialon_session,
)
from terminusgps_notifier.models import Profile


@pytest.fixture
def profile(django_user_model):
    user = django_user_model.objects.create_user(
        username="testuser", password="super_secure_password1!"
    )
    return Profile.objects.create(user=user)


@pytest.fixture
def factory():
    return RequestFactory()


def test_persistent_wialon_session_valid_session_continued(factory):
    func = Mock(return_value=HttpResponse(status=200))
    decorated_func = persistent_wialon_session(func)
    request = factory.get("/")
    request.session = SessionStore()
    request.session.update({"wialon_sid": "abc123"})
    request.user = AnonymousUser()
    request._messages = FallbackStorage(request)
    with patch.object(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        return_value=True,
    ):
        response = decorated_func(request)
    assert response.status_code == 200
    assert request.session["wialon_sid"] == "abc123"
    func.assert_called_once_with(request)


def test_persistent_wialon_session_invalid_session_refreshed(factory):
    func = Mock(return_value=HttpResponse(status=200))
    decorated_func = persistent_wialon_session(func)
    request = factory.get("/")
    request.session = SessionStore()
    request.session.update({"wialon_sid": "abc123"})
    request.user = AnonymousUser()
    request._messages = FallbackStorage(request)
    with (
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=False,
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "get_wialon_api_token_from_user",
            return_value="super_secure_token1!",
        ),
        patch.object(
            wialon.api.Wialon,
            "token_login",
            return_value={
                "eid": "def456",
                "au": "testuser",
                "user": {"id": 1},
                "gis_sid": "gis_sid",
            },
        ),
    ):
        response = decorated_func(request)
    assert response.status_code == 200
    assert request.session["wialon_sid"] == "def456"
    func.assert_called_once_with(request)


def test_persistent_wialon_session_invalid_session_no_token_redirects(factory):
    func = Mock(return_value=HttpResponse(status=200))
    decorated_func = persistent_wialon_session(func)
    request = factory.get("/")
    request.session = SessionStore()
    request.session.update({"wialon_sid": "abc123"})
    request.user = AnonymousUser()
    request._messages = FallbackStorage(request)
    with (
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=False,
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "get_wialon_api_token_from_user",
            return_value=None,
        ),
    ):
        response = decorated_func(request)
    assert response.status_code == 302
    assert not request.session.get("wialon_sid")


@pytest.mark.django_db(transaction=True)
def test_get_wialon_api_token_from_user_no_profile(django_user_model):
    user = django_user_model.objects.create_user(
        username="testuser_0", password="super_secure_password1!"
    )
    with pytest.raises(Http404):
        get_wialon_api_token_from_user(user)


@pytest.mark.django_db(transaction=True)
def test_get_wialon_api_token_from_user_no_token(profile):
    profile.token = None
    profile.save(update_fields=["token"])
    profile.refresh_from_db()
    assert get_wialon_api_token_from_user(profile.user) is None


@pytest.mark.django_db(transaction=True)
def test_get_wialon_api_token_from_user_success(profile):
    profile.set_wialon_api_token_and_save("abc123")
    profile.refresh_from_db()
    assert get_wialon_api_token_from_user(profile.user) == "abc123"
