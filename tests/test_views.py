import datetime
from urllib.parse import quote, urlencode

import pytest
import wialon.api
from django.http import HttpResponse
from django.http.response import sync_to_async
from django.urls import reverse
from wialon.api import WialonError

import terminusgps_notifier.decorators
import terminusgps_notifier.dispatchers
import terminusgps_notifier.views
from terminusgps_notifier.forms import (
    NotificationDispatchForm,
    WialonNotificationTrigger,
)
from terminusgps_notifier.models import Profile
from terminusgps_notifier.views import send_notifications


@pytest.fixture(scope="module")
def dispatch_form():
    """A valid notification dispatch form. (:py:meth:`dispatch_form.is_valid()` always returns :py:obj:`True`)"""
    return NotificationDispatchForm(
        {"unit_id": 1, "user_id": 1, "message": "test", "msg_time_int": 0}
    )


@pytest.mark.django_db(transaction=True)
def test_send_notifications_all_dispatchers_fail(monkeypatch, dispatch_form):
    @sync_to_async
    def mock_send_notification(self, *args, **kwargs):
        raise Exception

    monkeypatch.setattr(
        terminusgps_notifier.dispatchers.DummyNotificationDispatcher,
        "send_notification",
        mock_send_notification,
    )
    response = send_notifications(
        method="sms",
        phones=["+15555555555"],
        dispatchers=[
            terminusgps_notifier.dispatchers.DummyNotificationDispatcher(
                dispatch_form
            )
        ],
    )
    assert response.status_code == 500


@pytest.mark.django_db(transaction=True)
def test_send_notification_one_dispatcher_fails(
    monkeypatch, dispatch_form, caplog
):
    class AnotherDummyNotificationDispatcher(
        terminusgps_notifier.dispatchers.DummyNotificationDispatcher
    ):
        pass

    @sync_to_async
    def mock_send_notification_success(self, *args, **kwargs):
        return

    @sync_to_async
    def mock_send_notification_failure(self, *args, **kwargs):
        raise Exception

    monkeypatch.setattr(
        terminusgps_notifier.dispatchers.DummyNotificationDispatcher,
        "send_notification",
        mock_send_notification_failure,
    )
    monkeypatch.setattr(
        AnotherDummyNotificationDispatcher,
        "send_notification",
        mock_send_notification_success,
    )

    response = send_notifications(
        method="sms",
        phones=["+15555555555"],
        dispatchers=[
            terminusgps_notifier.dispatchers.DummyNotificationDispatcher(
                dispatch_form
            ),
            AnotherDummyNotificationDispatcher(dispatch_form),
        ],
    )
    assert response.status_code == 200
    assert "DummyNotificationDispatcher failed" in caplog.text
    assert "Dispatched via AnotherDummyNotificationDispatcher" in caplog.text


@pytest.mark.django_db(transaction=True)
def test_send_notifications_success(monkeypatch, dispatch_form):
    @sync_to_async
    def mock_send_notification(self, *args, **kwargs):
        return

    monkeypatch.setattr(
        terminusgps_notifier.dispatchers.DummyNotificationDispatcher,
        "send_notification",
        mock_send_notification,
    )
    response = send_notifications(
        method="sms",
        phones=["+15555555555"],
        dispatchers=[
            terminusgps_notifier.dispatchers.DummyNotificationDispatcher(
                dispatch_form
            )
        ],
    )
    assert response.status_code == 200


@pytest.mark.django_db(transaction=True)
def test_command_invalid_data_returns_400(client):
    """Fails if 400 wasn't returned for invalid form data."""
    response = client.post(
        reverse("terminusgps_notifier:command", kwargs={"unit_id": 1})
    )
    assert response.status_code == 400


@pytest.mark.django_db(transaction=True)
def test_command_dry_run_returns_200(client):
    """Fails if 200 wasn't returned for a command dry run."""
    response = client.post(
        reverse("terminusgps_notifier:command", kwargs={"unit_id": 1}),
        data={"user_id": 1, "command": "test", "dry_run": True},
    )
    assert response.status_code == 200


@pytest.mark.django_db(transaction=True)
def test_command_success(
    monkeypatch, client, profile, login_success, logout_success
):
    """Fails if a command wasn't successfully queued."""

    monkeypatch.setattr(
        wialon.api.Wialon,
        "token_login",
        lambda self, *args, **kwargs: login_success,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "unit_exec_cmd",
        lambda self, *args, **kwargs: {},
        raising=False,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_logout",
        lambda self, *args, **kwargs: logout_success,
        raising=False,
    )
    profile.set_wialon_api_token_and_save("abc123")

    response = client.post(
        reverse("terminusgps_notifier:command", kwargs={"unit_id": 1}),
        data={"user_id": profile.user.pk, "command": "test", "dry_run": False},
    )
    assert response.status_code == 200


