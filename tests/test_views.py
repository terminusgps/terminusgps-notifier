from unittest.mock import patch

import pytest
import wialon.api
from django.http import HttpResponse
from django.http.response import sync_to_async
from django.test import Client

import terminusgps_notifier.decorators
import terminusgps_notifier.dispatchers
import terminusgps_notifier.views
from terminusgps_notifier.forms import NotificationDispatchForm
from terminusgps_notifier.models import Profile
from terminusgps_notifier.views import send_notifications
from terminusgps_notifier.wialon import WialonAPIError


@pytest.fixture
def client():
    """Creates a test HTTP client."""
    return Client()


@pytest.fixture
def profile(django_user_model):
    """
    Creates a test user and profile.

    Username: 'testuser'
    Password: 'super_secure_password1!'

    """
    user = django_user_model.objects.create_user(
        username="testuser", password="super_secure_password1!"
    )
    return Profile.objects.create(user=user)


def test_send_notifications_one_dispatcher_fails(monkeypatch, settings):
    return


def test_send_notifications_all_dispatchers_fail(monkeypatch):
    @sync_to_async
    def mock_send_notification(self, *args, **kwargs):
        raise Exception

    monkeypatch.setattr(
        terminusgps_notifier.dispatchers.DummyNotificationDispatcher,
        "send_notification",
        mock_send_notification,
    )
    form = NotificationDispatchForm(
        {"unit_id": 1, "user_id": 1, "message": "test", "msg_time_int": 0}
    )
    form.is_valid()
    response = send_notifications(
        method="sms",
        phones=["+15555555555"],
        dispatchers=[
            terminusgps_notifier.dispatchers.DummyNotificationDispatcher(form)
        ],
    )
    assert response.status_code == 500


def test_send_notifications_success(monkeypatch):
    @sync_to_async
    def mock_send_notification(self, *args, **kwargs):
        return

    monkeypatch.setattr(
        terminusgps_notifier.dispatchers.DummyNotificationDispatcher,
        "send_notification",
        mock_send_notification,
    )
    form = NotificationDispatchForm(
        {"unit_id": 1, "user_id": 1, "message": "test", "msg_time_int": 0}
    )
    form.is_valid()
    response = send_notifications(
        method="sms",
        phones=["+15555555555"],
        dispatchers=[
            terminusgps_notifier.dispatchers.DummyNotificationDispatcher(form)
        ],
    )
    assert response.status_code == 200


def test_command_invalid_data_returns_400(client):
    """Fails if 400 wasn't returned for invalid form data."""
    response = client.post("/v3/command/1/")
    assert response.status_code == 400


def test_command_dry_run(client, django_user_model):
    """Fails if 200 wasn't returned for a command dry run."""
    assert django_user_model.objects.count() == 0
    response = client.post(
        "/v3/command/1/",
        data={"user_id": 1, "command": "test", "dry_run": True},
    )
    assert response.status_code == 200


@pytest.mark.django_db(transaction=True)
def test_command_success(client, profile):
    """Fails if a command wasn't successfully queued."""
    with (
        patch.object(
            wialon.api.Wialon,
            "token_login",
            return_value={
                "eid": "sid",
                "au": "testuser",
                "user": {"id": 1},
                "gis_sid": "gis_sid",
            },
        ),
        patch.object(
            wialon.api.Wialon, "unit_exec_cmd", create=True, return_value={}
        ),
        patch.object(
            wialon.api.Wialon,
            "core_logout",
            create=True,
            return_value={"error": 0},
        ),
    ):
        profile.set_wialon_api_token_and_save("abc123")
        response = client.post(
            "/v3/command/1/",
            data={
                "user_id": profile.user.pk,
                "command": "test",
                "dry_run": False,
            },
        )
        assert response.status_code == 200


