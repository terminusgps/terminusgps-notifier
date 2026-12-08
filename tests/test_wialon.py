import pytest
from django.core.exceptions import ValidationError

from terminusgps_notifier.wialon import (
    clean_phones,
    get_phones,
    validate_e164_phone_number,
)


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


def test_clean_phones():
    phones = ["+15555555555", "+15a55555555"]
    result = clean_phones(phones)
    assert "+15555555555" in result
    assert "+15a55555555" not in result


def test_get_phones_no_token():
    result = get_phones(token=None, unit_id=1)
    assert len(result) == 0
