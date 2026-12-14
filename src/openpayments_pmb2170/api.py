"""Functions that talk to the CMS Open Payments API.

Every request goes through ``_get()``, which sends a User-Agent header and a
timeout and retries when the server is busy. The public functions build on it:

- ``list_datasets()`` and ``find_dataset()`` look up dataset IDs in the catalog
- ``count_payments()`` counts matching records on the server
- ``get_payments()`` downloads matching records page by page

The API is free and needs no API key.
"""

import re
import time

import pandas as pd
import requests

from .clean import clean_payments

BASE_URL = "https://openpaymentsdata.cms.gov/api/1"

# The site blocks requests that don't say who is sending them (HTTP 403),
# so every request names the package and gives a contact email.
HEADERS = {
    "User-Agent": "openpayments-pmb2170/0.1.0 (Python package; pmb2170@columbia.edu)"
}

PAGE_SIZE = 500  # the API returns at most 500 rows per request
MAX_TRIES = 4  # one try plus up to three retries
TIMEOUT = 60  # seconds to wait for the server

TITLE_PATTERN = re.compile(r"^(\d{4}) (General|Research|Ownership) Payment Data")
STATE_PATTERN = re.compile(r"^[A-Z]{2}$")

# API column names for each filter
STATE_COLUMN = "recipient_state"
SPECIALTY_COLUMN = "covered_recipient_specialty_1"
COMPANY_COLUMN = "applicable_manufacturer_or_applicable_gpo_making_payment_name"


class OpenPaymentsError(Exception):
    """The API could not be reached or answered with an error."""


class DatasetNotFoundError(OpenPaymentsError):
    """No dataset matches the requested year and kind."""


def _get(path, params=None):
    """Send a GET request to the API and return the JSON response.

    Retries up to three times, waiting 1, 2 and 4 seconds, when the request
    fails to connect or the server answers 429 (too many requests) or 5xx
    (server error).

    Parameters
    ----------
    path : str
        Path after the base URL, for example ``"/metastore/schemas/dataset/items"``.
    params : dict, optional
        Query parameters.

    Returns
    -------
    dict or list
        The parsed JSON.

    Raises
    ------
    OpenPaymentsError
        If the API cannot be reached or answers with an error.
    """
    url = BASE_URL + path
    for attempt in range(MAX_TRIES):
        last_try = attempt == MAX_TRIES - 1
        try:
            response = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
        except requests.RequestException as error:
            if last_try:
                raise OpenPaymentsError(f"Could not reach the API: {error}") from error
            time.sleep(2**attempt)
            continue

        if response.status_code == 429 or response.status_code >= 500:
            if last_try:
                raise OpenPaymentsError(
                    f"The API is busy (HTTP {response.status_code}). Try again later."
                )
            time.sleep(2**attempt)
            continue

        if response.status_code != 200:
            raise OpenPaymentsError(f"HTTP {response.status_code} for {url}")
        return response.json()


def list_datasets():
    """List the Open Payments datasets, one per program year and payment kind.

    Returns
    -------
    pandas.DataFrame
        Columns ``year``, ``kind`` (general, research or ownership),
        ``dataset_id`` and ``title``, newest year first.

    Examples
    --------
    >>> import openpayments_pmb2170 as op
    >>> op.list_datasets().head()  # doctest: +SKIP
    """
    items = _get("/metastore/schemas/dataset/items")
    rows = []
    for item in items:
        match = TITLE_PATTERN.match(item.get("title", ""))
        if match:  # skip summary tables and other datasets
            rows.append({
                "year": int(match.group(1)),
                "kind": match.group(2).lower(),
                "dataset_id": item["identifier"],
                "title": item["title"],
            })
    datasets = pd.DataFrame(rows, columns=["year", "kind", "dataset_id", "title"])
    return datasets.sort_values(["year", "kind"], ascending=[False, True]).reset_index(drop=True)


def find_dataset(year, kind="general"):
    """Return the dataset ID for a program year and payment kind.

    Parameters
    ----------
    year : int
        Program year, for example ``2024``.
    kind : {"general", "research", "ownership"}, default "general"
        Type of payment.

    Returns
    -------
    str
        The dataset ID used in data queries.

    Raises
    ------
    ValueError
        If ``kind`` is not one of the three kinds.
    DatasetNotFoundError
        If there is no dataset for that year.
    """
    if kind not in ("general", "research", "ownership"):
        raise ValueError(f"kind must be 'general', 'research' or 'ownership', got {kind!r}")
    datasets = list_datasets()
    match = datasets[(datasets["year"] == year) & (datasets["kind"] == kind)]
    if match.empty:
        years = sorted(datasets["year"].unique().tolist())
        raise DatasetNotFoundError(f"No {kind} payment data for {year}. Available years: {years}")
    return match["dataset_id"].iloc[0]


