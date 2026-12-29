import urllib.parse

import pytest
import wialon
from django.core.exceptions import ValidationError
from wialon.api import WialonError

import terminusgps_notifier.wialon
from terminusgps_notifier.wialon import (
    NoTokenProvidedError,
    WialonSession,
    clean_phones,
    create_notification,
    generate_act,
    generate_txt,
    get_cfield_phone_numbers,
    get_driver_phone_numbers,
    get_phone_numbers_by_id,
    get_phones,
    validate_e164_phone_number,
    wialon_session_is_valid,
)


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
    assert str(session) == "WialonSession #abc123"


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


def test_wialonsession_enter_token_provided(monkeypatch, login_success):
    """Fails if :py:meth:`__enter__()` doesn't successfully login to the Wialon API."""
    monkeypatch.setattr(
        wialon.api.Wialon,
        "token_login",
        lambda self, *args, **kwargs: login_success,
    )
    session = WialonSession(token="abc123")

    session.__enter__()

    assert session.id == login_success["eid"]
    assert session.username == login_success["au"]
    assert session.uid == login_success["user"]["id"]
    assert session.gis_sid == login_success["gis_sid"]
    assert session.logged_in


@pytest.mark.parametrize(
    "wialonerror",
    [
        WialonError(1, "Invalid session"),
        WialonError(4, "Invalid input"),
        WialonError(6, "Unknown error"),
    ],
)
def test_wialonsession_logout_error(monkeypatch, wialonerror):
    def mock_core_logout(self, *args, **kwargs):
        raise wialonerror

    monkeypatch.setattr(
        wialon.api.Wialon, "core_logout", mock_core_logout, raising=False
    )
    session = WialonSession(sid="abc123")
    assert session.id == "abc123"
    session.logout()
    assert session.id is None


@pytest.mark.parametrize(
    "wialonerror",
    [
        WialonError(1, "Invalid session"),
        WialonError(4, "Invalid input"),
        WialonError(6, "Unknown error"),
    ],
)
def test_wialonsession_set_property_no_sid(monkeypatch, wialonerror):
    def mock_core_set_session_property(self, *args, **kwargs):
        raise wialonerror

    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_set_session_property",
        mock_core_set_session_property,
        raising=False,
    )
    session = WialonSession(sid=None)
    with pytest.raises(WialonError) as exc_info:
        session.set_property("skip_nonactive_items", activate=True)
    assert exc_info.value is wialonerror


@pytest.mark.parametrize(
    "wialonerror",
    [
        WialonError(1, "Invalid session"),
        WialonError(4, "Invalid input"),
        WialonError(6, "Unknown error"),
    ],
)
def test_wialonsession_set_property_wialonerror(monkeypatch, wialonerror):
    """Fails if :py:meth:`WialonSession.set_property` does not propagate an unhandled :py:exec:`WialonError` to its caller."""

    def mock_core_set_session_property(self, *args, **kwargs):
        raise wialonerror

    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_set_session_property",
        mock_core_set_session_property,
        raising=False,
    )
    session = WialonSession(sid="abc123")
    with pytest.raises(WialonError) as exc_info:
        session.set_property("skip_nonactive_items", activate=True)
    assert exc_info.value is wialonerror


@pytest.mark.parametrize(
    "prop_name,activate",
    [
        ("skip_nonactive_items", True),
        ("skip_nonactive_items", False),
        ("long_values", True),
        ("long_values", False),
    ],
)
def test_wialonsession_set_property(monkeypatch, prop_name, activate):
    def mock_core_set_session_property(self, *args, **kwargs):
        assert kwargs["prop_name"] == prop_name
        assert kwargs["prop_value"] == int(activate)

    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_set_session_property",
        mock_core_set_session_property,
        raising=False,
    )
    session = WialonSession(sid="abc123")
    session.set_property(prop_name=prop_name, activate=activate)


def test_wialon_session_is_valid(monkeypatch):
    """Fails if :py:obj:`False` was returned for a valid Wialon API session id."""

    def mock_avl_evts(self, *args, **kwargs):
        return

    monkeypatch.setattr(wialon.api.Wialon, "avl_evts", mock_avl_evts)
    assert wialon_session_is_valid("abc123")


