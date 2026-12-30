import sys
import types

import pytest

from terminusgps_notifier.dispatchers import (
    AWSNotificationDispatcher,
    DummyNotificationDispatcher,
    TwilioNotificationDispatcher,
    get_dispatchers,
)
from terminusgps_notifier.forms import NotificationDispatchForm


def test_invalid_form_raises_valueerror():
    """Fails if :py:exec:`ValueError` wasn't raised by a dispatcher provided with an invalid form."""
    with pytest.raises(ValueError):
        DummyNotificationDispatcher(form=NotificationDispatchForm(data={}))


def test_form_attribute_set(dispatch_form):
    """Fails if :py:attr:`form` wasn't properly set for the test dispatcher."""
    dispatcher = DummyNotificationDispatcher(form=dispatch_form)

    assert dispatcher.form is dispatch_form


@pytest.mark.asyncio
async def test_send_notification_invalid_method_raises_valueerror(
    dispatch_form,
):
    dispatcher = DummyNotificationDispatcher(dispatch_form)

    with pytest.raises(ValueError):
        await dispatcher.send_notification(
            to_number="+15555555555", method="not_a_method"
        )


def test_get_dispatchers_invalid_method_raises_valueerror(
    settings, dispatch_form
):
    """Fails if an invalid method doesn't raise :py:exec:`ValueError`."""
    settings.NOTIFICATION_DISPATCHERS = {}

    with pytest.raises(ValueError):
        get_dispatchers(dispatch_form, method="sms")


@pytest.mark.asyncio
async def test_render_message(tmp_path, dispatch_form):
    template_path = tmp_path / "test.html"
    template_path.write_text("{{ message }}")
    dispatcher = DummyNotificationDispatcher(dispatch_form)

    result = await dispatcher.render_message("test.html")

    assert result == dispatcher.form.cleaned_data["message"]


class FakePinpointClient:
    def __init__(self):
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return

    async def send_voice_message(self, **kwargs):
        self.calls.append(kwargs)
        return {"MessageId": "test"}

    async def send_text_message(self, **kwargs):
        self.calls.append(kwargs)
        return {"MessageId": "test"}


@pytest.mark.asyncio
async def test_awsnotificationdispatcher_send_voice_success(
    monkeypatch, dispatch_form
):
    fake_client = FakePinpointClient()
    factory_calls = []

    def fake_factory(service, region_name):
        factory_calls.append((service, region_name))
        return fake_client

    dispatcher = AWSNotificationDispatcher(dispatch_form)
    monkeypatch.setattr(dispatcher.session, "client", fake_factory)

    response = await dispatcher.send_voice("+15555555555", dry_run=False)

    assert response == {"MessageId": "test"}
    assert factory_calls == [("pinpoint-sms-voice-v2", "us-east-1")]
    assert len(fake_client.calls) == 1
    assert fake_client.calls[0]["DestinationPhoneNumber"] == "+15555555555"
    assert fake_client.calls[0]["DryRun"] is False


@pytest.mark.asyncio
async def test_awsnotificationdispatcher_send_sms_success(
    monkeypatch, dispatch_form
):
    fake_client = FakePinpointClient()
    factory_calls = []

    def fake_factory(service, region_name):
        factory_calls.append((service, region_name))
        return fake_client

    dispatcher = AWSNotificationDispatcher(dispatch_form)
    monkeypatch.setattr(dispatcher.session, "client", fake_factory)

    response = await dispatcher.send_sms("+15555555555", dry_run=False)

    assert response == {"MessageId": "test"}
    assert factory_calls == [("pinpoint-sms-voice-v2", "us-east-1")]
    assert len(fake_client.calls) == 1
    assert fake_client.calls[0]["DestinationPhoneNumber"] == "+15555555555"
    assert fake_client.calls[0]["DryRun"] is False


class FakeTwilioResource:
    def __init__(self):
        self.requests = []

    async def create_async(self, **kwargs):
        self.requests.append(kwargs)
        return types.SimpleNamespace(status="queued")


class FakeTwilioClient:
    def __init__(self):
        self.calls = FakeTwilioResource()
        self.messages = FakeTwilioResource()


@pytest.fixture
def fake_twilio(monkeypatch):
    fake_client = FakeTwilioClient()
    module = sys.modules[TwilioNotificationDispatcher.__module__]
    monkeypatch.setattr(module, "Client", lambda **kwargs: fake_client)
    return fake_client


@pytest.mark.asyncio
async def test_twilionotificationdispatcher_send_voice_success(
    fake_twilio, dispatch_form
):
    dispatcher = TwilioNotificationDispatcher(dispatch_form)

    response = await dispatcher.send_voice("+15555555555", dry_run=True)

    assert response is None
    assert len(fake_twilio.calls.requests) == 0
    assert fake_twilio.messages.requests == []

    response = await dispatcher.send_voice("+15555555555", dry_run=False)

    assert response.status == "queued"
    assert len(fake_twilio.calls.requests) == 1
    assert fake_twilio.calls.requests[0]["to"] == "+15555555555"
    assert fake_twilio.messages.requests == []


@pytest.mark.asyncio
async def test_twilionotificationdispatcher_send_sms_success(
    fake_twilio, dispatch_form
):
    dispatcher = TwilioNotificationDispatcher(dispatch_form)

    response = await dispatcher.send_sms("+15555555555", dry_run=True)

    assert response is None
    assert len(fake_twilio.messages.requests) == 0
    assert fake_twilio.calls.requests == []

    # Live run
    response = await dispatcher.send_sms("+15555555555", dry_run=False)

    assert response.status == "queued"
    assert len(fake_twilio.messages.requests) == 1
    assert fake_twilio.messages.requests[0]["to"] == "+15555555555"
    assert fake_twilio.calls.requests == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method",
    [
        "sms",
        "voice",
        pytest.param(["not_a_method"], marks=pytest.mark.xfail(strict=True)),
    ],
)
async def test_send_notification(dispatch_form, method):
    dispatcher = DummyNotificationDispatcher(dispatch_form)
    result = await dispatcher.send_notification("+15555555555", method)
    assert result is None
