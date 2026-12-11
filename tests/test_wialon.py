import urllib.parse
from types import SimpleNamespace
from unittest.mock import patch

import pytest
import wialon
from django.core.exceptions import ValidationError

import terminusgps_notifier.wialon
from terminusgps_notifier.wialon import (
    NoTokenProvidedError,
    WialonAPIError,
    WialonSession,
    clean_phones,
    create_notification,
    generate_act,
    generate_txt,
    get_cfield_phone_numbers,
    get_driver_phone_numbers,
    get_notifications,
    get_phone_numbers_by_id,
    get_phones,
    get_unit,
    validate_e164_phone_number,
    wialon_session_is_valid,
)


def test_wialonapierror_code():
    ns = SimpleNamespace(_code=4)
    err = WialonAPIError(ns)
    assert err.code == 4
    assert err.message is ns
    assert err.args[0] is ns

    ns = SimpleNamespace()
    err = WialonAPIError(ns)
    assert err.code == 6
    assert err.message is ns
    assert err.args[0] is ns


def test_wialonsession_env_token(monkeypatch):
    monkeypatch.setenv("WIALON_TOKEN", "abc123")
    session = WialonSession(token=None)
    assert session._token == "abc123"


def test_wialonsession_explicit_token(monkeypatch):
    monkeypatch.setenv("WIALON_TOKEN", "abc123")
    session = WialonSession(token="def456")
    assert session._token == "def456"


def test_wialonsession_str():
    session = WialonSession(sid="abc123")
    assert str(session) == "Session #abc123"


def test_wialonsession_repr():
    session = WialonSession(sid="abc123")
    assert repr(session) == "WialonSession(sid=abc123)"


def test_wialonsession_enter_no_token_provided(monkeypatch):
    monkeypatch.setenv("WIALON_TOKEN", "")
    session = WialonSession(token=None)
    with pytest.raises(NoTokenProvidedError):
        session.__enter__()


def test_wialonsession_enter_token_provided():
    with patch.object(
        wialon.api.Wialon,
        "token_login",
        return_value={
            "eid": "sid",
            "au": "testuser",
            "user": {"id": 1},
            "gis_sid": "gis_sid",
        },
    ):
        session = WialonSession(token="abc123")
        session.__enter__()
        assert session.id == "sid"
        assert session.username == "testuser"
        assert session.uid == 1
        assert session.gis_sid == "gis_sid"


def test_wialonsession_exit_sid():
    with patch.object(
        wialon.api.Wialon,
        "core_logout",
        create=True,
        return_value={"error": 0},
    ) as mock_logout:
        session = WialonSession(sid="abc123")
        assert session.id == "abc123"
        session.__exit__()
        mock_logout.assert_called_once()
        assert session.id is None


def test_wialonsession_exit_no_sid():
    with patch.object(
        wialon.api.Wialon,
        "core_logout",
        create=True,
        return_value={"error": 0},
    ) as mock_logout:
        session = WialonSession(sid=None)
        assert session.id is None
        session.__exit__()
        mock_logout.assert_not_called()


def test_wialon_session_is_valid():
    with patch.object(wialon.api.Wialon, "avl_evts", return_value={}):
        assert wialon_session_is_valid("abc123")


def test_wialon_session_is_valid_error_code_1():
    with patch.object(
        wialon.api.Wialon,
        "avl_evts",
        side_effect=wialon.api.WialonError(1, "Invalid session"),
    ):
        assert not wialon_session_is_valid("abc123")


def test_wialon_session_is_valid_error_code_1003():
    with patch.object(
        wialon.api.Wialon,
        "avl_evts",
        side_effect=wialon.api.WialonError(1003, "Too many requests"),
    ):
        assert not wialon_session_is_valid("abc123")


def test_wialon_session_is_valid_unknown_error():
    with (
        patch.object(
            wialon.api.Wialon,
            "avl_evts",
            side_effect=wialon.api.WialonError(6, "Unknown error"),
        ),
        pytest.raises(wialon.api.WialonError),
    ):
        wialon_session_is_valid("abc123")


def test_generate_txt():
    result = generate_txt(1, "test")
    qs = urllib.parse.parse_qs(result)
    assert qs["user_id"] == ["1"]
    assert qs["unit_id"] == ["%UNIT_ID%"]
    assert qs["message"] == ["test"]
    assert qs["msg_time_int"] == ["%MSG_TIME_INT%"]
    assert qs["location"] == ["%LOCATION%"]
    assert qs["unit_name"] == ["%UNIT%"]


def test_generate_act():
    result = generate_act("sms")[0]
    assert result["t"] == "push_messages"
    assert result["p"] == {
        "url": "https://api.terminusgps.com/v3/notify/sms/",
        "get": 0,
    }


