# CommerceIQ

[Connect to Neon on Windows](docs/NEON.md) · Run `SETUP_NEON.cmd` for the cloud database and private Excel report.

**E-commerce sales and revenue intelligence** · Brazil · January 2017 – July 2018

How did a Brazilian marketplace more than double the value of delivered orders while the average basket barely changed? CommerceIQ follows the orders behind that growth, from the products customers bought to the dates their purchases arrived.

[Quick start](#quick-start) · [Screenshots](#dashboard-screenshots) · [Findings](docs/DECISION_BRIEF.md) · [Data dictionary](docs/METRICS.md) · [Power BI](powerbi/README.md) · [Deployment](docs/DEPLOYMENT.md)

| Delivered merchandise | Delivered orders | Unique buyers | On-time delivery |
| ---: | ---: | ---: | ---: |
| **R$12,342,450.49** | **89,860** | **86,960** | **93.17%** |

These are historical results from the [Olist dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). Gross merchandise value (GMV) counts item prices on delivered orders. It excludes freight. Olist's marketplace revenue and profit cannot be inferred from these prices.

## Quick start

1. Extract the entire ZIP. Keep the folders together.
2. Double-click **[OPEN_DASHBOARD.html](OPEN_DASHBOARD.html)**. You can explore six pages, switch markets, compare periods and export CSV files offline. When viewing the code on GitHub, download the ZIP first.
3. For custom month ranges, state filters and product drill-down, double-click **[START_WINDOWS.cmd](START_WINDOWS.cmd)**. The launcher uses 64-bit Python 3.11–3.13 and installs packages into a local virtual environment on first run. Open [localhost:8501](http://localhost:8501). Stop with Ctrl+C.
4. Open **[reports/CommerceIQ.xlsx](reports/CommerceIQ.xlsx)** for a four-sheet Excel brief or **[powerbi/CommerceIQ.pbip](powerbi/CommerceIQ.pbip)** for the Power BI project.

The bundled snapshot works without Kaggle sign-in, a cloud account or a database server. The Python environment needs internet access for first-time installation.

<details>
<summary>Manual setup on Windows PowerShell</summary>

From the extracted folder, use the Python version installed on your machine.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

If port 8501 is occupied, append `--server.port 8502`. If the environment was created under a different folder, create a fresh virtual environment here.
</details>

<details>
<summary>macOS or Linux</summary>

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
</details>

## Dashboard screenshots

Click any image for the full-size view. These four captures come from the offline report.

| Executive overview | Customer retention |
|:---:|:---:|
| [![Monthly GMV and leading categories](docs/images/overview.png)](docs/images/overview.png) | [![Buyer segments, payment mix and return cohorts](docs/images/customers.png)](docs/images/customers.png) |
| **Delivery performance** | **Demand forecast** |
| [![State-level delivery outcomes](docs/images/delivery.png)](docs/images/delivery.png) | [![Historical forecast and holdout comparison](docs/images/forecast.png)](docs/images/forecast.png) |

[View the interactive Streamlit workspace](docs/images/explorer.png)

## What the data shows

| Question | Evidence | Suggested decision |
|---|---|---|
| What drove growth? | January–July GMV rose **161.59%** year over year. Order volume rose **160.78%**, while basket value rose **0.31%**. | Plan for more orders per day. Track dispatch time before raising volume targets. |
| Where did service slip? | On-time delivery fell from **96.37% to 92.06%** over the same months. Among reviewed orders, **63.69%** of late arrivals scored one or two stars versus **9.38%** for on-time arrivals. | Separate seller dispatch from transit delays. Test a change on comparable routes. |
| Who could return? | **2,609** buyers ordered repeatedly. Another **15,924** buyers ordered once, were in the top spend quartile and had gone over 90 days without an order. | Test a win-back campaign with a random holdout. Measure incremental orders. |
| Can a forecast beat last month? | The three-month mean won validation but scored **8.27%** error on holdout versus **4.67%** for the previous-month baseline. | Keep the baseline and gather more history before relying on a seasonal model. |

[Read the decision brief and demonstration guide](docs/DECISION_BRIEF.md)

## System architecture

```mermaid
flowchart TD
    A["Olist v2 · eight source files"] --> B["Verify checksums and keys"]
    B --> C["Clean dates and convert to centavos"]
    C --> D["Order, item and payment facts"]
    D --> E["Parquet snapshot"]
    D --> F["PostgreSQL tables"]
    F --> G["Seven analytical views"]
    E --> H["Python metrics and backtests"]
    F --> H
    H --> I["Streamlit and Plotly"]
    H --> J["Offline HTML report"]
    H --> K["Excel snapshot"]
    H --> L["Power BI model and DAX"]
```

Every order can have multiple items, payment entries and reviews. The pipeline aggregates items and payments separately and selects one answered review per order. This prevents a common analytics error where a basket with three items and two payments becomes six sales rows.

## Explore the project

| Path | Purpose |
| --- | --- |
| [app.py](app.py) | Seven Streamlit pages with state filters, interactive charts, cohorts and downloadable tables |
| [commerceiq/](commerceiq/) | Source verification, transformations, business metrics, forecasting, Postgres import and report generation |
| [data/manifest.json](data/manifest.json) | Source counts and checksums of the three included Parquet files |
| [sql/](sql/) | Schema, seven views and read-only examples covering window functions, cohort grids and reconciliation |
| [powerbi/](powerbi/) | Two report pages, 16 visuals, 12 DAX measures, an embedded model and portable CSV |
| [reports/CommerceIQ.xlsx](reports/CommerceIQ.xlsx) | Brief, Months, Categories and States with formulas, a chart and reconciliation checks |
| [web/template.html](web/template.html) | Responsive HTML, CSS and JavaScript with no external runtime dependencies |
| [tests/](tests/) | Analytical, data integrity, UI, database and export tests |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Local Postgres, Neon, Docker, hosting, refresh and troubleshooting |

## Engineering workflow

The following commands assume an active Python environment. On Windows, replace `python` with `.\.venv\Scripts\python.exe` if you used the launcher.

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

The default run includes 17 tests. Two database checks are opt-in. The [CI workflow](.github/workflows/ci.yml) provisions a disposable PostgreSQL 16 service, imports the snapshot and runs all 19 tests. The [verification notes](docs/VERIFICATION.md) distinguish local results from external services.

To reproduce the data and reports from an original Olist v2 archive, use a clean project copy. The build verifies each input against [source-lock.json](source-lock.json).

```bash
python -m commerceiq.build --source /path/to/olist.zip
python -m commerceiq.publish
python -m commerceiq.powerbi
```

The first command also accepts a folder of extracted CSV files. Omit `--source` to try the public Kaggle download. The last two commands regenerate HTML and Power BI. The supplied Excel workbook and screenshots are fixed reports of this version. See [refresh instructions](docs/DEPLOYMENT.md) before editing the Power BI files.

## Scope and attribution

This portfolio project uses historical Brazilian marketplace data. It has no connection to a current store or payment system. The reporting window deliberately excludes the sparse beginning and end of the source extract.

Data and adaptations © Olist, available under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). [Attribution and changes](ATTRIBUTION.md) · [Metric definitions and limitations](docs/METRICS.md)

**Parth Lahane** · [GitHub](https://github.com/Parth0529)