@pytest.mark.django_db(transaction=True)
def test_command_wialonapierror(client, profile):
    """Fails if 500 wasn't returned after an unexpected Wialon API error."""
    with (
        patch.object(
            wialon.api.Wialon,
            "token_login",
            return_value={
                "eid": "sid",
                "au": "testuser",
                "user": {"id": 1},
                "gis_sid": "gis_sid",
            },
        ),
        patch.object(
            wialon.api.Wialon,
            "unit_exec_cmd",
            create=True,
            side_effect=WialonAPIError("Unknown error"),
        ),
        patch.object(
            wialon.api.Wialon,
            "core_logout",
            create=True,
            return_value={"error": 0},
        ),
    ):
        profile.set_wialon_api_token_and_save("abc123")
        response = client.post(
            "/v3/command/1/",
            data={
                "user_id": profile.user.pk,
                "command": "test",
                "dry_run": False,
            },
        )
        assert response.status_code == 500


@pytest.mark.django_db(transaction=True)
def test_command_no_profile_returns_404(client, profile):
    """Fails if 404 wasn't returned for a non-existent profile."""
    response = client.post(
        "/v3/command/1/",
        data={
            "dry_run": False,
            "user_id": profile.user.pk + 1,
            "msg_time_int": 0,
            "command": "test",
        },
    )
    assert response.status_code == 404


@pytest.mark.django_db(transaction=True)
def test_command_no_token_returns_403(client, profile):
    """Fails if 403 wasn't returned for a profile without a Wialon API token."""
    profile.token = None
    profile.save()
    profile.refresh_from_db()
    response = client.post(
        "/v3/command/1/",
        data={
            "dry_run": False,
            "user_id": profile.user.pk,
            "msg_time_int": 0,
            "command": "test",
        },
    )
    assert response.status_code == 403


def test_notify_invalid_method_returns_404(client):
    """Fails if 404 wasn't returned for an invalid method."""
    response = client.post("/v3/notify/not_a_method/")
    assert response.status_code == 404


def test_notify_invalid_form_returns_400(client):
    """Fails if 400 wasn't returned for invalid form data."""
    response = client.post(
        "/v3/notify/sms/", data={"user_id": 1, "unit_id": 12345678}
    )
    assert response.status_code == 400


@pytest.mark.django_db(transaction=True)
def test_notify_no_profile_returns_404(client, profile):
    """Fails if 404 wasn't returned for a non-existent profile."""
    response = client.post(
        "/v3/notify/sms/",
        data={
            "user_id": profile.user.pk + 1,
            "unit_id": 12345678,
            "message": "test",
            "msg_time_int": 0,
        },
    )
    assert response.status_code == 404


@pytest.mark.django_db(transaction=True)
def test_notify_invalid_subscription_returns_400(client, profile):
    """Fails if 400 wasn't returned for a profile with an inactive subscription."""
    with patch.object(Profile, "has_active_subscription", return_value=False):
        response = client.post(
            "/v3/notify/sms/",
            data={
                "user_id": profile.user.pk,
                "unit_id": 12345678,
                "message": "test",
                "msg_time_int": 0,
            },
        )
        assert response.status_code == 400


@pytest.mark.django_db(transaction=True)
def test_notify_max_messages_returns_400(client, profile):
    """Fails if 400 wasn't returned for a profile with maxxed messages."""
    profile.messages_count = 500
    profile.save(update_fields=["messages_count"])
    response = client.post(
        "/v3/notify/sms/",
        data={
            "user_id": profile.user.pk,
            "unit_id": 12345678,
            "message": "test",
            "msg_time_int": 0,
        },
    )
    assert response.status_code == 400


@pytest.mark.django_db(transaction=True)
def test_notify_no_phones_found_returns_204(client, profile):
    """Fails if 204 wasn't returned for a unit with no destination phone numbers."""
    with patch.object(
        Profile, "get_wialon_destination_phone_numbers", return_value=[]
    ):
        response = client.post(
            "/v3/notify/sms/",
            data={
                "user_id": profile.user.pk,
                "unit_id": 12345678,
                "message": "test",
                "msg_time_int": 0,
            },
        )
        assert response.status_code == 204


