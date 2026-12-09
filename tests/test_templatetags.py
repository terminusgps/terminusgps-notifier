import datetime
import decimal

from terminusgps_notifier.templatetags import date_utils, money_utils


def test_timestamp_to_datetime():
    expected = datetime.datetime(
        1970, 1, 1, 0, 0, 0, tzinfo=datetime.timezone.utc
    )
    assert date_utils.timestamp_to_datetime(0) == expected
    expected = datetime.datetime(
        1970, 1, 1, 0, 0, 1, tzinfo=datetime.timezone.utc
    )
    assert date_utils.timestamp_to_datetime(1) == expected


def test_pennies_to_dollars():
    expected = decimal.Decimal(1) / decimal.Decimal(100)
    assert money_utils.pennies_to_dollars(1) == expected
    expected = decimal.Decimal(50) / decimal.Decimal(100)
    assert money_utils.pennies_to_dollars(50) == expected
    expected = decimal.Decimal(100) / decimal.Decimal(100)
    assert money_utils.pennies_to_dollars(100) == expected