@pytest.mark.django_db(transaction=True)
def test_command_wialonerror(
    monkeypatch, client, profile, login_success, logout_success
):
    """Fails if 500 wasn't returned after an unexpected Wialon API error."""

    def mock_unit_exec_cmd(self, *args, **kwargs):
        raise WialonError(6, "Unknown error")

    monkeypatch.setattr(
        wialon.api.Wialon,
        "token_login",
        lambda self, *args, **kwargs: login_success,
    )
    monkeypatch.setattr(
        wialon.api.Wialon, "unit_exec_cmd", mock_unit_exec_cmd, raising=False
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_logout",
        lambda self, *args, **kwargs: logout_success,
        raising=False,
    )
    profile.set_wialon_api_token_and_save("abc123")

    response = client.post(
        reverse("terminusgps_notifier:command", kwargs={"unit_id": 1}),
        data={"user_id": profile.user.pk, "command": "test", "dry_run": False},
    )

    assert response.status_code == 500


@pytest.mark.django_db(transaction=True)
def test_command_no_profile_returns_404(client, profile):
    """Fails if 404 wasn't returned for a non-existent profile."""
    response = client.post(
        reverse("terminusgps_notifier:command", kwargs={"unit_id": 1}),
        data={
            "dry_run": False,
            "user_id": profile.user.pk + 99,
            "msg_time_int": 0,
            "command": "test",
        },
    )
    assert response.status_code == 404


@pytest.mark.django_db(transaction=True)
def test_command_no_token_returns_403(caplog, client, profile):
    """Fails if 403 wasn't returned for a profile without a Wialon API token."""
    profile.token = None
    profile.save()
    profile.refresh_from_db()

    response = client.post(
        reverse("terminusgps_notifier:command", kwargs={"unit_id": 1}),
        data={
            "dry_run": False,
            "user_id": profile.user.pk,
            "msg_time_int": 0,
            "command": "test",
        },
    )

    assert response.status_code == 403
    assert (
        f"Failed to retrieve token for user '{profile.user}'"
        in caplog.messages
    )


@pytest.mark.django_db(transaction=True)
def test_notify_invalid_method_returns_404(client):
    """Fails if 404 wasn't returned for an invalid method."""
    response = client.post(
        reverse(
            "terminusgps_notifier:notify", kwargs={"method": "not_a_method"}
        )
    )

    assert response.status_code == 404


@pytest.mark.parametrize("method", ["sms", "voice"])
def test_notify_invalid_form_returns_400(client, method):
    """Fails if 400 wasn't returned for invalid form data."""
    response = client.post(
        reverse("terminusgps_notifier:notify", kwargs={"method": method}),
        data={"user_id": 1, "unit_id": 12345678},
    )
    assert response.status_code == 400


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("method", ["sms", "voice"])
def test_notify_no_profile_returns_404(client, profile, method):
    """Fails if 404 wasn't returned for a non-existent profile."""
    response = client.post(
        reverse("terminusgps_notifier:notify", kwargs={"method": method}),
        data={
            "user_id": profile.user.pk + 99,
            "unit_id": 12345678,
            "message": "test",
            "msg_time_int": 0,
        },
    )
    assert response.status_code == 404


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("method", ["sms", "voice"])
def test_notify_invalid_subscription_returns_400(
    monkeypatch, client, profile, method
):
    """Fails if 400 wasn't returned for a profile with an inactive subscription."""
    monkeypatch.setattr(
        Profile, "has_active_subscription", lambda self, *args, **kwargs: False
    )
    response = client.post(
        reverse("terminusgps_notifier:notify", kwargs={"method": method}),
        data={
            "user_id": profile.user.pk,
            "unit_id": 12345678,
            "message": "test",
            "msg_time_int": 0,
        },
    )
    assert response.status_code == 400


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("method", ["sms", "voice"])
def test_notify_max_messages_returns_400(monkeypatch, client, profile, method):
    """Fails if 400 wasn't returned for a profile with maxxed messages."""
    monkeypatch.setattr(
        Profile, "has_active_subscription", lambda self, *args, **kwargs: True
    )
    profile.messages_count = 500
    profile.save(update_fields=["messages_count"])
    response = client.post(
        reverse("terminusgps_notifier:notify", kwargs={"method": method}),
        data={
            "user_id": profile.user.pk,
            "unit_id": 12345678,
            "message": "test",
            "msg_time_int": 0,
        },
    )
    assert response.status_code == 400


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("method", ["sms", "voice"])
def test_notify_no_phones_found_returns_204(
    monkeypatch, client, profile, method
):
    """Fails if 204 wasn't returned for a unit with no destination phone numbers."""

    def mock_get_wialon_destination_phone_numbers(self, *args, **kwargs):
        return []

    monkeypatch.setattr(
        Profile,
        "get_wialon_destination_phone_numbers",
        mock_get_wialon_destination_phone_numbers,
    )
    response = client.post(
        reverse("terminusgps_notifier:notify", kwargs={"method": method}),
        data={
            "user_id": profile.user.pk,
            "unit_id": 12345678,
            "message": "test",
            "msg_time_int": 0,
        },
    )
    assert response.status_code == 204


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("method", ["sms", "voice"])
def test_notify_success(monkeypatch, client, profile, method):
    """Fails if two notifications were not successfully dispatched via `method`."""

    def mock_get_wialon_destination_phone_numbers(self, *args, **kwargs):
        return ["+15555555555", "+15555555555"]

    def mock_send_notifications(*args, **kwargs):
        return HttpResponse(status=200)

    monkeypatch.setattr(
        Profile,
        "get_wialon_destination_phone_numbers",
        mock_get_wialon_destination_phone_numbers,
    )
    monkeypatch.setattr(
        terminusgps_notifier.views,
        "send_notifications",
        mock_send_notifications,
    )

    response = client.post(
        reverse("terminusgps_notifier:notify", kwargs={"method": method}),
        data={
            "user_id": profile.user.pk,
            "unit_id": 12345678,
            "message": "test",
            "msg_time_int": 0,
        },
    )
    profile.refresh_from_db()

    assert response.status_code == 200
    assert profile.messages_count == 2


