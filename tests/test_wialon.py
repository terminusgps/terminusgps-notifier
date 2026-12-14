import urllib.parse
from types import SimpleNamespace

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


def login_success(self, *args, **kwargs):
    return {
        "eid": "sid",
        "au": "testuser",
        "user": {"id": 1},
        "gis_sid": "gis_sid",
    }


def logout_success(self, *args, **kwargs):
    return {"error": 0}


def logout_failure(self, *args, **kwargs):
    return {"error": 1}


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
    """Fails if :py:attr:`WialonSession._token` wasn't set to the environment variable `WIALON_TOKEN`."""
    monkeypatch.setenv("WIALON_TOKEN", "abc123")
    session = WialonSession(token=None)
    assert session._token == "abc123"


def test_wialonsession_explicit_token(monkeypatch):
    """Fails if :py:attr:`WialonSession._token` wasn't set to the explicitly provided token."""
    monkeypatch.setenv("WIALON_TOKEN", "abc123")
    session = WialonSession(token="def456")
    assert session._token == "def456"


def test_wialonsession_str():
    """Fails if :py:meth:`WialonSession.__str__()` returns an unexpected string."""
    session = WialonSession(sid="abc123")
    assert str(session) == "Session #abc123"


def test_wialonsession_repr():
    """Fails if :py:meth:`WialonSession.__repr__()` returns an unexpected string."""
    session = WialonSession(sid="abc123")
    assert repr(session) == "WialonSession(sid=abc123)"


def test_wialonsession_enter_no_token_provided(monkeypatch):
    """Fails if :py:exec:`NoTokenProvidedError` wasn't raised without a token."""
    monkeypatch.setenv("WIALON_TOKEN", "")
    session = WialonSession(token=None)
    with pytest.raises(NoTokenProvidedError):
        session.__enter__()


def test_wialonsession_enter_token_provided(monkeypatch):
    """Fails if :py:meth:`__enter__()` doesn't successfully login to the Wialon API."""
    monkeypatch.setattr(wialon.api.Wialon, "token_login", login_success)
    session = WialonSession(token="abc123")

    session.__enter__()

    assert session.id == "sid"
    assert session.username == "testuser"
    assert session.uid == 1
    assert session.gis_sid == "gis_sid"


@pytest.mark.parametrize("logout_response", [logout_success, logout_failure])
def test_wialonsession_exit_sid(monkeypatch, logout_response):
    """Fails if :py:meth:`__exit__()` doesn't set :py:attr:`id` to :py:obj:`None`."""
    monkeypatch.setattr(
        wialon.api.Wialon, "core_logout", logout_response, raising=False
    )
    session = WialonSession(sid="abc123")
    assert session.id

    session.__exit__()

    assert session.id is None


def test_wialon_session_is_valid(monkeypatch):
    def mock_avl_evts(self, *args, **kwargs):
        return

    monkeypatch.setattr(wialon.api.Wialon, "avl_evts", mock_avl_evts)
    assert wialon_session_is_valid("abc123")


def test_wialon_session_is_valid_error_code_1(monkeypatch):
    def mock_avl_evts(self, *args, **kwargs):
        raise wialon.api.WialonError(1, "Invalid session")

    monkeypatch.setattr(wialon.api.Wialon, "avl_evts", mock_avl_evts)
    assert not wialon_session_is_valid("abc123")


def test_wialon_session_is_valid_error_code_1003(monkeypatch):
    def mock_avl_evts(self, *args, **kwargs):
        raise wialon.api.WialonError(1003, "Too many requests")

    monkeypatch.setattr(wialon.api.Wialon, "avl_evts", mock_avl_evts)
    assert not wialon_session_is_valid("abc123")


def test_wialon_session_is_valid_unknown_error(monkeypatch):
    def mock_avl_evts(self, *args, **kwargs):
        raise wialon.api.WialonError(6, "Unknown error")

    monkeypatch.setattr(wialon.api.Wialon, "avl_evts", mock_avl_evts)
    with pytest.raises(wialon.api.WialonError):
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


