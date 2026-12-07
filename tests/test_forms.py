from terminusgps_notifier import forms


def test_command_execution_form_valid_data():
    form = forms.CommandExecutionForm(
        data={"user_id": 1, "command": "test", "msg_time_int": 0}
    )
    assert form.is_valid()


def test_command_execution_form_dry_run():
    # dry_run not provided = False
    form = forms.CommandExecutionForm(
        data={"user_id": 1, "command": "test", "msg_time_int": 0}
    )
    assert form.is_valid()
    assert not form.cleaned_data["dry_run"]

    # dry_run provided as False = False
    form = forms.CommandExecutionForm(
        data={
            "user_id": 1,
            "command": "test",
            "msg_time_int": 0,
            "dry_run": False,
        }
    )
    assert form.is_valid()
    assert not form.cleaned_data["dry_run"]

    # dry_run provided as True = True
    form = forms.CommandExecutionForm(
        data={
            "user_id": 1,
            "command": "test",
            "msg_time_int": 0,
            "dry_run": True,
        }
    )
    assert form.is_valid()
    assert form.cleaned_data["dry_run"]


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