@pytest.mark.django_db(transaction=True)
def test_register_non_post_gets_empty_form(client):
    """Fails if a non-POST request gets a bound form."""
    response = client.get(
        reverse("terminusgps_notifier:register"),
        data={
            "email": "testuser@domain.com",
            "username": "testuser",
            "password1": "super_secure_password1!",
            "password2": "super_secure_password1!",
        },
    )

    assert response.context_data["form"]["email"].value() is None
    assert response.context_data["form"]["username"].value() is None
    assert response.context_data["form"]["password1"].value() is None
    assert response.context_data["form"]["password2"].value() is None


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("username", ["testuser_0", "testuser_1"])
def test_register_success(client, django_user_model, username):
    """Fails if 302 wasn't returned after successfully registering a new account."""
    response = client.post(
        reverse("terminusgps_notifier:register"),
        data={
            "first_name": "test",
            "last_name": "user",
            "username": username,
            "email": "testuser@domain.com",
            "password1": "super_secure_password1!",
            "password2": "super_secure_password1!",
        },
    )

    assert response.status_code == 302
    assert django_user_model.objects.get(username=username)


@pytest.mark.django_db(transaction=True)
def test_health_check_response(client):
    """Fails if 200 wasn't returned by the health check."""
    response = client.get(reverse("terminusgps_notifier:health check"))

    assert response.status_code == 200


@pytest.mark.django_db(transaction=True)
def test_wialon_login_url(client):
    """Fails if the Wialon login endpoint doesn't redirect to the correct webpage with query parameters."""
    response = client.get(
        reverse("terminusgps_notifier:wialon login"),
        query_params={"access_type": -1, "duration": 0},
    )
    assert response.status_code == 301
    url, query = response.url.split("?")
    assert "https://hosting.terminusgps.com/login.html" == url
    assert "access_type" in query
    assert "duration" in query


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    "target",
    [
        reverse("terminusgps_notifier:home"),
        reverse("terminusgps_notifier:register"),
        reverse("terminusgps_notifier:login"),
        reverse("terminusgps_notifier:contact"),
        reverse("terminusgps_notifier:terms"),
        reverse("terminusgps_notifier:privacy"),
        reverse("terminusgps_notifier:health check"),
    ],
)
def test_anonymous_get(client, target):
    """Fails if 200 wasn't returned for an anonymous GET request to url."""
    response = client.get(target)
    assert response.status_code == 200


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    "target_url,expected_url",
    [
        (reverse("terminusgps_notifier:wialon login"), "terminusgps.com"),
        (reverse("terminusgps_notifier:source"), "github.com"),
    ],
)
def test_anonymous_redirect(client, target_url, expected_url):
    """Fails if 301 wasn't returned for an anonymous GET request to url."""
    response = client.get(target_url)
    assert response.status_code == 301
    assert expected_url in response.url


@pytest.mark.django_db(transaction=True)
def test_source_code_url(client):
    """Fails if the source code endpoint doesn't redirect to the correct webpage."""
    response = client.get(reverse("terminusgps_notifier:source"))
    assert response.status_code == 301
    assert (
        response.url == "https://github.com/terminusgps/terminusgps-notifier"
    )


