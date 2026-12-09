import pytest
from django.http.response import async_to_sync

from terminusgps_notifier.dispatchers import (
    AWSNotificationDispatcher,
    DummyNotificationDispatcher,
    TwilioNotificationDispatcher,
)
from terminusgps_notifier.forms import NotificationDispatchForm


def test_render_message():
    form = NotificationDispatchForm(
        data={"user_id": 1, "unit_id": 1, "message": "test", "msg_time_int": 0}
    )
    form.is_valid()
    dispatcher = DummyNotificationDispatcher(form)
    result = async_to_sync(dispatcher.render_message)(
        "terminusgps_notifier/message_sms.txt"
    )
    assert result.strip() == "[Dec. 31, 1969, 6 p.m.] test"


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
