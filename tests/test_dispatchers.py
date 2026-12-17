import pytest

from terminusgps_notifier.dispatchers import (
    AWSNotificationDispatcher,
    DummyNotificationDispatcher,
    NotificationDispatcher,
    TwilioNotificationDispatcher,
    get_dispatchers,
)
from terminusgps_notifier.forms import NotificationDispatchForm


class ConcreteNotificationDispatcher(NotificationDispatcher):
    async def send_voice(
        self, to_number: str, dry_run: bool = False, **kwargs
    ):
        return await super().send_voice(to_number, dry_run=dry_run, **kwargs)

    async def send_sms(self, to_number: str, dry_run: bool = False, **kwargs):
        return await super().send_sms(to_number, dry_run=dry_run, **kwargs)


@pytest.fixture
def valid_form():
    return NotificationDispatchForm(
        data={"user_id": 1, "unit_id": 1, "message": "test", "msg_time_int": 0}
    )


@pytest.mark.asyncio
async def test_send_voice_not_implemented(valid_form):
    """Fails if a dispatcher without :py:meth:`send_voice` implemented doesn't raise :py:exec:`NotImplementedError`."""
    dispatcher = ConcreteNotificationDispatcher(valid_form)

    with pytest.raises(NotImplementedError, match="Subclasses must implement"):
        await dispatcher.send_voice("+15555555555", dry_run=False)


@pytest.mark.asyncio
async def test_send_sms_not_implemented(valid_form):
    """Fails if a dispatcher without :py:meth:`send_sms` implemented doesn't raise :py:exec:`NotImplementedError`."""
    dispatcher = ConcreteNotificationDispatcher(valid_form)

    with pytest.raises(NotImplementedError, match="Subclasses must implement"):
        await dispatcher.send_sms("+15555555555", dry_run=False)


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
@pytest.mark.asyncio
async def test_render_message(valid_form, template_name, expected_message):
    """Fails if :py:meth:`render_message` produces an unexpected result."""
    dispatcher = DummyNotificationDispatcher(valid_form)
    message = await dispatcher.render_message(template_name)
    assert message.strip() == expected_message


def test_invalid_form_raises_valueerror():
    """Fails if a dispatcher with an invalid form provided doesn't raise :py:exec:`ValueError` on initialization."""
    form = NotificationDispatchForm()
    assert not form.is_valid()

    with pytest.raises(ValueError):
        DummyNotificationDispatcher(form)


@pytest.mark.parametrize("method", ["sms", "voice"])
@pytest.mark.asyncio
async def test_send_notification_success(valid_form, method):
    """Fails if :py:meth:`send_notification` doesn't succeed for an arbitrary dispatcher."""
    dispatcher = DummyNotificationDispatcher(valid_form)

    await dispatcher.send_notification(to_number="+15555555555", method=method)


@pytest.mark.parametrize(
    "dispatcher_cls",
    [
        DummyNotificationDispatcher,
        AWSNotificationDispatcher,
        TwilioNotificationDispatcher,
    ],
)
@pytest.mark.asyncio
async def test_send_notification_invalid_method(
    monkeypatch, valid_form, dispatcher_cls
):
    """Fails if :py:meth:`send_notification` doesn't raise :py:exec:`ValueError` when provided with an invalid method."""

    async def mock_send_voice(self, *args, **kwargs):
        return

    async def mock_send_sms(self, *args, **kwargs):
        return

    monkeypatch.setattr(dispatcher_cls, "send_voice", mock_send_voice)
    monkeypatch.setattr(dispatcher_cls, "send_sms", mock_send_sms)
    dispatcher = dispatcher_cls(valid_form)

    with pytest.raises(ValueError):
        await dispatcher.send_notification(
            "+15555555555", method="not_a_method"
        )


@pytest.mark.dispatchers(name="aws")
@pytest.mark.asyncio
async def test_aws_notification_dispatcher_voice(valid_form):
    """Fails if :py:meth:`send_voice` doesn't succeed for an AWS notification dispatcher."""
    dispatcher = AWSNotificationDispatcher(valid_form)

    result = await dispatcher.send_voice(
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
@pytest.mark.asyncio
async def test_aws_notification_dispatcher_sms(valid_form):
    """Fails if :py:meth:`send_sms` doesn't succeed for an AWS notification dispatcher."""
    dispatcher = AWSNotificationDispatcher(valid_form)

    result = await dispatcher.send_sms(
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
@pytest.mark.asyncio
async def test_twilio_notification_dispatcher_voice(valid_form):
    """Fails if :py:meth:`send_voice` doesn't succeed for a Twilio notification dispatcher."""
    dispatcher = TwilioNotificationDispatcher(valid_form)

    result = await dispatcher.send_voice(
        to_number="+12065556083",  # AWS Simulator
        dry_run=False,
        voice="woman",
        from_number=None,
    )

    assert result.status == "queued"


@pytest.mark.dispatchers(name="twilio")
@pytest.mark.asyncio
async def test_twilio_notification_dispatcher_sms(valid_form):
    """Fails if :py:meth:`send_sms` doesn't succeed for a Twilio notification dispatcher."""
    dispatcher = TwilioNotificationDispatcher(valid_form)

    result = await dispatcher.send_sms(
        to_number="+12065556083", dry_run=False, from_number=None
    )

    assert result.status == "queued"


@pytest.mark.dispatchers(name="twilio")
@pytest.mark.asyncio
async def test_twilio_notification_dispatcher_sms_dry_run(valid_form):
    """Fails if a dry run of :py:meth:`send_sms` doesn't succeed for a Twilio notification dispatcher."""
    dispatcher = TwilioNotificationDispatcher(valid_form)

    result = await dispatcher.send_sms(
        to_number="+12065556083", dry_run=True, from_number=None
    )

    assert result is None


@pytest.mark.dispatchers(name="twilio")
@pytest.mark.asyncio
async def test_twilio_notification_dispatcher_voice_dry_run(valid_form):
    """Fails if a dry run of :py:meth:`send_voice` doesn't succeed for a Twilio notification dispatcher."""
    dispatcher = TwilioNotificationDispatcher(valid_form)

    result = await dispatcher.send_voice(
        to_number="+12065556083", dry_run=True, from_number=None
    )

    assert result is None


def test_get_dispatchers_invalid_method_raises_valueerror(
    valid_form, settings
):
    """Fails if an invalid method doesn't raise :py:exec:`ValueError`."""
    settings.NOTIFICATION_DISPATCHERS = {}

    with pytest.raises(ValueError):
        get_dispatchers(valid_form, method="sms")