@pytest.mark.django_db(transaction=True)
def test_dashboard_non_existent_profile(client, django_user_model):
    """Fails if a new profile wasn't created for the test user."""
    user = django_user_model.objects.create_user(
        username="testuser_0", password="super_secure_password1!"
    )
    client.force_login(user)
    response = client.get(reverse("terminusgps_notifier:dashboard"))
    assert response.status_code == 200
    assert Profile.objects.get(user=user)


@pytest.mark.django_db(transaction=True)
def test_dashboard_access_token_saved_to_profile(client, profile):
    """Fails if a new access token wasn't saved to the profile."""
    client.force_login(profile.user)
    assert not profile.token
    client.get(
        reverse("terminusgps_notifier:dashboard"),
        query_params={"access_token": "abc123"},
    )
    profile.refresh_from_db()
    assert profile.token == "abc123"


@pytest.mark.django_db(transaction=True)
def test_dashboard_context(client, profile):
    """Fails if any expected context variables were missing from the response."""
    client.force_login(profile.user)
    response = client.get(reverse("terminusgps_notifier:dashboard"))
    assert response.context_data["profile"] == profile
    assert response.context_data["subscribed"]
    assert (
        reverse("terminusgps_notifier:dashboard")
        in response.context_data["wialon_redirect_uri"]
    )


@pytest.mark.django_db(transaction=True)
def test_detail_notifications_context(monkeypatch, client, profile):
    def mock_resource_get_notification_data(*args, **kwargs):
        return [{"id": 1, "n": "test", "txt": "test"}]

    monkeypatch.setattr(
        wialon.api.Wialon,
        "resource_get_notification_data",
        mock_resource_get_notification_data,
        raising=False,
    )
    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse(
            "terminusgps_notifier:detail notifications",
            kwargs={"resource_id": "1", "notification_id": "1"},
        )
    )

    assert response.status_code == 200
    assert response.context_data["object"]["id"] == 1
    assert response.context_data["object"]["n"] == "test"
    assert response.context_data["object"]["txt"] == "test"


@pytest.mark.django_db(transaction=True)
def test_detail_notifications_wialonapierror(monkeypatch, client, profile):
    def mock_resource_get_notification_data(*args, **kwargs):
        raise WialonError(6, "Unknown error")

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "resource_get_notification_data",
        mock_resource_get_notification_data,
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse(
            "terminusgps_notifier:detail notifications",
            kwargs={"resource_id": "1", "notification_id": "1"},
        )
    )

    assert response.status_code == 200
    assert response.context_data["object"] is None


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("force_refresh", [True, False])
def test_list_resources_refresh(monkeypatch, client, profile, force_refresh):
    def mock_core_search_items(self, *args, **kwargs):
        if force_refresh:
            assert kwargs["force"] == 1
        else:
            assert kwargs["force"] == 0
        return {
            "items": [
                {"id": 1, "nm": "Resource #1", "cls": 3, "mu": 1, "uacl": 0}
            ]
        }

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        mock_core_search_items,
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse("terminusgps_notifier:list resources"),
        query_params={"refresh": "on" if force_refresh else "off"},
    )

    assert response.status_code == 200


@pytest.mark.django_db(transaction=True)
def test_list_resources_context(monkeypatch, client, profile):
    def mock_core_search_items(self, *args, **kwargs):
        return {
            "items": [
                {"id": 1, "nm": "Resource #1", "cls": 3, "mu": 1, "uacl": 0}
            ]
        }

    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        mock_core_search_items,
        raising=False,
    )
    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    client.force_login(profile.user)

    response = client.get("/resources/list/")

    assert response.status_code == 200
    assert response.context_data["object_list"][0]["id"] == 1
    assert response.context_data["object_list"][0]["nm"] == "Resource #1"
    assert response.context_data["object_list"][0]["cls"] == 3
    assert response.context_data["object_list"][0]["mu"] == 1
    assert response.context_data["object_list"][0]["uacl"] == 0


@pytest.mark.django_db(transaction=True)
def test_list_resources_wialonapierror(monkeypatch, client, profile):
    def mock_core_search_items(self, *args, **kwargs):
        raise WialonError(6, "Unknown error")

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        mock_core_search_items,
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(reverse("terminusgps_notifier:list resources"))

    assert response.status_code == 200
    assert len(response.context_data["object_list"]) == 0


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("force_refresh", [True, False])
def test_select_resources_refresh(monkeypatch, client, profile, force_refresh):
    def mock_core_search_items(self, *args, **kwargs):
        if force_refresh:
            assert kwargs["force"] == 1
        else:
            assert kwargs["force"] == 0
        return {
            "items": [
                {"id": 1, "nm": "Resource #1", "cls": 3, "mu": 1, "uacl": 0}
            ]
        }

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        mock_core_search_items,
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse("terminusgps_notifier:select resources"),
        query_params={"refresh": "on" if force_refresh else "off"},
    )
    response.render()

    assert response.status_code == 200
    assert '<option value="1">Resource #1</option>' in response.text