@pytest.mark.django_db(transaction=True)
def test_notify_success(client, profile):
    """Fails if two notifications were not successfully dispatched."""
    with (
        patch.object(
            Profile,
            "get_wialon_destination_phone_numbers",
            return_value=["+15555555555", "+15555555555"],
        ),
        patch(
            "terminusgps_notifier.views.send_notifications",
            return_value=HttpResponse(status=200),
        ) as mock_send,
    ):
        response = client.post(
            "/v3/notify/sms/",
            data={
                "user_id": profile.user.pk,
                "unit_id": 12345678,
                "message": "test",
                "msg_time_int": 0,
            },
        )
        assert response.status_code == 200
        mock_send.assert_called_once()
        profile.refresh_from_db()
        assert profile.messages_count == 2


@pytest.mark.django_db(transaction=True)
def test_register_non_post_gets_empty_form(client):
    """Fails if a non-POST request gets a bound form."""
    response = client.get(
        "/register/",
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
        "/register/",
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


def test_health_check_response(client):
    """Fails if 200 wasn't returned by the health check."""
    response = client.get("/v3/health/")
    assert response.status_code == 200


def test_wialon_login_url(client):
    """Fails if the Wialon login endpoint doesn't redirect to the correct webpage with query parameters."""
    response = client.get("/wialon/login/?access_type=-1&duration=0")
    assert response.status_code == 301
    url, query = response.url.split("?")
    assert "https://hosting.terminusgps.com/login.html" == url
    assert "access_type" in query
    assert "duration" in query


@pytest.mark.parametrize(
    "headers,template_name",
    [
        ({}, "terminusgps_notifier/home.html"),
        ({"HX-Request": "true"}, "terminusgps_notifier/home.html#main"),
        (
            {"HX-Request": "true", "HX-Boosted": "true"},
            "terminusgps_notifier/home.html",
        ),
        (
            {"HX-Request": "true", "HX-Boosted": "false"},
            "terminusgps_notifier/home.html#main",
        ),
    ],
)
def test_home_template(client, headers, template_name):
    """Fails if the view doesn't return 200 or used an unexpected template."""
    response = client.get("/", headers=headers)
    assert response.status_code == 200
    assert response.template_name == template_name


@pytest.mark.parametrize(
    "headers,template_name",
    [
        ({}, "terminusgps_notifier/contact.html"),
        ({"HX-Request": "true"}, "terminusgps_notifier/contact.html#main"),
        (
            {"HX-Request": "true", "HX-Boosted": "true"},
            "terminusgps_notifier/contact.html",
        ),
        (
            {"HX-Request": "true", "HX-Boosted": "false"},
            "terminusgps_notifier/contact.html#main",
        ),
    ],
)
def test_contact_template(client, headers, template_name):
    """Fails if the view doesn't return 200 or used an unexpected template."""
    response = client.get("/contact/", headers=headers)
    assert response.status_code == 200
    assert response.template_name == template_name


@pytest.mark.parametrize(
    "headers,template_name",
    [
        ({}, "terminusgps_notifier/terms.html"),
        ({"HX-Request": "true"}, "terminusgps_notifier/terms.html#main"),
        (
            {"HX-Request": "true", "HX-Boosted": "true"},
            "terminusgps_notifier/terms.html",
        ),
        (
            {"HX-Request": "true", "HX-Boosted": "false"},
            "terminusgps_notifier/terms.html#main",
        ),
    ],
)
def test_terms_template(client, headers, template_name):
    """Fails if the view doesn't return 200 or used an unexpected template."""
    response = client.get("/terms/", headers=headers)
    assert response.status_code == 200
    assert response.template_name == template_name


@pytest.mark.parametrize(
    "headers,template_name",
    [
        ({}, "terminusgps_notifier/privacy.html"),
        ({"HX-Request": "true"}, "terminusgps_notifier/privacy.html#main"),
        (
            {"HX-Request": "true", "HX-Boosted": "true"},
            "terminusgps_notifier/privacy.html",
        ),
        (
            {"HX-Request": "true", "HX-Boosted": "false"},
            "terminusgps_notifier/privacy.html#main",
        ),
    ],
)
def test_privacy_template(client, headers, template_name):
    """Fails if the view doesn't return 200 or used an unexpected template."""
    response = client.get("/privacy/", headers=headers)
    assert response.status_code == 200
    assert response.template_name == template_name


def test_source_code_url(client):
    """Fails if the source code endpoint doesn't redirect to the correct webpage."""
    response = client.get("/source/")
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
    response = client.get("/dashboard/")
    assert response.status_code == 200
    assert Profile.objects.get(user=user)


@pytest.mark.django_db(transaction=True)
def test_dashboard_access_token_saved_to_profile(client, profile):
    """Fails if a new access token wasn't saved to the profile."""
    client.force_login(profile.user)
    assert not profile.token
    client.get("/dashboard/", query_params={"access_token": "abc123"})
    profile.refresh_from_db()
    assert profile.token == "abc123"


@pytest.mark.django_db(transaction=True)
def test_dashboard_context(client, profile):
    """Fails if any expected context variables were missing from the response."""
    client.force_login(profile.user)
    response = client.get("/dashboard/")
    assert response.context_data["profile"] == profile
    assert response.context_data["subscribed"]
    assert "/dashboard/" in response.context_data["wialon_redirect_uri"]


@pytest.mark.django_db(transaction=True)
def test_detail_notifications_context(client, profile):
    client.force_login(profile.user)
    with (
        patch.object(
            terminusgps_notifier.views,
            "get_notifications",
            return_value=[{"id": 1, "n": "test", "txt": "test"}],
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get("/notifications/1/1/details/")
    assert response.status_code == 200
    assert response.context_data["object"]["id"] == 1
    assert response.context_data["object"]["n"] == "test"
    assert response.context_data["object"]["txt"] == "test"


@pytest.mark.django_db(transaction=True)
def test_detail_notifications_wialonapierror(client, profile):
    client.force_login(profile.user)
    with (
        patch.object(
            terminusgps_notifier.views,
            "get_notifications",
            side_effect=WialonAPIError("Unknown error"),
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get("/notifications/1/1/details/")
    assert response.status_code == 200
    assert response.context_data["object"] is None


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("force_refresh", [True, False])
def test_list_resources_refresh(client, profile, force_refresh):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "core_search_items",
            create=True,
            return_value={
                "items": [
                    {
                        "id": 1,
                        "nm": "Resource #1",
                        "cls": 3,
                        "mu": 1,
                        "uacl": 0,
                    }
                ]
            },
        ) as mock_core_search_items,
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get(
            f"/resources/list/?refresh={'on' if force_refresh else 'off'}"
        )
    assert response.status_code == 200
    mock_core_search_items.assert_called_once_with(
        **{
            "spec": {
                "itemsType": "avl_resource",
                "propName": "sys_name",
                "propValueMask": "*",
                "propType": "property",
                "sortType": "sys_name",
            },
            "force": int(force_refresh),
            "from": 0,
            "to": 0,
            "flags": 1,
        }
    )


@pytest.mark.django_db(transaction=True)
def test_list_resources_context(client, profile):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "core_search_items",
            create=True,
            return_value={
                "items": [
                    {
                        "id": 1,
                        "nm": "Resource #1",
                        "cls": 3,
                        "mu": 1,
                        "uacl": 0,
                    }
                ]
            },
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get("/resources/list/")
    assert response.status_code == 200
    assert response.context_data["object_list"][0]["id"] == 1
    assert response.context_data["object_list"][0]["nm"] == "Resource #1"
    assert response.context_data["object_list"][0]["cls"] == 3
    assert response.context_data["object_list"][0]["mu"] == 1
    assert response.context_data["object_list"][0]["uacl"] == 0


@pytest.mark.django_db(transaction=True)
def test_list_resources_wialonapierror(client, profile):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "core_search_items",
            create=True,
            side_effect=WialonAPIError("Unknown error"),
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get("/resources/list/")
    assert response.status_code == 200
    assert len(response.context_data["object_list"]) == 0


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("force_refresh", [True, False])
def test_select_resources_refresh(client, profile, force_refresh):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "core_search_items",
            create=True,
            return_value={
                "items": [
                    {
                        "id": 1,
                        "nm": "Resource #1",
                        "cls": 3,
                        "mu": 1,
                        "uacl": 0,
                    }
                ]
            },
        ) as mock_core_search_items,
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get(
            f"/resources/select/?refresh={'on' if force_refresh else 'off'}"
        )
    assert response.status_code == 200
    mock_core_search_items.assert_called_once_with(
        **{
            "spec": {
                "itemsType": "avl_resource",
                "propName": "sys_name",
                "propValueMask": "*",
                "propType": "property",
                "sortType": "sys_name",
            },
            "force": int(force_refresh),
            "from": 0,
            "to": 0,
            "flags": 1,
        }
    )


@pytest.mark.django_db(transaction=True)
def test_select_resources_context(client, profile):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "core_search_items",
            create=True,
            return_value={
                "items": [
                    {
                        "id": 1,
                        "nm": "Resource #1",
                        "cls": 3,
                        "mu": 1,
                        "uacl": 0,
                    }
                ]
            },
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get("/resources/select/")
    assert response.status_code == 200
    assert response.context_data["object_list"][0]["id"] == 1
    assert response.context_data["object_list"][0]["nm"] == "Resource #1"
    assert response.context_data["object_list"][0]["cls"] == 3
    assert response.context_data["object_list"][0]["mu"] == 1
    assert response.context_data["object_list"][0]["uacl"] == 0


@pytest.mark.django_db(transaction=True)
def test_select_resources_wialonapierror(client, profile):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "core_search_items",
            create=True,
            side_effect=WialonAPIError("Unknown error"),
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get("/resources/select/")
    assert response.status_code == 200
    assert len(response.context_data["object_list"]) == 0


@pytest.mark.django_db(transaction=True)
def test_select_geofences_context(client, profile):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "resource_get_zone_data",
            create=True,
            return_value=[
                {"id": 1, "n": "Geofence #1", "ct": 0},
                {"id": 2, "n": "Geofence #2", "ct": 0},
            ],
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get("/resources/1/geofences/")
    assert response.status_code == 200
    assert response.context_data["object_list"][0][0] == "1:0"
    assert response.context_data["object_list"][0][1] == "Geofence #1"
    assert response.context_data["object_list"][1][0] == "2:0"
    assert response.context_data["object_list"][1][1] == "Geofence #2"


@pytest.mark.django_db(transaction=True)
def test_select_geofences_wialonapierror(client, profile):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "resource_get_zone_data",
            create=True,
            side_effect=WialonAPIError("Unknown error"),
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get("/resources/1/geofences/")
    assert response.status_code == 200
    assert len(response.context_data["object_list"]) == 0


@pytest.mark.django_db(transaction=True)
def test_detail_resources_context(client, profile):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "core_search_item",
            create=True,
            return_value={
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
            },
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get("/resources/1/details/")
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
def test_detail_resources_wialonapierror(client, profile):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "core_search_item",
            create=True,
            side_effect=WialonAPIError("Unknown error"),
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get("/resources/1/details/")
    assert response.status_code == 200
    assert "object" in response.context_data
    assert response.context_data["object"] is None


@pytest.mark.django_db(transaction=True)
def test_select_units_no_resource_raises_http404(client, profile):
    client.force_login(profile.user)
    with patch.object(
        terminusgps_notifier.decorators,
        "wialon_session_is_valid",
        return_value=True,
    ):
        response = client.get("/units/select/")
    assert response.status_code == 404


@pytest.mark.django_db(transaction=True)
def test_select_units_empty_items_type(client, profile):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "core_search_items",
            create=True,
            return_value={
                "items": [
                    {"id": 1, "nm": "Unit #1"},
                    {"id": 2, "nm": "Unit #2"},
                ]
            },
        ) as mock_core_search_items,
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get("/units/select/", query_params={"resource": 1})
    assert response.status_code == 200
    assert "object_list" in response.context_data
    mock_core_search_items.assert_called_once_with(
        **{
            "spec": {
                "itemsType": "avl_unit",
                "propName": "sys_name,sys_billing_account_guid",
                "propValueMask": "*,1",
                "propType": "property,property",
                "sortType": "sys_name",
            },
            "force": 0,
            "from": 0,
            "to": 0,
            "flags": 1,
        }
    )


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("items_type", ["avl_unit", "avl_unit_group"])
def test_select_units_explicit_items_type(client, profile, items_type):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "core_search_items",
            create=True,
            return_value={
                "items": [
                    {"id": 1, "nm": "Unit/Group #1"},
                    {"id": 2, "nm": "Unit/Group #2"},
                ]
            },
        ) as mock_core_search_items,
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get(
            "/units/select/",
            query_params={"resource": 1, "items_type": items_type},
        )
    assert response.status_code == 200
    assert "object_list" in response.context_data
    mock_core_search_items.assert_called_once_with(
        **{
            "spec": {
                "itemsType": items_type,
                "propName": "sys_name,sys_billing_account_guid",
                "propValueMask": "*,1",
                "propType": "property,property",
                "sortType": "sys_name",
            },
            "force": 0,
            "from": 0,
            "to": 0,
            "flags": 1,
        }
    )


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("refresh", ["on", "off"])
def test_select_units_refresh(client, profile, refresh):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "core_search_items",
            create=True,
            return_value={
                "items": [
                    {"id": 1, "nm": "Unit #1"},
                    {"id": 2, "nm": "Unit #2"},
                ]
            },
        ) as mock_core_search_items,
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get(
            "/units/select/", query_params={"resource": 1, "refresh": refresh}
        )
    assert response.status_code == 200
    assert "object_list" in response.context_data
    mock_core_search_items.assert_called_once_with(
        **{
            "spec": {
                "itemsType": "avl_unit",
                "propName": "sys_name,sys_billing_account_guid",
                "propValueMask": "*,1",
                "propType": "property,property",
                "sortType": "sys_name",
            },
            "force": int(refresh == "on"),
            "from": 0,
            "to": 0,
            "flags": 1,
        }
    )