def test_validate_e164_phone_number_empty_value():
    expected = "Invalid E.164 phone number: '%(value)s'"
    with pytest.raises(ValidationError) as exc_info:
        validate_e164_phone_number("")
    assert exc_info.value.args[0] == expected


def test_validate_e164_phone_number_missing_plus():
    expected = "E.164 phone number must start with a '+', got '%(char)s'"
    with pytest.raises(ValidationError) as exc_info:
        validate_e164_phone_number("5555555555")
    assert exc_info.value.args[0] == expected


def test_validate_e164_phone_number_non_digit():
    expected = "E.164 phone number must be entirely digits following '+', got '%(value)s'"
    with pytest.raises(ValidationError) as exc_info:
        validate_e164_phone_number("+555a555555")
    assert exc_info.value.args[0] == expected


def test_validate_e164_phone_number_longer_than_15():
    expected = "E.164 phone number cannot be greater than 15 characters in length, got %(len)s"
    with pytest.raises(ValidationError) as exc_info:
        validate_e164_phone_number("+155555555555555555555555")
    assert exc_info.value.args[0] == expected


def test_get_driver_phone_numbers_success():
    with patch.object(
        wialon.api.Wialon,
        "resource_get_unit_drivers",
        create=True,
        return_value={"1": [{"id": "1", "nm": "test", "ph": "+15555555555"}]},
    ):
        session = WialonSession(sid="abc123")
        phones = get_driver_phone_numbers(123, session)
        assert "+15555555555" in phones


def test_get_driver_phone_numbers_wialonapierror():
    with patch.object(
        wialon.api.Wialon,
        "resource_get_unit_drivers",
        create=True,
        side_effect=WialonAPIError("Unknown error"),
    ):
        session = WialonSession(sid="abc123")
        phones = get_driver_phone_numbers(123, session)
        assert len(phones) == 0


def test_get_cfield_phone_numbers_success():
    with patch.object(
        wialon.api.Wialon,
        "core_search_item",
        create=True,
        return_value={
            "item": {
                "flds": {
                    "1": {"id": 1, "n": "to_number", "v": "+15555555555"},
                    "2": {"id": 2, "n": "other_number", "v": "+12222222222"},
                    "3": {"id": 3, "n": "another_number", "v": "+13333333333"},
                }
            }
        },
    ):
        session = WialonSession(sid="abc123")
        phones = get_cfield_phone_numbers(unit_id=123, session=session)
        assert "+15555555555" in phones
        assert "+12222222222" not in phones
        assert "+13333333333" not in phones


def test_get_cfield_phone_numbers_wialonapierror():
    with patch.object(
        wialon.api.Wialon,
        "core_search_item",
        create=True,
        side_effect=WialonAPIError("Unknown error"),
    ):
        session = WialonSession(sid="abc123")
        phones = get_cfield_phone_numbers(unit_id=123, session=session)
        assert len(phones) == 0


def test_get_cfield_phone_numbers_none_found():
    with patch.object(
        wialon.api.Wialon,
        "core_search_item",
        create=True,
        return_value={
            "item": {
                "flds": {
                    "1": {"id": 1, "n": "other_number", "v": "+12222222222"},
                    "2": {"id": 2, "n": "another_number", "v": "+13333333333"},
                }
            }
        },
    ):
        session = WialonSession(sid="abc123")
        phones = get_cfield_phone_numbers(unit_id=123, session=session)
        assert len(phones) == 0


def test_get_phone_numbers_by_id():
    with (
        patch.object(
            wialon.api.Wialon,
            "resource_get_unit_drivers",
            create=True,
            return_value={
                "1": [{"id": "1", "nm": "test", "ph": "+11111111111"}]
            },
        ),
        patch.object(
            wialon.api.Wialon,
            "core_search_item",
            create=True,
            return_value={
                "item": {
                    "flds": {
                        "1": {"id": 1, "n": "to_number", "v": "+12222222222"},
                        "2": {
                            "id": 2,
                            "n": "other_number",
                            "v": "+13333333333",
                        },
                        "3": {
                            "id": 3,
                            "n": "another_number",
                            "v": "+14444444444",
                        },
                    }
                }
            },
        ),
    ):
        session = WialonSession(sid="abc123")
        result = get_phone_numbers_by_id(unit_id=123, session=session)
        assert "+11111111111" in result
        assert "+12222222222" in result
        assert "+13333333333" not in result
        assert "+14444444444" not in result


