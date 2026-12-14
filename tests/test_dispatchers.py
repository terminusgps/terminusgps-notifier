from unittest.mock import patch

import pytest
from django.http.response import async_to_sync

from terminusgps_notifier.dispatchers import (
    AWSNotificationDispatcher,
    DummyNotificationDispatcher,
    NotificationDispatcher,
    TwilioNotificationDispatcher,
    get_dispatchers,
)
from terminusgps_notifier.forms import NotificationDispatchForm


class MockNotificationDispatcher(NotificationDispatcher):
    pass


@pytest.fixture
def valid_dispatch_form():
    form = NotificationDispatchForm(
        data={"user_id": 1, "unit_id": 1, "message": "test", "msg_time_int": 0}
    )
    form.is_valid()
    return form


@pytest.mark.parametrize(
    "template_name,expected_message",
    [
        (
            "terminusgps_notifier/message_sms.txt",
            "[Dec. 31, 1969, 6 p.m.] test",
        ),
        (
            "terminusgps_notifier/message_voice.txt",
            "Hello from Terminus GPS! [Dec. 31, 1969, 6 p.m.] test",
        ),
    ],
)
def test_render_message(valid_dispatch_form, template_name, expected_message):
    dispatcher = DummyNotificationDispatcher(valid_dispatch_form)
    message = async_to_sync(dispatcher.render_message)(template_name)
    assert message.strip() == expected_message


def test_invalid_form_raises_valueerror():
    form = NotificationDispatchForm()
    assert not form.is_valid()
    with pytest.raises(ValueError):
        DummyNotificationDispatcher(form)


@pytest.mark.parametrize("method", ["sms", "voice"])
def test_send_notification_success(method):
    form = NotificationDispatchForm(
        data={"user_id": 1, "unit_id": 1, "message": "test", "msg_time_int": 0}
    )
    form.is_valid()
    with (
        patch.object(
            DummyNotificationDispatcher, "send_voice", return_value=None
        ) as mock_send_voice,
        patch.object(
            DummyNotificationDispatcher, "send_sms", return_value=None
        ) as mock_send_sms,
    ):
        dispatcher = DummyNotificationDispatcher(form)
        async_to_sync(dispatcher.send_notification)("+15555555555", method)
        if method == "sms":
            mock_send_sms.assert_called_once()
            mock_send_voice.assert_not_called()
        else:
            mock_send_voice.assert_called_once()
            mock_send_sms.assert_not_called()


@pytest.mark.parametrize("method", ["", "not_a_method"])
def test_dummy_send_notification_invalid_method(method):
    form = NotificationDispatchForm(
        data={"user_id": 1, "unit_id": 1, "message": "test", "msg_time_int": 0}
    )
    form.is_valid()
    with (
        patch.object(
            DummyNotificationDispatcher, "send_voice", return_value=None
        ) as mock_send_voice,
        patch.object(
            DummyNotificationDispatcher, "send_sms", return_value=None
        ) as mock_send_sms,
    ):
        dispatcher = DummyNotificationDispatcher(form)
        with pytest.raises(ValueError):
            async_to_sync(dispatcher.send_notification)("+15555555555", method)
        mock_send_voice.assert_not_called()
        mock_send_sms.assert_not_called()


@pytest.mark.dispatchers(name="aws")
def test_aws_notification_dispatcher_voice():
    form = NotificationDispatchForm(
        data={"user_id": 1, "unit_id": 1, "message": "test", "msg_time_int": 0}
    )
    form.is_valid()
    dispatcher = AWSNotificationDispatcher(form)
    result = async_to_sync(dispatcher.send_voice)(
        to_number="+15555555555",
        dry_run=True,
        message_type="TEXT",
        voice_id="MATTHEW",
        pool_arn="arn:aws:sms-voice:us-east-1:248189912897:pool/pool-521da27995b340cf8e93aad300b0825f",
        config_arn="arn:aws:sms-voice:us-east-1:248189912897:configuration-set/terminusgps-set-1",
        mppm="0.05",
        protect_id="protect-008af46a97644e0abe7738b8d5981f92",
    )
    assert result["ResponseMetadata"]["HTTPStatusCode"] == 200


@pytest.mark.dispatchers(name="aws")
def test_aws_notification_dispatcher_sms():
    form = NotificationDispatchForm(
        data={"user_id": 1, "unit_id": 1, "message": "test", "msg_time_int": 0}
    )
    form.is_valid()
    dispatcher = AWSNotificationDispatcher(form)
    result = async_to_sync(dispatcher.send_sms)(
        to_number="+15555555555",
        dry_run=True,
        ttl=300,
        pool_arn="arn:aws:sms-voice:us-east-1:248189912897:pool/pool-521da27995b340cf8e93aad300b0825f",
        config_arn="arn:aws:sms-voice:us-east-1:248189912897:configuration-set/terminusgps-set-1",
        mpps="0.05",
        protect_id="protect-008af46a97644e0abe7738b8d5981f92",
    )
    assert result["ResponseMetadata"]["HTTPStatusCode"] == 200


@pytest.mark.dispatchers(name="twilio")
def test_twilio_notification_dispatcher_voice():
    form = NotificationDispatchForm(
        data={"user_id": 1, "unit_id": 1, "message": "test", "msg_time_int": 0}
    )
    form.is_valid()
    dispatcher = TwilioNotificationDispatcher(form)
    result = async_to_sync(dispatcher.send_voice)(
        to_number="+12065556083",  # AWS Simulator
        dry_run=False,
        voice="woman",
        from_number=None,
    )
    assert result.status == "queued"


@pytest.mark.dispatchers(name="twilio")
def test_twilio_notification_dispatcher_sms():
    form = NotificationDispatchForm(
        data={"user_id": 1, "unit_id": 1, "message": "test", "msg_time_int": 0}
    )
    form.is_valid()
    dispatcher = TwilioNotificationDispatcher(form)
    result = async_to_sync(dispatcher.send_sms)(
        to_number="+12065556083", dry_run=False, from_number=None
    )
    assert result.status == "queued"


@pytest.mark.dispatchers(name="twilio")
def test_twilio_notification_dispatcher_sms_dry_run():
    form = NotificationDispatchForm(
        data={"user_id": 1, "unit_id": 1, "message": "test", "msg_time_int": 0}
    )
    form.is_valid()
    dispatcher = TwilioNotificationDispatcher(form)
    result = async_to_sync(dispatcher.send_sms)(
        to_number="+12065556083", dry_run=True, from_number=None
    )
    assert result is None


@pytest.mark.dispatchers(name="twilio")
def test_twilio_notification_dispatcher_voice_dry_run():
    form = NotificationDispatchForm(
        data={"user_id": 1, "unit_id": 1, "message": "test", "msg_time_int": 0}
    )
    form.is_valid()
    dispatcher = TwilioNotificationDispatcher(form)
    result = async_to_sync(dispatcher.send_voice)(
        to_number="+12065556083", dry_run=True, from_number=None
    )
    assert result is None


def test_get_dispatchers_invalid_method_raises_valueerror(settings):
    settings.NOTIFICATION_DISPATCHERS = {}
    form = NotificationDispatchForm(
        data={"user_id": 1, "unit_id": 1, "message": "test", "msg_time_int": 0}
    )
    form.is_valid()
    with pytest.raises(ValueError):
        get_dispatchers(form, method="sms")
