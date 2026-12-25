import pytest

from services.auth_service import ServiceError
from utils.validators import parse_decimal, parse_date_allow_future, parse_date_not_in_past
from datetime import date, timedelta


def test_decimal_rejects_non_finite_values():
    with pytest.raises(ServiceError, match="finite number"):
        parse_decimal({"amount": "NaN"}, "amount", 0, 1000)


def test_date_parser_accepts_future_expiry_date():
    assert str(parse_date_allow_future(
        {"expiry_date": "2099-12-31"}, "expiry_date"
    )) == "2099-12-31"


def test_issue_date_accepts_today_and_future():
    future_date = (date.today() + timedelta(days=30)).isoformat()
    assert str(parse_date_not_in_past(
        {"issued_date": future_date}, "issued_date", True, "Issue date"
    )) == future_date


def test_issue_date_rejects_past_date():
    past_date = (date.today() - timedelta(days=1)).isoformat()
    with pytest.raises(ServiceError, match="cannot be in the past"):
        parse_date_not_in_past(
            {"issued_date": past_date}, "issued_date", True, "Issue date"
        )