@pytest.mark.django_db(transaction=True)
def test_select_resources_context(monkeypatch, client, profile):
    def mock_core_search_items(self, *args, **kwargs):
        return {
            "items": [
                {"id": 1, "nm": "Resource #1", "cls": 3, "mu": 1, "uacl": 0},
                {"id": 2, "nm": "Resource #2", "cls": 3, "mu": 1, "uacl": 0},
            ]
        }

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        mock_core_search_items,
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(reverse("terminusgps_notifier:select resources"))
    response.render()

    assert response.status_code == 200
    assert "object_list" in response.context_data
    assert response.context_data["object_list"][0]["id"] == 1
    assert response.context_data["object_list"][1]["id"] == 2


@pytest.mark.django_db(transaction=True)
def test_select_resources_wialonapierror(monkeypatch, client, profile):
    def mock_core_search_items(self, *args, **kwargs):
        raise WialonError(6, "Unknown error")

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        mock_core_search_items,
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(reverse("terminusgps_notifier:select resources"))

    assert response.status_code == 200
    assert len(response.context_data["object_list"]) == 0


@pytest.mark.django_db(transaction=True)
def test_select_resources_partial_template(monkeypatch, client, profile):
    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        lambda self, *args, **kwargs: {
            "items": [
                {"id": 1, "nm": "Resource #1"},
                {"id": 2, "nm": "Resource #2"},
            ]
        },
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse("terminusgps_notifier:select resources"),
        headers={"HX-Request": "true"},
    )
    response.render()

    assert response.status_code == 200
    assert "<!DOCTYPE html>" not in response.text
    assert '<option value="1">Resource #1</option>' in response.text
    assert '<option value="2">Resource #2</option>' in response.text


@pytest.mark.django_db(transaction=True)
def test_select_resources_full_template(monkeypatch, client, profile):
    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        lambda self, *args, **kwargs: {
            "items": [
                {"id": 1, "nm": "Resource #1"},
                {"id": 2, "nm": "Resource #2"},
            ]
        },
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(reverse("terminusgps_notifier:select resources"))
    response.render()

    assert response.status_code == 200
    assert "<!DOCTYPE html>" in response.text
    assert '<option value="1">Resource #1</option>' in response.text
    assert '<option value="2">Resource #2</option>' in response.text


@pytest.mark.django_db(transaction=True)
def test_select_geofences_context(monkeypatch, client, profile):
    def mock_resource_get_zone_data(self, *args, **kwargs):
        return [
            {"id": 1, "n": "Geofence #1", "ct": 0},
            {"id": 2, "n": "Geofence #2", "ct": 0},
        ]

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "resource_get_zone_data",
        mock_resource_get_zone_data,
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse(
            "terminusgps_notifier:select geofences", kwargs={"resource_id": 1}
        )
    )

    assert response.status_code == 200
    assert response.context_data["object_list"][0][0] == "1:0"
    assert response.context_data["object_list"][0][1] == "Geofence #1"
    assert response.context_data["object_list"][1][0] == "2:0"
    assert response.context_data["object_list"][1][1] == "Geofence #2"


@pytest.mark.django_db(transaction=True)
def test_select_geofences_wialonapierror(monkeypatch, client, profile):
    def mock_resource_get_zone_data(self, *args, **kwargs):
        raise WialonError(6, "Unknown error")

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "resource_get_zone_data",
        mock_resource_get_zone_data,
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse(
            "terminusgps_notifier:select geofences", kwargs={"resource_id": 1}
        )
    )

    assert response.status_code == 200
    assert len(response.context_data["object_list"]) == 0


@pytest.mark.django_db(transaction=True)
def test_detail_resources_context(monkeypatch, client, profile):
    def mock_core_search_item(self, *args, **kwargs):
        return {
            "item": {
                "nm": "Resource #1",
                "cls": 3,
                "id": 1,
                "mu": 1,
                "uacl": 0,
                "unf": {
                    "1": {"id": 1, "n": "Notification #1", "ct": 0},
                    "2": {"id": 2, "n": "Notification #2", "ct": 0},
                },
                "ct": 0,
            }
        }

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_item",
        mock_core_search_item,
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse(
            "terminusgps_notifier:detail resources",
            kwargs={"resource_id": "1"},
        )
    )

    assert response.status_code == 200
    assert response.context_data["object"]["nm"] == "Resource #1"
    assert response.context_data["object"]["id"] == 1
    assert response.context_data["object"]["cls"] == 3
    assert response.context_data["object"]["mu"] == 1
    assert response.context_data["object"]["uacl"] == 0
    assert response.context_data["object"]["unf"]["1"]["id"] == 1
    assert (
        response.context_data["object"]["unf"]["1"]["n"] == "Notification #1"
    )
    assert response.context_data["object"]["unf"]["2"]["id"] == 2
    assert (
        response.context_data["object"]["unf"]["2"]["n"] == "Notification #2"
    )