def _filters(state=None, specialty=None, company=None):
    """Turn the filter arguments into the API's ``conditions`` query parameters.

    ``state`` must match exactly. ``specialty`` and ``company`` match any value
    that contains the text, using the SQL-style ``like`` operator with ``%``
    wildcards.

    Examples
    --------
    >>> _filters(state="ny")
    {'conditions[0][property]': 'recipient_state', 'conditions[0][value]': 'NY', 'conditions[0][operator]': '='}
    """
    conditions = []
    if state is not None:
        if not isinstance(state, str) or not STATE_PATTERN.match(state.upper()):
            raise ValueError(f"state must be a two-letter code such as 'NY', got {state!r}")
        conditions.append((STATE_COLUMN, state.upper(), "="))
    if specialty is not None:
        conditions.append((SPECIALTY_COLUMN, f"%{specialty}%", "like"))
    if company is not None:
        conditions.append((COMPANY_COLUMN, f"%{company}%", "like"))

    params = {}
    for i, (column, value, operator) in enumerate(conditions):
        params[f"conditions[{i}][property]"] = column
        params[f"conditions[{i}][value]"] = value
        params[f"conditions[{i}][operator]"] = operator
    return params


def count_payments(year, state=None, specialty=None, company=None, kind="general"):
    """Count matching payment records without downloading them.

    Parameters
    ----------
    year : int
        Program year, for example ``2024``.
    state : str, optional
        Two-letter state code of the recipient, for example ``"NY"``.
    specialty : str, optional
        Text the recipient's specialty contains, for example ``"Neurology"``.
    company : str, optional
        Text the paying company's name contains, for example ``"Pfizer"``.
    kind : {"general", "research", "ownership"}, default "general"
        Type of payment.

    Returns
    -------
    int
        Number of matching records.

    Examples
    --------
    >>> import openpayments_pmb2170 as op
    >>> op.count_payments(2024, state="RI", specialty="Neurology")  # doctest: +SKIP
    """
    params = _filters(state, specialty, company)
    params.update({"count": "true", "results": "false"})
    dataset_id = find_dataset(year, kind)
    return _get(f"/datastore/query/{dataset_id}/0", params)["count"]


def get_payments(year, state=None, specialty=None, company=None, kind="general",
                 max_rows=5000):
    """Download matching payment records as a clean DataFrame.

    The filters are sent to the API, so only matching rows are downloaded.
    Rows come in pages of 500; this function keeps asking for the next page
    until there are no more rows or ``max_rows`` is reached.

    Parameters
    ----------
    year : int
        Program year, for example ``2024``.
    state : str, optional
        Two-letter state code of the recipient, for example ``"NY"``.
    specialty : str, optional
        Text the recipient's specialty contains, for example ``"Neurology"``.
    company : str, optional
        Text the paying company's name contains, for example ``"Pfizer"``.
    kind : {"general", "research", "ownership"}, default "general"
        Type of payment.
    max_rows : int, default 5000
        Stop after this many rows. Use ``count_payments()`` first to see how
        many rows match.

    Returns
    -------
    pandas.DataFrame
        One row per payment, cleaned by ``clean_payments()``.

    Examples
    --------
    >>> import openpayments_pmb2170 as op
    >>> df = op.get_payments(2024, state="RI", specialty="Neurology")  # doctest: +SKIP
    """
    if not isinstance(max_rows, int) or max_rows < 1:
        raise ValueError(f"max_rows must be a positive whole number, got {max_rows!r}")
    params = _filters(state, specialty, company)
    dataset_id = find_dataset(year, kind)

    rows = []
    offset = 0
    while len(rows) < max_rows:
        limit = min(PAGE_SIZE, max_rows - len(rows))
        page = _get(f"/datastore/query/{dataset_id}/0",
                    {**params, "limit": limit, "offset": offset})["results"]
        rows.extend(page)
        if len(page) < limit:  # a short page means there are no more rows
            break
        offset += len(page)
        time.sleep(0.25)  # short pause between pages, to be polite to the server

    return clean_payments(pd.DataFrame(rows))
