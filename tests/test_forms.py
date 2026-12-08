import pytest

from terminusgps_notifier import forms


def test_command_execution_form_valid_data():
    form = forms.CommandExecutionForm(data={"user_id": 1, "command": "test"})
    assert form.is_valid()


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


def test_notification_dispatch_form_valid_data():
    form = forms.NotificationDispatchForm(
        data={"user_id": 1, "unit_id": 1, "message": "test", "msg_time_int": 0}
    )
    assert form.is_valid()


def test_notification_dispatch_dry_run():
    # dry_run not provided = False
    form = forms.NotificationDispatchForm(
        data={"user_id": 1, "unit_id": 1, "message": "test", "msg_time_int": 0}
    )
    assert form.is_valid()
    assert not form.cleaned_data["dry_run"]

    # dry_run provided as False = False
    form = forms.NotificationDispatchForm(
        data={
            "user_id": 1,
            "unit_id": 1,
            "message": "test",
            "msg_time_int": 0,
            "dry_run": False,
        }
    )
    assert form.is_valid()
    assert not form.cleaned_data["dry_run"]

    # dry_run provided as True = True
    form = forms.NotificationDispatchForm(
        data={
            "user_id": 1,
            "unit_id": 1,
            "message": "test",
            "msg_time_int": 0,
            "dry_run": True,
        }
    )
    assert form.is_valid()
    assert form.cleaned_data["dry_run"]
