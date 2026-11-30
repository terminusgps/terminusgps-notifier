import pytest
from django.test import Client


@pytest.fixture
def client():
    return Client()


def test_command_view_with_no_data_returns_400(client):
    response = client.post("/v3/command/1/")
    assert response.status_code == 400


def test_command_view(client):
    response = client.post(
        "/v3/command/1/",
        data={
            "user_id": 1,
            "command": "Pulse Open",
            "msg_time_int": 0,
            "dry_run": False,
            "link_type": "cheeks",
        },
    )
    assert response.status_code == 400


def test_notify_invalid_method_returns_404(client):
    response = client.post("/v3/notify/not_a_method/")
    assert response.status_code == 404


def test_notify_invalid_form_returns_400(client):
    response = client.post(
        "/v3/notify/sms/", data={"user_id": 1, "unit_id": 12345678}
    )
    assert response.status_code == 400


@pytest.mark.django_db
def test_notify_non_existent_profile_returns_404(client):
    response = client.post(
        "/v3/notify/sms/",
        data={
            "user_id": 1,
            "unit_id": 12345678,
            "message": "test",
            "msg_time_int": 0,
        },
    )
    assert response.status_code == 404
