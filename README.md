# openpayments_pmb2170

A Python client for the [CMS Open Payments](https://openpaymentsdata.cms.gov) API. It finds the right dataset, downloads matching payments page by page, and returns clean pandas DataFrames.

Open Payments is the federal database of payments from drug and medical device companies to doctors and teaching hospitals, such as consulting fees, speaking fees, meals and travel. The data is public, but the API is awkward to use directly:

- each program year and payment kind is a separate dataset with its own ID
- filters use a nested `conditions[0][property]=...` query format
- results come back 500 rows at a time, with every value stored as text

This package handles those steps for you.

- **Documentation:** <https://openpayments-pmb2170.readthedocs.io>
- **Package on TestPyPI:** <https://test.pypi.org/project/openpayments-pmb2170/>

## Installation

The package is on TestPyPI. Its dependencies (pandas and requests) come from the regular PyPI:

```bash
pip install --index-url https://test.pypi.org/simple/ \
            --extra-index-url https://pypi.org/simple/ openpayments-pmb2170
```

**No API key is needed.** The Open Payments API is free and open, so there is nothing to sign up for or store.

## Quick start

```python
import openpayments_pmb2170 as op

op.list_datasets()                                         # which years exist?
op.count_payments(2024, state="RI", specialty="Neurology") # how many records match?

df = op.get_payments(2024, state="RI", specialty="Neurology")
op.summarize(df, by="company")                             # top paying companies
```

## Functions

| Function | What it does |
|---|---|
| `list_datasets()` | Lists the datasets: year, kind (general, research, ownership) and ID |
| `find_dataset(year, kind="general")` | Returns the dataset ID for a year and kind |
| `count_payments(year, state=None, specialty=None, company=None, kind="general")` | Counts matching records without downloading them |
| `get_payments(year, state=None, specialty=None, company=None, kind="general", max_rows=5000)` | Downloads matching records, page by page, as a clean DataFrame |
| `clean_payments(df)` | Turns amounts into numbers and dates into dates, and adds short `company`, `recipient_name`, `specialty` and `amount` columns |
| `summarize(df, by="company", n=10)` | Totals, counts and averages payments by any column |

The filters run on the server, so only matching rows are downloaded. `state` must be a two-letter code and matches exactly. `specialty` and `company` match any value that contains the text, so `company="Pfizer"` matches "Pfizer Inc.".

## Errors and rate limits

CMS does not publish a rate limit. The package is polite anyway: it pauses briefly between pages, and when the server answers 429 (too many requests) or 5xx (server error), it waits 1, 2 and then 4 seconds before trying again. Every request has a timeout.

The site blocks requests that don't identify themselves (HTTP 403), so every request sends a `User-Agent` header with the package name and a contact email.

Errors are easy to catch:

- `ValueError`: an argument is invalid, for example `state="New York"`. This is checked before any request is sent.
- `DatasetNotFoundError`: there is no dataset for that year. The message lists the years that exist.
- `OpenPaymentsError`: the API could not be reached or returned an error.

## Using the data responsibly

A payment in Open Payments is not evidence of wrongdoing. Most records are routine, such as a meal at an educational event. Doctors can dispute records, and CMS updates each year's data after publication.

## Development

```bash
uv sync            # install the package and its development tools
uv run pytest      # run the tests (no network needed)
uv run make html --directory docs/   # build the documentation
uv build           # build the package into dist/
```

The tests never call the real API. They replace the network call with a fake that returns saved responses from `tests/data/`, and check paging, filters, retries, error handling and cleaning.

## License

`openpayments_pmb2170` was created by Paulina Bertilsson. It is licensed under the terms of the MIT license.

## Credits

`openpayments_pmb2170` was created with [`cookiecutter`](https://cookiecutter.readthedocs.io/en/latest/) and the `qmss-pkgs-cookiecutter` [template](https://github.com/QMSS-G5072-2026/qmss-pkgs-cookiecutter).
