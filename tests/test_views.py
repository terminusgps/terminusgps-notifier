from unittest.mock import patch

import pytest
from django.test import Client

from terminusgps_notifier.models import Profile


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def profile(django_user_model):
    user = django_user_model.objects.create_user(
        username="testuser", password="super_secure_password1!"
    )
    return Profile.objects.create(user=user)


def test_command_invalid_data_returns_400(client):
    response = client.post("/v3/command/1/")
    assert response.status_code == 400


def test_command_valid_data_returns_200(client):
    response = client.post(
        "/v3/command/1/",
        data={
            "dry_run": True,
            "user_id": 1,
            "msg_time_int": 0,
            "command": "test",
        },
    )
    assert response.status_code == 200


@pytest.mark.django_db(transaction=True)
def test_command_no_profile_returns_404(client, profile):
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
def test_no_token_returns_403(client, profile):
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
    response = client.post("/v3/notify/not_a_method/")
    assert response.status_code == 404


def test_notify_invalid_form_returns_400(client):
    response = client.post(
        "/v3/notify/sms/", data={"user_id": 1, "unit_id": 12345678}
    )
    assert response.status_code == 400


@pytest.mark.django_db(transaction=True)
def test_notify_no_profile_returns_404(client, profile):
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
