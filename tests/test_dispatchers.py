from django.http.response import async_to_sync

from terminusgps_notifier.dispatchers import DummyNotificationDispatcher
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