@pytest.mark.parametrize("method", ["sms", "voice"])
def test_generate_act(method):
    result = generate_act(method)[0]
    assert result["t"] == "push_messages"
    assert method in result["p"]["url"]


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


def test_get_driver_phone_numbers_success(monkeypatch):
    def mock_resource_get_unit_drivers(self, *args, **kwargs):
        return {"1": [{"id": "1", "nm": "test", "ph": "+15555555555"}]}

    monkeypatch.setattr(
        wialon.api.Wialon,
        "resource_get_unit_drivers",
        mock_resource_get_unit_drivers,
        raising=False,
    )
    session = WialonSession(sid="abc123")
    phones = get_driver_phone_numbers(123, session)
    assert "+15555555555" in phones


def test_get_driver_phone_numbers_wialonapierror(monkeypatch):
    def mock_resource_get_unit_drivers(self, *args, **kwargs):
        raise WialonAPIError("Unknown error")

    monkeypatch.setattr(
        wialon.api.Wialon,
        "resource_get_unit_drivers",
        mock_resource_get_unit_drivers,
        raising=False,
    )
    session = WialonSession(sid="abc123")
    phones = get_driver_phone_numbers(123, session)
    assert len(phones) == 0


def test_get_cfield_phone_numbers_success(monkeypatch):
    def mock_core_search_item(self, *args, **kwargs):
        return {
            "item": {
                "flds": {
                    "1": {"id": 1, "n": "to_number", "v": "+15555555555"},
                    "2": {"id": 2, "n": "other_number", "v": "+12222222222"},
                    "3": {"id": 3, "n": "another_number", "v": "+13333333333"},
                }
            }
        }

    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_item",
        mock_core_search_item,
        raising=False,
    )
    session = WialonSession(sid="abc123")
    phones = get_cfield_phone_numbers(unit_id=123, session=session)
    assert "+15555555555" in phones
    assert "+12222222222" not in phones
    assert "+13333333333" not in phones


def test_get_cfield_phone_numbers_wialonapierror(monkeypatch):
    def mock_core_search_item(self, *args, **kwargs):
        raise WialonAPIError("Unknown error")

    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_item",
        mock_core_search_item,
        raising=False,
    )
    session = WialonSession(sid="abc123")
    phones = get_cfield_phone_numbers(unit_id=123, session=session)
    assert len(phones) == 0


def test_get_cfield_phone_numbers_none_found(monkeypatch):
    def mock_core_search_item(self, *args, **kwargs):
        return {
            "item": {
                "flds": {
                    "1": {"id": 1, "n": "other_number", "v": "+12222222222"},
                    "2": {"id": 2, "n": "another_number", "v": "+13333333333"},
                }
            }
        }

    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_item",
        mock_core_search_item,
        raising=False,
    )
    session = WialonSession(sid="abc123")
    phones = get_cfield_phone_numbers(unit_id=123, session=session)
    assert len(phones) == 0


def test_get_phone_numbers_by_id(monkeypatch):
    def mock_resource_get_unit_drivers(self, *args, **kwargs):
        return {"1": [{"id": "1", "nm": "test", "ph": "+11111111111"}]}

    def mock_core_search_item(self, *args, **kwargs):
        return {
            "item": {
                "flds": {
                    "1": {"id": 1, "n": "to_number", "v": "+12222222222"},
                    "2": {"id": 2, "n": "other_number", "v": "+13333333333"},
                    "3": {"id": 3, "n": "another_number", "v": "+14444444444"},
                }
            }
        }

    monkeypatch.setattr(
        wialon.api.Wialon,
        "resource_get_unit_drivers",
        mock_resource_get_unit_drivers,
        raising=False,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_item",
        mock_core_search_item,
        raising=False,
    )
    session = WialonSession(sid="abc123")
    result = get_phone_numbers_by_id(unit_id=123, session=session)
    assert "+11111111111" in result
    assert "+12222222222" in result
    assert "+13333333333" not in result
    assert "+14444444444" not in result


