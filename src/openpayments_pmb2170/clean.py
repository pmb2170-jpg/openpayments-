"""Functions that clean and summarize downloaded payments."""

import pandas as pd

AMOUNT_COLUMNS = ["total_amount_of_payment_usdollars", "total_amount_invested_usdollars"]
FRONT_COLUMNS = ["date_of_payment", "company", "recipient_name", "specialty",
                 "recipient_state", "amount", "nature_of_payment_or_transfer_of_value"]


def clean_payments(df):
    """Make raw API rows easier to analyze.

    The API returns every value as text. This function:

    - adds ``amount``, the payment in dollars as a number
    - turns ``date_of_payment`` into a real date
    - adds ``company``, the name of the company that paid
    - adds ``recipient_name``, the doctor's name, or the hospital's name for
      payments to teaching hospitals
    - adds ``specialty``, the last part of the specialty path, for example
      ``"Neurology"`` from
      ``"Allopathic & Osteopathic Physicians|Psychiatry & Neurology|Neurology"``

    The new columns come first, and all original columns are kept.

    Parameters
    ----------
    df : pandas.DataFrame
        Raw rows from the API.

    Returns
    -------
    pandas.DataFrame
        The cleaned rows.

    Examples
    --------
    >>> raw = pd.DataFrame({"total_amount_of_payment_usdollars": ["12.50"],
    ...                     "covered_recipient_specialty_1": ["A|B|Neurology"]})
    >>> clean_payments(raw)[["specialty", "amount"]]
       specialty  amount
    0  Neurology    12.5
    """
    if df.empty:
        return df
    df = df.copy()

    for column in AMOUNT_COLUMNS:
        if column in df:
            df["amount"] = pd.to_numeric(df[column], errors="coerce")

    if "date_of_payment" in df:
        df["date_of_payment"] = pd.to_datetime(df["date_of_payment"], format="mixed",
                                               errors="coerce")

    if "applicable_manufacturer_or_applicable_gpo_making_payment_name" in df:
        df["company"] = df["applicable_manufacturer_or_applicable_gpo_making_payment_name"]

    if "covered_recipient_last_name" in df:
        first = df["covered_recipient_first_name"].fillna("")
        last = df["covered_recipient_last_name"].fillna("")
        name = (first + " " + last).str.strip()
        if "teaching_hospital_name" in df:
            name = name.mask(name == "", df["teaching_hospital_name"])
        df["recipient_name"] = name

    if "covered_recipient_specialty_1" in df:
        # keep the text after the last "|"
        df["specialty"] = df["covered_recipient_specialty_1"].str.extract(r"([^|]+)$")[0]

    front = [column for column in FRONT_COLUMNS if column in df]
    return df[front + [column for column in df if column not in front]]


def summarize(df, by="company", n=10):
    """Total, count and average payments by one column.

    Parameters
    ----------
    df : pandas.DataFrame
        Output of ``get_payments()``; it needs the ``amount`` column.
    by : str, default "company"
        Column to group by, for example ``"company"``, ``"recipient_name"``,
        ``"specialty"`` or ``"nature_of_payment_or_transfer_of_value"``.
    n : int, default 10
        Number of groups to keep, largest total first.

    Returns
    -------
    pandas.DataFrame
        One row per group with ``total_amount``, ``n_payments``,
        ``mean_amount`` and ``share_of_total``.

    Examples
    --------
    >>> df = pd.DataFrame({"company": ["A", "A", "B"], "amount": [10.0, 30.0, 5.0]})
    >>> summarize(df)[["company", "total_amount", "n_payments"]]
      company  total_amount  n_payments
    0       A          40.0           2
    1       B           5.0           1
    """
    if "amount" not in df:
        raise ValueError("df needs an 'amount' column; pass the output of get_payments()")
    if by not in df:
        raise ValueError(f"df has no column {by!r}")
    summary = (
        df.groupby(by)["amount"]
        .agg(total_amount="sum", n_payments="count", mean_amount="mean")
        .sort_values("total_amount", ascending=False)
        .head(n)
        .reset_index()
    )
    summary["share_of_total"] = summary["total_amount"] / df["amount"].sum()
    return summary
