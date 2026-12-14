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


def login_success(self, *args, **kwargs):
    return {
        "eid": "sid",
        "au": "testuser",
        "user": {"id": 1},
        "gis_sid": "gis_sid",
    }


def logout_success(self, *args, **kwargs):
    return {"error": 0}


@pytest.fixture
def profile(django_user_model):
    user = django_user_model.objects.create_user(
        username="testuser", password="super_secure_password1!"
    )
    return Profile.objects.create(user=user)


@pytest.fixture
def http_request():
    factory = RequestFactory()
    request = factory.get("/")
    request.session = SessionStore()
    request.session.update({"wialon_sid": "abc123"})
    request.user = AnonymousUser()
    request._messages = FallbackStorage(request)
    return request


def test_persistent_wialon_session_valid_session_continued(
    monkeypatch, http_request
):
    @persistent_wialon_session
    def test_func(http_request):
        return HttpResponse(status=200)

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    response = test_func(http_request)
    assert response.status_code == 200
    assert http_request.session["wialon_sid"] == "abc123"


def test_persistent_wialon_session_invalid_session_with_token_refreshed(
    monkeypatch, http_request
):
    @persistent_wialon_session
    def test_func(http_request):
        return HttpResponse(status=200)

    def mock_token_login(self, *args, **kwargs):
        return {
            "eid": "def456",
            "au": "testuser",
            "user": {"id": 1},
            "gis_sid": "gis_sid",
        }

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: False,
    )
    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "get_wialon_api_token_from_user",
        lambda *args, **kwargs: "super_secure_token1!",
    )
    monkeypatch.setattr(wialon.api.Wialon, "token_login", mock_token_login)

    response = test_func(http_request)

    assert response.status_code == 200
    assert http_request.session["wialon_sid"] == "def456"


def test_persistent_wialon_session_invalid_session_no_token_redirects(
    monkeypatch, http_request
):
    @persistent_wialon_session
    def test_func(http_request):
        return HttpResponse(status=200)

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: False,
    )
    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "get_wialon_api_token_from_user",
        lambda *args, **kwargs: None,
    )

    response = test_func(http_request)

    assert response.status_code == 302
    assert "wialon_sid" not in http_request.session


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
