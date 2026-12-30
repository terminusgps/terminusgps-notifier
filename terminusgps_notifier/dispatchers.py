import datetime
import logging
from abc import ABC, abstractmethod

import aioboto3
from django.conf import settings
from django.http.response import sync_to_async
from django.template.loader import render_to_string
from django.utils.module_loading import import_string
from twilio.http.async_http_client import AsyncTwilioHttpClient
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse

from terminusgps_notifier import forms

from .forms import NotificationDispatchForm

logger = logging.getLogger(__name__)


class NotificationDispatcher(ABC):
    def __init__(self, form: NotificationDispatchForm) -> None:
        if not form.is_valid():
            raise ValueError("Form must be valid")
        self.form = form

    @sync_to_async
    def render_message(self, template_name: str) -> str:
        msg_time_int = self.form.cleaned_data["msg_time_int"]
        context = self.form.cleaned_data.copy()
        context["date"] = datetime.datetime.fromtimestamp(float(msg_time_int))
        return render_to_string(template_name, context)

    @abstractmethod
    async def send_voice(
        self, to_number: str, dry_run: bool = False, **kwargs
    ) -> str | None:  # pragma: no cover
        raise NotImplementedError("Subclasses must implement this method.")

    @abstractmethod
    async def send_sms(
        self, to_number: str, dry_run: bool = False, **kwargs
    ) -> str | None:  # pragma: no cover
        raise NotImplementedError("Subclasses must implement this method.")

    async def send_notification(
        self, to_number: str, method: str
    ) -> str | None:
        dry_run = self.form.cleaned_data.get("dry_run", False)
        if method == "sms":
            return await self.send_sms(to_number, dry_run)
        elif method == "voice":
            return await self.send_voice(to_number, dry_run)
        else:
            raise ValueError(f"Invalid method: '{method}'")


class DummyNotificationDispatcher(NotificationDispatcher):
    async def send_voice(
        self, to_number: str, dry_run: bool = False, **kwargs
    ) -> str | None:  # pragma: no cover
        message = await self.render_message(
            "terminusgps_notifier/message_voice.txt"
        )
        logger.info(f"Sending '{message}' to '{to_number}' via voice...")
        logger.info(f"Sent '{message}' to '{to_number}'.")

    async def send_sms(
        self, to_number: str, dry_run: bool = False, **kwargs
    ) -> str | None:  # pragma: no cover
        message = await self.render_message(
            "terminusgps_notifier/message_sms.txt"
        )
        logger.info(f"Sending '{message}' to '{to_number}' via voice...")
        logger.info(f"Sent '{message}' to '{to_number}'.")


class AWSNotificationDispatcher(NotificationDispatcher):
    def __init__(
        self, form: NotificationDispatchForm, region_name: str = "us-east-1"
    ) -> None:
        super().__init__(form=form)
        self.session = aioboto3.Session()
        self.service = "pinpoint-sms-voice-v2"
        self.region_name = region_name

    async def send_voice(
        self,
        to_number: str,
        dry_run: bool = False,
        *,
        message_type: str = "TEXT",
        voice_id: str = "MATTHEW",
        pool_arn: str | None = None,
        config_arn: str | None = None,
        mppm: str | None = None,
        protect_id: str | None = None,
    ):
        message = await self.render_message(
            "terminusgps_notifier/message_voice.txt"
        )
        async with self.session.client(
            self.service, region_name=self.region_name
        ) as client:
            return await client.send_voice_message(
                **{
                    "DestinationPhoneNumber": to_number,
                    "OriginationIdentity": pool_arn
                    or settings.AWS_PINPOINT_POOL_ARN,
                    "MessageBody": message,
                    "MessageBodyTextType": message_type,
                    "VoiceId": voice_id,
                    "ConfigurationSetName": config_arn
                    or settings.AWS_PINPOINT_CONFIGURATION_ARN,
                    "MaxPricePerMinute": mppm
                    or settings.AWS_PINPOINT_MAX_PRICE_VOICE,
                    "DryRun": dry_run,
                    "ProtectConfigurationId": protect_id
                    or settings.AWS_PINPOINT_PROTECT_ID,
                }
            )

    async def send_sms(
        self,
        to_number: str,
        dry_run: bool = False,
        *,
        ttl: int = 300,
        pool_arn: str | None = None,
        config_arn: str | None = None,
        mpps: str | None = None,
        protect_id: str | None = None,
    ):
        message = await self.render_message(
            "terminusgps_notifier/message_sms.txt"
        )
        async with self.session.client(
            self.service, region_name=self.region_name
        ) as client:
            return await client.send_text_message(
                **{
                    "DestinationPhoneNumber": to_number,
                    "OriginationIdentity": pool_arn
                    or settings.AWS_PINPOINT_POOL_ARN,
                    "MessageBody": message,
                    "MessageType": "TRANSACTIONAL",
                    "ConfigurationSetName": config_arn
                    or settings.AWS_PINPOINT_CONFIGURATION_ARN,
                    "MaxPrice": mpps or settings.AWS_PINPOINT_MAX_PRICE_SMS,
                    "TimeToLive": ttl,
                    "DryRun": dry_run,
                    "ProtectConfigurationId": protect_id
                    or settings.AWS_PINPOINT_PROTECT_ID,
                }
            )


class TwilioNotificationDispatcher(NotificationDispatcher):
    async def send_voice(
        self,
        to_number: str,
        dry_run: bool = False,
        *,
        voice: str = "woman",
        from_number: str | None = None,
    ):
        if dry_run:
            return
        raw = await self.render_message(
            "terminusgps_notifier/message_voice.txt"
        )
        message = VoiceResponse()
        message.say(raw, voice=voice)
        async with AsyncTwilioHttpClient() as http_client:
            client = Client(http_client=http_client)
            return await client.calls.create_async(
                to=to_number,
                from_=from_number or settings.TWILIO_FROM_NUMBER,
                twiml=message,
            )

    async def send_sms(
        self,
        to_number: str,
        dry_run: bool = False,
        *,
        from_number: str | None = None,
    ):
        if dry_run:
            return
        message = await self.render_message(
            "terminusgps_notifier/message_sms.txt"
        )
        async with AsyncTwilioHttpClient() as http_client:
            client = Client(http_client=http_client)
            return await client.messages.create_async(
                to=to_number,
                from_=from_number or settings.TWILIO_FROM_NUMBER,
                body=message,
            )


def get_dispatchers(
    form: forms.NotificationDispatchForm, method: str
) -> list[NotificationDispatcher]:
    """
    Returns a list of notification dispatchers.

    :param form: A valid notification dispatch form.
    :type form: :py:obj:`~django.forms.Form`
    :param method: A notification method.
    :type method: str
    :raises ValueError: If the provided method was invalid.
    :returns: A list of notification dispatcher objects.
    :rtype: list[NotificationDispatcher]

    """
    if method not in settings.NOTIFICATION_DISPATCHERS:
        raise ValueError(f"Invalid method: '{method}'")
    dispatcher_classes = []
    for dispatcher_path in settings.NOTIFICATION_DISPATCHERS[method]:
        dispatcher_cls = import_string(dispatcher_path)
        dispatcher_classes.append(dispatcher_cls)
    return [dispatcher(form) for dispatcher in dispatcher_classes]