def test_get_phone_numbers_by_id_duplicates_removed():
    with (
        patch.object(
            wialon.api.Wialon,
            "resource_get_unit_drivers",
            create=True,
            return_value={
                "1": [{"id": "1", "nm": "test", "ph": "+15555555555"}]
            },
        ),
        patch.object(
            wialon.api.Wialon,
            "core_search_item",
            create=True,
            return_value={
                "item": {
                    "flds": {
                        "1": {"id": 1, "n": "to_number", "v": "+15555555555"}
                    }
                }
            },
        ),
    ):
        session = WialonSession(sid="abc123")
        result = get_phone_numbers_by_id(unit_id=123, session=session)
        assert len(result) == 1
        assert result == ["+15555555555"]


def test_clean_phones():
    phones = ["+15555555555", "+15a55555555"]
    result = clean_phones(phones)
    assert len(result) == 1
    assert "+15555555555" in result
    assert "+15a55555555" not in result


def test_get_phones_no_token(monkeypatch):
    monkeypatch.setenv("WIALON_TOKEN", "")
    result = get_phones(token=None, unit_id=1)
    assert len(result) == 0


def test_get_phones_wialonapierror():
    with (
        patch.object(
            wialon.api.Wialon,
            "token_login",
            return_value={
                "eid": "sid",
                "au": "testuser",
                "user": {"id": 1},
                "gis_sid": "gis_sid",
            },
        ),
        patch.object(
            terminusgps_notifier.wialon,
            "get_phone_numbers_by_id",
            side_effect=WialonAPIError("Unknown error"),
        ),
        patch.object(
            wialon.api.Wialon,
            "core_logout",
            create=True,
            return_value={"error": 0},
        ),
    ):
        result = get_phones(token="abc123", unit_id=1)
        assert len(result) == 0


def test_get_phones_success():
    with (
        patch.object(
            wialon.api.Wialon,
            "token_login",
            return_value={
                "eid": "sid",
                "au": "testuser",
                "user": {"id": 1},
                "gis_sid": "gis_sid",
            },
        ),
        patch.object(
            terminusgps_notifier.wialon,
            "get_phone_numbers_by_id",
            return_value=["+11111111111", "+12222222222"],
        ),
        patch.object(
            wialon.api.Wialon,
            "core_logout",
            create=True,
            return_value={"error": 0},
        ),
    ):
        result = get_phones(token="abc123", unit_id=1)
        assert len(result) == 2
        assert result[0] == "+11111111111"
        assert result[1] == "+12222222222"


@pytest.mark.parametrize("ids", [None, ["1"], ["1", "2", "3"]])
def test_get_notifications(ids):
    with (
        patch.object(
            wialon.api.Wialon,
            "token_login",
            return_value={
                "eid": "sid",
                "au": "testuser",
                "user": {"id": 1},
                "gis_sid": "gis_sid",
            },
        ),
        patch.object(
            wialon.api.Wialon,
            "resource_get_notification_data",
            create=True,
            return_value={},
        ) as mock_get_notification_data,
        patch.object(
            wialon.api.Wialon,
            "core_logout",
            create=True,
            return_value={"error": 0},
        ),
    ):
        get_notifications("abc123", "1", ids)
    if ids is None:
        mock_get_notification_data.assert_called_once_with(**{"itemId": "1"})
    else:
        mock_get_notification_data.assert_called_once_with(
            **{"itemId": "1", "col": ids}
        )


def test_create_notification():
    expected_kwargs = {"callMode": "create", "id": 0}
    with (
        patch.object(
            wialon.api.Wialon,
            "token_login",
            return_value={
                "eid": "sid",
                "au": "testuser",
                "user": {"id": 1},
                "gis_sid": "gis_sid",
            },
        ),
        patch.object(
            wialon.api.Wialon,
            "resource_update_notification",
            create=True,
            return_value={},
        ) as mock_update_notification,
        patch.object(
            wialon.api.Wialon,
            "core_logout",
            create=True,
            return_value={"error": 0},
        ),
    ):
        create_notification("abc123", expected_kwargs)
    mock_update_notification.assert_called_once_with(**expected_kwargs)


def test_get_unit():
    expected_kwargs = {"id": 1, "flags": 1}
    with (
        patch.object(
            wialon.api.Wialon,
            "token_login",
            return_value={
                "eid": "sid",
                "au": "testuser",
                "user": {"id": 1},
                "gis_sid": "gis_sid",
            },
        ),
        patch.object(
            wialon.api.Wialon, "core_search_item", create=True, return_value={}
        ) as mock_search_item,
        patch.object(
            wialon.api.Wialon,
            "core_logout",
            create=True,
            return_value={"error": 0},
        ),
    ):
        get_unit("abc123", 1)
    mock_search_item.assert_called_once_with(**expected_kwargs)