@pytest.mark.django_db(transaction=True)
def test_detail_resources_wialonapierror(monkeypatch, client, profile):
    def mock_core_search_item(self, *args, **kwargs):
        raise WialonError(6, "Unknown error")

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_item",
        mock_core_search_item,
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse(
            "terminusgps_notifier:detail resources",
            kwargs={"resource_id": "1"},
        )
    )

    assert response.status_code == 200
    assert "object" in response.context_data
    assert response.context_data["object"] is None


@pytest.mark.django_db(transaction=True)
def test_select_units_no_resource_raises_http404(monkeypatch, client, profile):
    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    client.force_login(profile.user)

    response = client.get(reverse("terminusgps_notifier:select units"))

    assert response.status_code == 404


@pytest.mark.django_db(transaction=True)
def test_select_units_empty_items_type(monkeypatch, client, profile):
    def mock_core_search_items(self, *args, **kwargs):
        assert kwargs["spec"]["itemsType"] == "avl_unit"
        return {
            "items": [{"id": 1, "nm": "Unit #1"}, {"id": 2, "nm": "Unit #2"}]
        }

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        mock_core_search_items,
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse("terminusgps_notifier:select units"),
        query_params={"resource": 1},
    )

    assert response.status_code == 200
    assert "object_list" in response.context_data


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("items_type", ["avl_unit", "avl_unit_group"])
def test_select_units_explicit_items_type(
    monkeypatch, client, profile, items_type
):
    def mock_core_search_items(self, *args, **kwargs):
        assert kwargs["spec"]["itemsType"] == items_type
        return {
            "items": [
                {"id": 1, "nm": "Unit/Group #1"},
                {"id": 2, "nm": "Unit/Group #2"},
            ]
        }

    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        mock_core_search_items,
        raising=False,
    )
    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse("terminusgps_notifier:select units"),
        query_params={"resource": 1, "items_type": items_type},
    )

    assert response.status_code == 200
    assert "object_list" in response.context_data


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("refresh", ["on", "off"])
def test_select_units_refresh(monkeypatch, client, profile, refresh):
    def mock_core_search_items(self, *args, **kwargs):
        assert "force" in kwargs
        if refresh == "on":
            assert kwargs["force"] == 1
        else:
            assert kwargs["force"] == 0
        return {
            "items": [{"id": 1, "nm": "Unit #1"}, {"id": 2, "nm": "Unit #2"}]
        }

    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        mock_core_search_items,
        raising=False,
    )
    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse("terminusgps_notifier:select units"),
        query_params={"resource": 1, "refresh": refresh},
    )

    assert response.status_code == 200
    assert "object_list" in response.context_data


@pytest.mark.django_db(transaction=True)
def test_select_units_wialonapierror(monkeypatch, client, profile):
    def mock_core_search_items(self, *args, **kwargs):
        raise WialonError(6, "Unknown error")

    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        mock_core_search_items,
        raising=False,
    )
    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse("terminusgps_notifier:select units"),
        query_params={"resource": 1},
    )

    assert response.status_code == 200
    assert "object_list" in response.context_data
    assert len(response.context_data["object_list"]) == 0


@pytest.mark.django_db(transaction=True)
def test_create_notification_step_one_get(monkeypatch, client, profile):
    def mock_core_search_items(self, *args, **kwargs):
        return {
            "items": [
                {"id": 1, "nm": "Resource #1"},
                {"id": 2, "nm": "Resource #2"},
            ]
        }

    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        mock_core_search_items,
        raising=False,
    )
    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse("terminusgps_notifier:create notification step one"),
        query_params={"resource": 1},
    )

    assert response.status_code == 200
    assert "object_list" in response.context_data
    assert response.context_data["object_list"][0]["id"] == 1
    assert response.context_data["object_list"][0]["nm"] == "Resource #1"
    assert response.context_data["object_list"][1]["id"] == 2
    assert response.context_data["object_list"][1]["nm"] == "Resource #2"
    assert "selected" in response.context_data
    assert response.context_data["selected"] == "1"


@pytest.mark.django_db(transaction=True)
def test_create_notification_step_one_get_wialonapierror(
    monkeypatch, client, profile
):
    def mock_core_search_items(self, *args, **kwargs):
        raise WialonError(6, "Unknown error")

    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        mock_core_search_items,
        raising=False,
    )
    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse("terminusgps_notifier:create notification step one")
    )

    assert response.status_code == 200
    assert "object_list" in response.context_data
    assert len(response.context_data["object_list"]) == 0


