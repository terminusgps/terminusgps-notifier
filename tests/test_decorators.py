import random
import string

import pytest
import wialon.api
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.backends.signed_cookies import SessionStore
from django.http import Http404, HttpResponse
from django.template.response import TemplateResponse
from django.test import RequestFactory

import terminusgps_notifier.decorators
from terminusgps_notifier.decorators import (
    get_wialon_api_token_from_user,
    htmx_template,
    persistent_wialon_session,
)


@pytest.fixture(scope="function")
def http_request():
    factory = RequestFactory()
    request = factory.get("/")
    request.session = SessionStore()
    request.session.update({"wialon_sid": "abc123"})
    request.user = AnonymousUser()
    request._messages = FallbackStorage(request)
    return request


@pytest.fixture(scope="function")
def htmx_request():
    factory = RequestFactory()
    request = factory.get("/", headers={"HX-Request": "true"})
    request.session = SessionStore()
    request.session.update({"wialon_sid": "abc123"})
    request.user = AnonymousUser()
    request._messages = FallbackStorage(request)
    return request


@pytest.fixture(scope="function")
def boosted_request():
    factory = RequestFactory()
    request = factory.get(
        "/", headers={"HX-Request": "true", "HX-Boosted": "true"}
    )
    request.session = SessionStore()
    request.session.update({"wialon_sid": "abc123"})
    request.user = AnonymousUser()
    request._messages = FallbackStorage(request)
    return request


def test_persistent_wialon_session_valid_session_continued(
    monkeypatch, http_request
):
    """Fails if a valid Wialon API session wasn't continued."""

    @persistent_wialon_session
    def decorated_view(http_request):
        return HttpResponse(status=200)

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )

    response = decorated_view(http_request)

    assert response.status_code == 200
    assert http_request.session["wialon_sid"] == "abc123"


def test_persistent_wialon_session_invalid_session_with_token_refreshed(
    monkeypatch, http_request, login_success
):
    """Fails if an invalid Wialon API session wasn't refreshed."""

    @persistent_wialon_session
    def decorated_view(http_request):
        return HttpResponse(status=200)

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
    monkeypatch.setattr(
        wialon.api.Wialon,
        "token_login",
        lambda self, *args, **kwargs: login_success,
    )

    response = decorated_view(http_request)

    assert response.status_code == 200
    assert http_request.session["wialon_sid"] == login_success["eid"]


def test_persistent_wialon_session_invalid_session_no_token_redirects(
    monkeypatch, http_request
):
    """Fails if an invalid Wialon API session with no user API token saved doesn't redirect."""

    @persistent_wialon_session
    def decorated_view(http_request):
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

    response = decorated_view(http_request)

    assert response.status_code == 302
    assert "wialon_sid" not in http_request.session


@pytest.mark.django_db(transaction=True)
def test_get_wialon_api_token_from_user_no_profile(django_user_model):
    """Fails if :py:exec:`Http404` isn't returned for a non-existent user."""
    user = django_user_model.objects.create_user(
        username="".join(random.choices(string.ascii_lowercase, k=24)),
        password="super_secure_password1!",
    )
    with pytest.raises(Http404):
        get_wialon_api_token_from_user(user)


@pytest.mark.django_db(transaction=True)
def test_get_wialon_api_token_from_user_no_token(profile):
    """Fails if :py:obj:`None` wasn't returned for a profile without a token."""
    profile.token = None
    profile.save(update_fields=["token"])
    profile.refresh_from_db()
    assert not profile.token
    assert get_wialon_api_token_from_user(profile.user) is None


@pytest.mark.django_db(transaction=True)
def test_get_wialon_api_token_from_user_success(profile):
    """Fails if the existing Wialon API token wasn't retrieved."""
    profile.set_wialon_api_token_and_save("abc123")
    profile.refresh_from_db()
    result = get_wialon_api_token_from_user(profile.user)
    assert profile.token == result


@pytest.mark.django_db(transaction=True)
def test_htmx_template(
    http_request, htmx_request, boosted_request, settings, tmp_path
):
    settings.TEMPLATES = [
        {
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "DIRS": [tmp_path],
            "APP_DIRS": True,
            "OPTIONS": {
                "context_processors": [
                    "django.template.context_processors.request",
                    "django.contrib.auth.context_processors.auth",
                    "django.contrib.messages.context_processors.messages",
                ],
                "autoescape": False,
            },
        }
    ]

    template_path = tmp_path / "test.html"
    template_path.write_text(
        "outer{% partialdef main %}inner{% endpartialdef main %}{% partial main %}"
    )

    @htmx_template("test.html")
    def decorated_view(http_request):
        return TemplateResponse(http_request, http_request.template_name)

    response = decorated_view(http_request)
    assert response.template_name == "test.html"
    response.render()
    assert response.text == "outerinner"

    response = decorated_view(htmx_request)
    assert response.template_name == "test.html#main"
    response.render()
    assert response.text == "inner"

    response = decorated_view(boosted_request)
    assert response.template_name == "test.html"
    response.render()
    assert response.text == "outerinner"
