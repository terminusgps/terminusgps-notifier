import datetime
import decimal

import pytest

from terminusgps_notifier.templatetags import date_utils, money_utils


def test_timestamp_to_datetime():
    expected = datetime.datetime(
        1970, 1, 1, 0, 0, 0, tzinfo=datetime.timezone.utc
    )
    assert date_utils.timestamp_to_datetime(0) == expected
    expected = datetime.datetime.now(tz=datetime.timezone.utc)
    assert date_utils.timestamp_to_datetime(expected.timestamp()) == expected


@pytest.mark.parametrize("num_pennies", [1, 50, 100])
def test_pennies_to_dollars(num_pennies):
    expected = decimal.Decimal(num_pennies) / decimal.Decimal(100)
    assert money_utils.pennies_to_dollars(num_pennies) == expected