@pytest.mark.django_db(transaction=True)
def test_create_notification_step_one_post_redirects(
    monkeypatch, client, profile
):
    def mock_core_search_items(self, *args, **kwargs):
        return {
            "items": [
                {"id": 1, "nm": "Resource #1"},
                {"id": 2, "nm": "Resource #2"},
            ]
        }

    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        mock_core_search_items,
        raising=False,
    )
    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    client.force_login(profile.user)

    response = client.post(
        reverse("terminusgps_notifier:create notification step one"),
        data={"units": [1, 2, 3], "resource": 1},
    )

    assert response.status_code == 302
    assert response.url == reverse(
        "terminusgps_notifier:create notification step two"
    )
    assert "step_one_data" in client.session
    assert client.session["step_one_data"]["itemId"] == "1"
    assert client.session["step_one_data"]["un"] == ["1", "2", "3"]


@pytest.mark.django_db(transaction=True)
def test_create_notification_step_two_get(monkeypatch, client, profile):
    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse("terminusgps_notifier:create notification step two")
    )

    assert response.status_code == 200
    assert "triggers" in response.context_data


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    "t,p",
    [
        ("alarm", {}),
        ("driver", {"driver_code_mask": "*", "flags": "0"}),
        ("trailer", {"driver_code_mask": "*", "flags": "0"}),
    ],
)
def test_create_notification_step_two_post(monkeypatch, client, profile, t, p):
    def mock_core_search_items(self, *args, **kwargs):
        return {}

    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_items",
        mock_core_search_items,
        raising=False,
    )
    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    client.force_login(profile.user)

    response = client.post(
        reverse("terminusgps_notifier:create notification step two"),
        data={"t": t} | p,
    )

    assert response.status_code == 302
    assert response.url == reverse(
        "terminusgps_notifier:create notification step three"
    )
    assert "step_two_data" in client.session
    assert "trg" in client.session["step_two_data"]
    assert client.session["step_two_data"]["trg"] == {"t": t, "p": p}


@pytest.mark.django_db(transaction=True)
def test_create_notification_step_three_get(client, profile):
    client.force_login(profile.user)
    response = client.get(
        reverse("terminusgps_notifier:create notification step three")
    )
    assert response.status_code == 200


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    "name,message,method",
    [
        ("test_0", "message with space", "sms"),
        ("test_1", "messagew@withweird1#chars", "sms"),
        ("test_2", "message with space", "voice"),
        ("test_3", "messagew@withweird1#chars", "voice"),
    ],
)
def test_create_notification_step_three_post(
    client, profile, name, message, method
):
    client.force_login(profile.user)

    response = client.post(
        reverse("terminusgps_notifier:create notification step three"),
        data={"name": name, "message": message, "method": method},
    )

    assert response.status_code == 302
    assert response.url == reverse(
        "terminusgps_notifier:create notification step four"
    )
    assert "step_three_data" in client.session
    assert client.session["step_three_data"]["n"] == name
    assert quote(message) in client.session["step_three_data"]["txt"]
    assert method in client.session["step_three_data"]["act"][0]["p"]["url"]


@pytest.mark.django_db(transaction=True)
def test_create_notification_step_four_get(client, profile):
    client.force_login(profile.user)

    response = client.get(
        reverse("terminusgps_notifier:create notification step four")
    )

    assert response.status_code == 200
    assert "timezones" in response.context_data
    assert "form" in response.context_data


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    "data",
    [
        {
            "tz": 0,
            "ma": 0,
            "mmtd": 3600,
            "cdt": 0,
            "mast": 0,
            "mpst": 0,
            "cp": 3600,
            "fl": 0,
            "la": "en",
        },
        {
            "tz": 0,
            "ma": 0,
            "mmtd": 3600,
            "cdt": 0,
            "mast": 0,
            "mpst": 0,
            "cp": 3600,
            "fl": 1,
            "la": "en",
        },
        {
            "tz": 0,
            "ma": 0,
            "mmtd": 3600,
            "cdt": 0,
            "mast": 0,
            "mpst": 0,
            "cp": 3600,
            "fl": 2,
            "la": "en",
        },
    ],
)
def test_create_notification_step_four_post(client, profile, data):
    client.force_login(profile.user)

    now = datetime.datetime.now()
    later = now + datetime.timedelta(hours=1)
    response = client.post(
        reverse("terminusgps_notifier:create notification step four"),
        data=data | {"ta": now, "td": later},
    )

    assert response.status_code == 302
    assert response.url == reverse(
        "terminusgps_notifier:create notification step review"
    )
    assert "step_four_data" in client.session
    assert "fl" in client.session["step_four_data"]
    assert client.session["step_four_data"]["fl"] == data["fl"]


@pytest.mark.django_db(transaction=True)
def test_create_notification_step_review_get(monkeypatch, client, profile):
    def mock_resource_update_notification(self, *args, **kwargs):
        return

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "resource_update_notification",
        mock_resource_update_notification,
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse("terminusgps_notifier:create notification step review")
    )

    assert "params" in response.context_data