@pytest.mark.django_db(transaction=True)
def test_select_units_wialonapierror(client, profile):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "core_search_items",
            create=True,
            side_effect=WialonAPIError("Unknown error"),
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get("/units/select/", query_params={"resource": 1})
    assert response.status_code == 200
    assert "object_list" in response.context_data
    assert len(response.context_data["object_list"]) == 0


@pytest.mark.django_db(transaction=True)
def test_create_notification_step_one_get(client, profile):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "core_search_items",
            create=True,
            return_value={
                "items": [
                    {"id": 1, "nm": "Resource #1"},
                    {"id": 2, "nm": "Resource #2"},
                ]
            },
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get(
            "/notifications/create/step-one/", query_params={"resource": 1}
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
def test_create_notification_step_one_get_wialonapierror(client, profile):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "core_search_items",
            create=True,
            side_effect=WialonAPIError("Unknown error"),
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.get("/notifications/create/step-one/")
    assert response.status_code == 200
    assert "object_list" in response.context_data
    assert len(response.context_data["object_list"]) == 0


@pytest.mark.django_db(transaction=True)
def test_create_notification_step_one_post_redirects(client, profile):
    client.force_login(profile.user)
    with (
        patch.object(
            wialon.api.Wialon,
            "core_search_items",
            create=True,
            return_value={
                "items": [
                    {"id": 1, "nm": "Resource #1"},
                    {"id": 2, "nm": "Resource #2"},
                ]
            },
        ),
        patch.object(
            terminusgps_notifier.decorators,
            "wialon_session_is_valid",
            return_value=True,
        ),
    ):
        response = client.post(
            "/notifications/create/step-one/",
            data={"units": [1, 2, 3], "resource": 1},
        )
    assert response.status_code == 302
    assert response.url == "/notifications/create/step-two/"
    assert "step_one_data" in client.session
    assert client.session["step_one_data"]["itemId"] == "1"
    assert client.session["step_one_data"]["un"] == ["1", "2", "3"]