def test_get_phone_numbers_by_id_duplicates_removed(monkeypatch):
    def mock_resource_get_unit_drivers(self, *args, **kwargs):
        return {"1": [{"id": "1", "nm": "test", "ph": "+15555555555"}]}

    def mock_core_search_item(self, *args, **kwargs):
        return {
            "item": {
                "flds": {"1": {"id": 1, "n": "to_number", "v": "+15555555555"}}
            }
        }

    monkeypatch.setattr(
        wialon.api.Wialon,
        "resource_get_unit_drivers",
        mock_resource_get_unit_drivers,
        raising=False,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_item",
        mock_core_search_item,
        raising=False,
    )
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


def test_get_phones_wialonapierror(monkeypatch):
    def mock_get_phone_numbers_by_id(self, *args, **kwargs):
        raise WialonAPIError("Unknown error")

    monkeypatch.setattr(wialon.api.Wialon, "token_login", login_success)
    monkeypatch.setattr(
        terminusgps_notifier.wialon,
        "get_phone_numbers_by_id",
        mock_get_phone_numbers_by_id,
    )
    monkeypatch.setattr(
        wialon.api.Wialon, "core_logout", logout_success, raising=False
    )
    result = get_phones(token="abc123", unit_id=1)
    assert len(result) == 0


def test_get_phones_success(monkeypatch):
    def mock_get_phone_numbers_by_id(self, *args, **kwargs):
        return ["+11111111111", "+12222222222"]

    monkeypatch.setattr(wialon.api.Wialon, "token_login", login_success)
    monkeypatch.setattr(
        terminusgps_notifier.wialon,
        "get_phone_numbers_by_id",
        mock_get_phone_numbers_by_id,
    )
    monkeypatch.setattr(
        wialon.api.Wialon, "core_logout", logout_success, raising=False
    )
    result = get_phones(token="abc123", unit_id=1)
    assert len(result) == 2
    assert result[0] == "+11111111111"
    assert result[1] == "+12222222222"


@pytest.mark.parametrize("ids", [None, ["1"], ["1", "2", "3"]])
def test_get_notifications(monkeypatch, ids):
    def mock_resource_get_notification_data(self, *args, **kwargs):
        if ids:
            assert "col" in kwargs
        return {}

    monkeypatch.setattr(wialon.api.Wialon, "token_login", login_success)
    monkeypatch.setattr(
        wialon.api.Wialon,
        "resource_get_notification_data",
        mock_resource_get_notification_data,
        raising=False,
    )
    monkeypatch.setattr(
        wialon.api.Wialon, "core_logout", logout_success, raising=False
    )
    get_notifications("abc123", "1", ids)


def test_create_notification(monkeypatch):
    def mock_resource_update_notification(self, *args, **kwargs):
        assert "callMode" in kwargs
        assert "id" in kwargs

    monkeypatch.setattr(wialon.api.Wialon, "token_login", login_success)
    monkeypatch.setattr(
        wialon.api.Wialon,
        "resource_update_notification",
        mock_resource_update_notification,
        raising=False,
    )
    monkeypatch.setattr(
        wialon.api.Wialon, "core_logout", logout_success, raising=False
    )
    create_notification("abc123", {"callMode": "create", "id": 0})


def test_get_unit(monkeypatch):
    def mock_core_search_item(self, *args, **kwargs):
        assert "id" in kwargs
        assert "flags" in kwargs
        return {}

    monkeypatch.setattr(wialon.api.Wialon, "token_login", login_success)
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_search_item",
        mock_core_search_item,
        raising=False,
    )
    monkeypatch.setattr(
        wialon.api.Wialon, "core_logout", logout_success, raising=False
    )
    get_unit("abc123", 1)
