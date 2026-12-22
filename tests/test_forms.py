import datetime

import pytest
import wialon.api

from terminusgps_notifier import forms


@pytest.mark.parametrize("link_type", [None, "", "tcp", "udp", "vrt", "gsm"])
def test_command_execution_link_type(link_type):
    form = forms.CommandExecutionForm(
        data={"user_id": 1, "command": "test", "link_type": link_type}
    )
    assert form.is_valid()
    if link_type is None:
        assert form.cleaned_data["link_type"] == ""
    else:
        assert form.cleaned_data["link_type"] == link_type


@pytest.mark.parametrize("flags", [None, 0x0, 0x1, 0x2, 0x10])
def test_command_execution_flags(flags):
    form = forms.CommandExecutionForm(
        data={"user_id": 1, "command": "test", "flags": flags}
    )
    assert form.is_valid()
    if flags is None:
        assert form.cleaned_data["flags"] == ""
    else:
        assert form.cleaned_data["flags"] == flags


@pytest.mark.parametrize("timeout", [-1, "abc"])
def test_command_execution_invalid_timeout(timeout):
    form = forms.CommandExecutionForm(
        data={"user_id": 1, "command": "test", "timeout": timeout}
    )
    assert not form.is_valid()
    assert "timeout" in form.errors


@pytest.mark.parametrize("timeout", [None, 300, 0])
def test_command_execution_valid_timeout(timeout):
    form = forms.CommandExecutionForm(
        data={"user_id": 1, "command": "test", "timeout": timeout}
    )
    assert form.is_valid()
    assert form.cleaned_data["timeout"] == timeout


@pytest.mark.parametrize("dry_run", [None, False, True])
def test_command_execution_form_dry_run(dry_run):
    form = forms.CommandExecutionForm(
        data={"user_id": 1, "command": "test", "dry_run": dry_run}
    )
    assert form.is_valid()
    assert form.cleaned_data["dry_run"] == bool(dry_run)


@pytest.mark.parametrize("dry_run", [None, False, True])
def test_notification_dispatch_dry_run(dry_run):
    form = forms.NotificationDispatchForm(
        data={
            "user_id": 1,
            "unit_id": 1,
            "message": "test",
            "msg_time_int": 0,
            "dry_run": dry_run,
        }
    )
    assert form.is_valid()
    assert form.cleaned_data["dry_run"] == bool(dry_run)


def test_create_notification_step_four_clean_ta_and_td():
    now = datetime.datetime.now()
    form = forms.CreateNotificationStepFourForm(
        data={
            "ta": now,
            "td": now + datetime.timedelta(days=1),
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
    )
    assert form.is_valid()
    assert form.cleaned_data["ta"] == int(now.timestamp())
    assert form.cleaned_data["td"] == int(
        (now + datetime.timedelta(days=1)).timestamp()
    )

    form = forms.CreateNotificationStepFourForm(
        data={
            "ta": None,
            "td": None,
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
    )
    assert form.is_valid()
    assert form.cleaned_data["ta"] == 0
    assert form.cleaned_data["td"] == 0


def test_notification_resource_form_invalid_session(monkeypatch, http_request):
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
    form = forms.NotificationResourceForm(http_request)
    assert form.fields["resource"].choices[0] == (1, "Resource #1")
    assert form.fields["resource"].choices[1] == (2, "Resource #2")
