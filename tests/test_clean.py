"""Tests for the functions in clean.py."""

import pandas as pd
import pytest

from openpayments_pmb2170 import clean_payments, summarize


def test_clean_payments_types_and_columns(payment_rows):
    df = clean_payments(pd.DataFrame(payment_rows))
    assert list(df.columns[:6]) == ["date_of_payment", "company", "recipient_name",
                                    "specialty", "recipient_state", "amount"]
    assert df["amount"].dtype == "float64"
    assert pd.api.types.is_datetime64_any_dtype(df["date_of_payment"])
    assert df.loc[0, "date_of_payment"] == pd.Timestamp("2024-01-15")
    assert pd.isna(df.loc[7, "amount"])  # the empty amount becomes missing


def test_clean_payments_specialty_is_last_part(payment_rows):
    df = clean_payments(pd.DataFrame(payment_rows))
    assert df.loc[0, "specialty"] == "Neurology"
    assert df.loc[4, "specialty"] == "Psychiatry"
    assert df.loc[7, "specialty"] == "Family Medicine"


def test_clean_payments_recipient_name(payment_rows):
    df = clean_payments(pd.DataFrame(payment_rows))
    assert df.loc[0, "recipient_name"] == "ALEX TESTER"
    assert df.loc[6, "recipient_name"] == "Example Teaching Hospital"  # hospital payment


def test_clean_payments_empty():
    assert clean_payments(pd.DataFrame()).empty


def test_summarize_by_company(payment_rows):
    df = clean_payments(pd.DataFrame(payment_rows))
    summary = summarize(df, by="company")
    assert summary.loc[0, "company"] == "Gamma Devices Corp"
    assert summary.loc[0, "total_amount"] == 15200.0
    assert summary["total_amount"].is_monotonic_decreasing
    assert summary["share_of_total"].sum() == pytest.approx(1.0)


def test_summarize_keeps_top_n(payment_rows):
    df = clean_payments(pd.DataFrame(payment_rows))
    assert len(summarize(df, by="company", n=2)) == 2


def test_summarize_errors():
    with pytest.raises(ValueError, match="amount"):
        summarize(pd.DataFrame({"company": ["A"]}))
    with pytest.raises(ValueError, match="no column"):
        summarize(pd.DataFrame({"amount": [1.0]}), by="planet")
