# Changelog

<!--next-version-placeholder-->

## v0.1.0 (14/12/2026)

- First release of `openpayments_pmb2170`.
- `list_datasets()` and `find_dataset()` look up dataset IDs in the API's catalog.
- `count_payments()` and `get_payments()` with server-side filters (`state`, `specialty`, `company`), automatic paging and a `max_rows` cap.
- `clean_payments()` and `summarize()` to clean and summarize the payments.
- Retries with backoff when the server is busy, a timeout and a User-Agent header on every request.
