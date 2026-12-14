"""Tests for the functions in api.py. They run without a network connection."""

import pytest
import requests

from openpayments_pmb2170 import api
from openpayments_pmb2170.api import DatasetNotFoundError, OpenPaymentsError

from conftest import FakeResponse


# _get(): requests, retries and errors ------------------------------------------

def test_get_sends_user_agent_and_timeout(fake_requests):
    fake_requests["responses"] = [FakeResponse(200, {"ok": True})]
    assert api._get("/test") == {"ok": True}
    call = fake_requests["calls"][0]
    assert call["url"] == api.BASE_URL + "/test"
    assert "pmb2170@columbia.edu" in call["headers"]["User-Agent"]
    assert call["timeout"] == api.TIMEOUT


def test_get_retries_when_server_is_busy(fake_requests):
    fake_requests["responses"] = [FakeResponse(503), FakeResponse(429), FakeResponse(200, [1])]
    assert api._get("/test") == [1]
    assert fake_requests["sleeps"] == [1, 2]


def test_get_retries_connection_errors(fake_requests):
    fake_requests["responses"] = [requests.ConnectionError("down"), FakeResponse(200, [1])]
    assert api._get("/test") == [1]


def test_get_gives_up_after_max_tries(fake_requests):
    fake_requests["responses"] = [FakeResponse(500)] * api.MAX_TRIES
    with pytest.raises(OpenPaymentsError, match="busy"):
        api._get("/test")
    assert len(fake_requests["calls"]) == api.MAX_TRIES


def test_get_raises_when_api_cannot_be_reached(fake_requests):
    fake_requests["responses"] = [requests.ConnectionError("down")] * api.MAX_TRIES
    with pytest.raises(OpenPaymentsError, match="Could not reach"):
        api._get("/test")


def test_get_does_not_retry_other_errors(fake_requests):
    fake_requests["responses"] = [FakeResponse(404)]
    with pytest.raises(OpenPaymentsError, match="404"):
        api._get("/test")
    assert len(fake_requests["calls"]) == 1


# filters --------------------------------------------------------------------

def test_filters_build_query_parameters():
    params = api._filters(state="ny", specialty="Neurology")
    assert params == {
        "conditions[0][property]": "recipient_state",
        "conditions[0][value]": "NY",
        "conditions[0][operator]": "=",
        "conditions[1][property]": "covered_recipient_specialty_1",
        "conditions[1][value]": "%Neurology%",
        "conditions[1][operator]": "like",
    }


@pytest.mark.parametrize("state", ["New York", "N1", 12])
def test_bad_state_raises(state):
    with pytest.raises(ValueError, match="two-letter"):
        api._filters(state=state)


# datasets -------------------------------------------------------------------

def test_list_datasets_skips_other_tables(fake_api):
    df = api.list_datasets()
    assert list(df.columns) == ["year", "kind", "dataset_id", "title"]
    assert df["year"].tolist() == [2024, 2024, 2023]
    assert df["kind"].tolist() == ["general", "research", "general"]


def test_find_dataset(fake_api):
    assert api.find_dataset(2024) == "e6b17c6a-2534-4207-a4a1-6746a14911ff"
    assert api.find_dataset(2024, "research") == "2f15cb85-8887-4dcc-a318-1f8ec1d815b3"


def test_find_dataset_unknown_year(fake_api):
    with pytest.raises(DatasetNotFoundError, match=r"Available years: \[2023, 2024\]"):
        api.find_dataset(2010)


def test_find_dataset_bad_kind(fake_api):
    with pytest.raises(ValueError, match="kind must be"):
        api.find_dataset(2024, "grants")


# counting and downloading -----------------------------------------------------

def test_count_payments(fake_api):
    assert api.count_payments(2024, state="RI") == 42
    path, params = fake_api[-1]
    assert params["count"] == "true" and params["results"] == "false"
    assert params["conditions[0][value]"] == "RI"


def test_get_payments_fetches_every_page(fake_api):
    df = api.get_payments(2024)
    assert len(df) == 1234
    offsets = [params["offset"] for path, params in fake_api if "offset" in params]
    assert offsets == [0, 500, 1000]


def test_get_payments_stops_at_max_rows(fake_api):
    df = api.get_payments(2024, max_rows=600)
    assert len(df) == 600
    limits = [params["limit"] for path, params in fake_api if "limit" in params]
    assert limits == [500, 100]


def test_get_payments_returns_clean_data(fake_api):
    df = api.get_payments(2024, max_rows=10)
    assert df["amount"].dtype == "float64"


@pytest.mark.parametrize("max_rows", [0, -5, 2.5])
def test_get_payments_bad_max_rows(fake_api, max_rows):
    with pytest.raises(ValueError, match="max_rows"):
        api.get_payments(2024, max_rows=max_rows)
    assert fake_api == []  # nothing was requested


def test_bad_state_is_caught_before_any_request(fake_api):
    with pytest.raises(ValueError):
        api.get_payments(2024, state="New York")
    assert fake_api == []
