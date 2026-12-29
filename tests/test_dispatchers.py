import pytest

from terminusgps_notifier.dispatchers import (
    DummyNotificationDispatcher,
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
async def test_render_message(settings, tmp_path, dispatch_form):
    settings.TEMPLATES = [
        {
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "DIRS": [tmp_path],
            "APP_DIRS": True,
            "OPTIONS": {
                "context_processors": [
                    "django.template.context_processors.request",
                    "django.contrib.auth.context_processors.auth",
                    "django.contrib.messages.context_processors.messages",
                ],
                "autoescape": False,
            },
        }
    ]
    template_path = tmp_path / "test.html"
    template_path.write_text("{{ message }}")
    dispatcher = DummyNotificationDispatcher(dispatch_form)
    result = await dispatcher.render_message("test.html")
    assert result == dispatcher.form.cleaned_data["message"]
