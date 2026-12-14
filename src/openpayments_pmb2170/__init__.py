"""openpayments_pmb2170: a Python client for the CMS Open Payments API.

Open Payments is the federal database of payments from drug and medical device
companies to doctors and teaching hospitals. This package finds the right
dataset, downloads matching payments page by page, and returns clean pandas
DataFrames.
"""

from importlib.metadata import version

from .api import (
    DatasetNotFoundError,
    OpenPaymentsError,
    count_payments,
    find_dataset,
    get_payments,
    list_datasets,
)
from .clean import clean_payments, summarize

__version__ = version("openpayments_pmb2170")

__all__ = [
    "list_datasets",
    "find_dataset",
    "count_payments",
    "get_payments",
    "clean_payments",
    "summarize",
    "OpenPaymentsError",
    "DatasetNotFoundError",
]
