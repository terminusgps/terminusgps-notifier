import datetime

import pytest

from terminusgps_notifier import forms


@pytest.mark.parametrize("link_type", [None, "", "tcp", "udp", "vrt", "gsm"])
def test_command_execution_link_type(link_type):
    form = forms.CommandExecutionForm(
        data={"user_id": 1, "command": "test", "link_type": link_type}
    )
    assert form.is_valid()
    assert (
        form.cleaned_data["link_type"] == link_type
        if link_type is not None
        else form.cleaned_data["link_type"] == ""
    )


@pytest.mark.parametrize("flags", [None, 0x0, 0x1, 0x2, 0x10])
def test_command_execution_flags(flags):
    form = forms.CommandExecutionForm(
        data={"user_id": 1, "command": "test", "flags": flags}
    )
    assert form.is_valid()
    assert (
        form.cleaned_data["flags"] == flags
        if flags is not None
        else form.cleaned_data["flags"] == ""
    )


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


@pytest.mark.parametrize(
    "data,errors",
    [
        (
            {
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
            },
            [],
        ),
        (
            {
                "ta": None,
                "td": None,
                "tz": 1,
                "ma": 0,
                "mmtd": 0,
                "cdt": 0,
                "mast": 0,
                "mpst": 0,
                "cp": 0,
                "fl": 0,
                "la": "en",
            },
            ["tz"],
        ),
        (
            {
                "ta": None,
                "td": None,
                "tz": 0,
                "ma": -1,
                "mmtd": 0,
                "cdt": 0,
                "mast": 0,
                "mpst": 0,
                "cp": 0,
                "fl": 0,
                "la": "en",
            },
            ["ma"],
        ),
        (
            {
                "ta": None,
                "td": None,
                "tz": 0,
                "ma": 0,
                "mmtd": 1,
                "cdt": 0,
                "mast": 0,
                "mpst": 0,
                "cp": 0,
                "fl": 0,
                "la": "en",
            },
            ["mmtd"],
        ),
        (
            {
                "ta": None,
                "td": None,
                "tz": 0,
                "ma": 0,
                "mmtd": 0,
                "cdt": -1,
                "mast": 0,
                "mpst": 0,
                "cp": 0,
                "fl": 0,
                "la": "en",
            },
            ["cdt"],
        ),
        (
            {
                "ta": None,
                "td": None,
                "tz": 0,
                "ma": 0,
                "mmtd": 0,
                "cdt": 1801,
                "mast": 0,
                "mpst": 0,
                "cp": 0,
                "fl": 0,
                "la": "en",
            },
            ["cdt"],
        ),
        (
            {
                "ta": None,
                "td": None,
                "tz": 0,
                "ma": 0,
                "mmtd": 0,
                "cdt": 0,
                "mast": -1,
                "mpst": 0,
                "cp": 0,
                "fl": 0,
                "la": "en",
            },
            ["mast"],
        ),
        (
            {
                "ta": None,
                "td": None,
                "tz": 0,
                "ma": 0,
                "mmtd": 0,
                "cdt": 0,
                "mast": 86401,
                "mpst": 0,
                "cp": 0,
                "fl": 0,
                "la": "en",
            },
            ["mast"],
        ),
        (
            {
                "ta": None,
                "td": None,
                "tz": 0,
                "ma": 0,
                "mmtd": 0,
                "cdt": 0,
                "mast": 0,
                "mpst": -1,
                "cp": 0,
                "fl": 0,
                "la": "en",
            },
            ["mpst"],
        ),
        (
            {
                "ta": None,
                "td": None,
                "tz": 0,
                "ma": 0,
                "mmtd": 0,
                "cdt": 0,
                "mast": 0,
                "mpst": 86401,
                "cp": 0,
                "fl": 0,
                "la": "en",
            },
            ["mpst"],
        ),
    ],
)
def test_create_notification_step_four_errors(data, errors):
    form = forms.CreateNotificationStepFourForm(data)
    assert form.is_valid() == bool(not errors)
    for error in errors:
        assert error in form.errors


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
