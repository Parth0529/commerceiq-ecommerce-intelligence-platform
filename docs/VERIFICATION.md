# Verification record

The project was exercised locally with Linux, Python 3.12, PostgreSQL 16.2 and Chromium. Tests use the historical Olist snapshot. External services are optional.

| Layer | Verification |
|---|---|
| Source | Rebuilt the facts from the public Olist archive and verified the selected CSV checksums. |
| Python | Checked source keys, foreign keys, amounts, reconciliation, empty filters, RFM, timing exclusions, cohort boundaries and forecast chronology. |
| PostgreSQL | Loaded 99,441 orders, 112,650 line items and 103,886 payment entries into a disposable server. Compared database views with the Python results and checked accidental overwrite protection. |
| Offline dashboard | Visited the six pages at 1440×960 and 360×800 in Chromium. Exercised period, region, metric and search controls, checked page width and downloaded CSV. |
| Streamlit | Ran all seven views in Streamlit's test harness and checked the filtered overview. Rendered the executive page and customer charts in a browser. |
| Excel | Inspected the rendered brief, recalculated a changed input and restored it. Checked four sheets, chart presence, cached figures, formula errors and two zero reconciliation differences. |
| Power BI | Checked 21 report JSON documents against their declared Microsoft schemas. Verified all 16 visual field references and decompressed the model's 507 rows for comparison to the original aggregation. |

## Reproduce the automated suite

From an active virtual environment install `requirements-dev.txt` and run `python -m pytest -q`. This runs 17 tests with no database. For all 19 tests, use a dedicated disposable PostgreSQL database. Set `COMMERCEIQ_DATABASE_URL`, run `python -m commerceiq.database`, then set `COMMERCEIQ_TEST_WRITER=1` before starting pytest. The writer check deliberately tries to import again and verifies the refusal. A read-only database account should leave the writer flag unset.

## Limits

Power BI Desktop, the Windows command launcher, Docker image build and hosted deployment were not run in this Linux environment. GitHub Actions is included as a configuration file. No public CI result or cloud deployment is claimed. The forecast is a historical exercise with four holdout forecasts. No campaign experiment or operational impact is claimed.