def test_wialon_session_is_valid_error_code_1(monkeypatch):
    """Fails if :py:obj:`True` was returned for an invalid Wialon API session id (code 1)."""

    def mock_avl_evts(self, *args, **kwargs):
        raise WialonError(1, "Invalid session")

    monkeypatch.setattr(wialon.api.Wialon, "avl_evts", mock_avl_evts)
    assert not wialon_session_is_valid("abc123")


def test_wialon_session_is_valid_error_code_1003(monkeypatch):
    """Fails if :py:obj:`True` was returned for an invalid Wialon API session id (code 1003)."""

    def mock_avl_evts(self, *args, **kwargs):
        raise WialonError(1003, "Too many requests")

    monkeypatch.setattr(wialon.api.Wialon, "avl_evts", mock_avl_evts)
    assert not wialon_session_is_valid("abc123")


def test_wialon_session_is_valid_unknown_error(monkeypatch):
    """Fails if an unhandled :py:exec:`~wialon.api.WialonError` wasn't propagated to the caller."""

    expected_error = WialonError(6, "Unknown error")

    def mock_avl_evts(self, *args, **kwargs):
        raise expected_error

    monkeypatch.setattr(wialon.api.Wialon, "avl_evts", mock_avl_evts)
    with pytest.raises(WialonError) as exc_info:
        wialon_session_is_valid("abc123")
    assert exc_info.value is expected_error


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


@pytest.mark.parametrize("value", [None, "", "5555555555", "+555a555555"])
def test_validate_e164_phone_number_failure(value):
    with pytest.raises(ValidationError):
        validate_e164_phone_number(value)


@pytest.mark.parametrize(
    "value", ["+15555555555", "+17133049421", "+441632960001"]
)
def test_validate_e164_phone_number_success(value):
    validate_e164_phone_number(value)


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
        raise WialonError(6, "Unknown error")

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
        raise WialonError(6, "Unknown error")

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


def test_get_phones_wialonapierror(monkeypatch, login_success, logout_success):
    def mock_get_phone_numbers_by_id(self, *args, **kwargs):
        raise WialonError(6, "Unknown error")

    monkeypatch.setattr(
        wialon.api.Wialon,
        "token_login",
        lambda self, *args, **kwargs: login_success,
    )
    monkeypatch.setattr(
        terminusgps_notifier.wialon,
        "get_phone_numbers_by_id",
        mock_get_phone_numbers_by_id,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_logout",
        lambda self, *args, **kwargs: logout_success,
        raising=False,
    )
    result = get_phones(token="abc123", unit_id=1)
    assert len(result) == 0


def test_get_phones_success(monkeypatch, login_success, logout_success):
    def mock_get_phone_numbers_by_id(self, *args, **kwargs):
        return ["+11111111111", "+12222222222"]

    monkeypatch.setattr(
        wialon.api.Wialon,
        "token_login",
        lambda self, *args, **kwargs: login_success,
    )
    monkeypatch.setattr(
        terminusgps_notifier.wialon,
        "get_phone_numbers_by_id",
        mock_get_phone_numbers_by_id,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_logout",
        lambda self, *args, **kwargs: logout_success,
        raising=False,
    )
    result = get_phones(token="abc123", unit_id=1)
    assert len(result) == 2
    assert result[0] == "+11111111111"
    assert result[1] == "+12222222222"


def test_create_notification(monkeypatch, login_success, logout_success):
    def mock_resource_update_notification(self, *args, **kwargs):
        assert "callMode" in kwargs
        assert "id" in kwargs

    monkeypatch.setattr(
        wialon.api.Wialon,
        "token_login",
        lambda self, *args, **kwargs: login_success,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "resource_update_notification",
        mock_resource_update_notification,
        raising=False,
    )
    monkeypatch.setattr(
        wialon.api.Wialon,
        "core_logout",
        lambda self, *args, **kwargs: logout_success,
        raising=False,
    )
    create_notification("abc123", {"callMode": "create", "id": 0})
