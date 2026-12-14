"""Shared test fixtures. Nothing here touches the network."""

import json
from pathlib import Path

import pytest

from openpayments_pmb2170 import api

DATA = Path(__file__).parent / "data"


@pytest.fixture
def catalog():
    """A saved copy of the API's dataset catalog (shortened)."""
    return json.loads((DATA / "catalog.json").read_text())


@pytest.fixture
def payment_rows():
    """Saved payment rows in the format the API returns (all values are text)."""
    return json.loads((DATA / "payments.json").read_text())


@pytest.fixture
def fake_api(monkeypatch, catalog):
    """Replace ``api._get`` with a fake that serves saved responses.

    The fake dataset has 1,234 rows, so downloading all of it takes three
    pages. Returns the list of calls, so tests can check what was requested.
    """
    calls = []
    rows = [{"record_id": str(i), "total_amount_of_payment_usdollars": "10.00"}
            for i in range(1234)]

    def fake_get(path, params=None):
        params = params or {}
        calls.append((path, params))
        if path == "/metastore/schemas/dataset/items":
            return catalog
        if params.get("count") == "true":
            return {"count": 42, "results": []}
        start = params["offset"]
        return {"results": rows[start:start + params["limit"]]}

    monkeypatch.setattr(api, "_get", fake_get)
    monkeypatch.setattr(api.time, "sleep", lambda seconds: None)
    return calls


class FakeResponse:
    """Stands in for ``requests.Response``."""

    def __init__(self, status_code, data=None):
        self.status_code = status_code
        self.data = data

    def json(self):
        return self.data


@pytest.fixture
def fake_requests(monkeypatch):
    """Replace ``requests.get`` with a fake that returns queued responses.

    Put responses (or exceptions to raise) in ``fake["responses"]``. Each call
    is recorded in ``fake["calls"]`` and each wait in ``fake["sleeps"]``.
    """
    fake = {"responses": [], "calls": [], "sleeps": []}

    def fake_get(url, params=None, headers=None, timeout=None):
        fake["calls"].append({"url": url, "params": params, "headers": headers,
                              "timeout": timeout})
        response = fake["responses"].pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(api.requests, "get", fake_get)
    monkeypatch.setattr(api.time, "sleep", fake["sleeps"].append)
    return fake