@pytest.mark.django_db(transaction=True)
def test_create_notification_step_review_success(monkeypatch, client, profile):
    def mock_resource_update_notification(self, *args, **kwargs):
        assert "itemId" in kwargs
        assert "un" in kwargs
        assert "trg" in kwargs
        assert "txt" in kwargs
        assert "act" in kwargs
        assert "ta" in kwargs
        assert "td" in kwargs
        assert "tz" in kwargs
        assert "ma" in kwargs
        assert "mmtd" in kwargs
        assert "cdt" in kwargs
        assert "mast" in kwargs
        assert "mpst" in kwargs
        assert "cp" in kwargs
        assert "fl" in kwargs
        assert "la" in kwargs

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "resource_update_notification",
        mock_resource_update_notification,
        raising=False,
    )
    client.force_login(profile.user)

    session = client.session
    session["step_one_data"] = {"itemId": 1, "un": [1, 2, 3]}
    session["step_two_data"] = {"trg": {"t": "alarm", "p": {}}}
    session["step_three_data"] = {
        "txt": urlencode(
            {
                "user_id": 1,
                "unit_id": "%UNIT_ID%",
                "message": "test",
                "msg_time_int": "%MSG_TIME_INT%",
                "location": "%LOCATION%",
                "unit_name": "%UNIT%",
            },
            safe="%",
            quote_via=quote,
        ),
        "act": [
            {
                "t": "push_messages",
                "p": {
                    "url": "https://api.terminusgps.com/v3/notify/sms/",
                    "get": 0,
                },
            }
        ],
    }
    session["step_four_data"] = {
        "ta": 0,
        "td": 0,
        "tz": 0,
        "ma": 0,
        "mmtd": 0,
        "cdt": 0,
        "mast": 0,
        "mpst": 0,
        "cp": 0,
        "fl": 0,
        "la": "en",
    }
    session.save()

    response = client.post(
        reverse("terminusgps_notifier:create notification step review"),
        data={},
    )

    assert response.status_code == 302
    assert response.url == reverse(
        "terminusgps_notifier:detail resources", kwargs={"resource_id": 1}
    )
    assert "step_one_data" not in client.session
    assert "step_two_data" not in client.session
    assert "step_three_data" not in client.session
    assert "step_four_data" not in client.session


@pytest.mark.django_db(transaction=True)
def test_create_notification_step_review_wialonerror(
    monkeypatch, client, profile
):
    def mock_resource_update_notification(self, *args, **kwargs):
        raise WialonError(6, "Unknown error")

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "resource_update_notification",
        mock_resource_update_notification,
        raising=False,
    )
    client.force_login(profile.user)

    response = client.post(
        reverse("terminusgps_notifier:create notification step review"),
        data={},
    )

    assert response.status_code == 200


@pytest.mark.django_db(transaction=True)
def test_trigger_parameters_form_get_without_t_returns_404(client):
    response = client.get(
        reverse("terminusgps_notifier:trigger parameters form")
    )

    assert response.status_code == 404


@pytest.mark.django_db(transaction=True)
def test_trigger_parameters_form_get_with_invalid_trigger_returns_404(client):
    response = client.get(
        reverse("terminusgps_notifier:trigger parameters form"),
        query_params={"t": "spam"},
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "trigger", [t for t, _ in WialonNotificationTrigger.choices]
)
@pytest.mark.django_db(transaction=True)
def test_trigger_parameters_form_context(client, trigger):
    response = client.get(
        reverse("terminusgps_notifier:trigger parameters form"),
        query_params={"t": trigger},
    )

    assert response.status_code == 200
    assert "form" in response.context_data


@pytest.mark.django_db(transaction=True)
def test_unit_name_success(monkeypatch, client, profile):
    def mock_core_search_item(*args, **kwargs):
        return {"item": {"nm": "test"}}

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_item",
        mock_core_search_item,
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse("terminusgps_notifier:unit name", kwargs={"unit_id": 1})
    )

    assert response.status_code == 200
    assert "name" in response.context_data
    assert response.context_data["name"] == "test"


@pytest.mark.django_db(transaction=True)
def test_unit_name_wialonapierror(monkeypatch, client, profile):
    def mock_core_search_item(*args, **kwargs):
        raise WialonError(6, "Unknown error")

    monkeypatch.setattr(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        lambda sid: True,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_item",
        mock_core_search_item,
        raising=False,
    )
    client.force_login(profile.user)

    response = client.get(
        reverse("terminusgps_notifier:unit name", kwargs={"unit_id": 1})
    )

    assert response.status_code == 200
    assert "name" in response.context_data
    assert response.context_data["name"] is None
