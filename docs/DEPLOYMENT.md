# Run and deploy

Use the bundled Parquet snapshot for a first run. PostgreSQL support is optional. The app has no user accounts and is designed for the included public educational dataset. Do not put private customer data on a public deployment.

## Local Streamlit

Run `START_WINDOWS.cmd` or follow the [manual setup](../README.md#quick-start). The launcher works from its own folder and calls the local interpreter directly. It does not change PowerShell policy or system settings. The first install requires an internet connection.

## Optional PostgreSQL or Neon

1. Use a **dedicated** database with a role that can create a schema. The loader writes only the `commerceiq` schema. On a local PostgreSQL server you can use `createdb -U postgres commerceiq` once, if authorised. For Neon, create a separate project or database and copy its direct PostgreSQL URI, including the provider's SSL parameters.
2. Set `COMMERCEIQ_DATABASE_URL` in the current process. A sample variable name is in [.env.example](../.env.example). For the full cloud connection, use the [Neon setup](NEON.md) which reads .env or .env.local. Keep credentials out of source files, screenshots and Git history.
3. Run the importer once from the extracted project root. Then start Streamlit in that same environment.

### PowerShell 5.1

The following uses a hidden local prompt for a PostgreSQL URI. The variable is cleared after you stop Streamlit. Supply a PostgreSQL URI beginning with `postgresql://`. A JDBC URL will not work.

```powershell
$uri = Read-Host 'Dedicated CommerceIQ PostgreSQL URI' -AsSecureString
try {
    $env:COMMERCEIQ_DATABASE_URL = [System.Net.NetworkCredential]::new('', $uri).Password
    .\.venv\Scripts\python.exe -m commerceiq.database
    if ($LASTEXITCODE -ne 0) { throw 'Import stopped. Read the error above.' }
    .\.venv\Scripts\python.exe -m streamlit run app.py
} finally {
    Remove-Item Env:COMMERCEIQ_DATABASE_URL -ErrorAction SilentlyContinue
    $uri.Dispose()
}
```

For an already imported database, omit the import and its exit-code check. Run [03_analysis.sql](../sql/03_analysis.sql) in a SQL editor for the analytical views. The app reads all three facts inside one read-only transaction and caches them in the server process for 15 minutes. It is a historical snapshot, regardless of the selected backend.

The loader takes a transaction-scoped advisory lock, checks the existing tables, copies all facts and reconciles them before commit. It refuses to overwrite existing rows without `--refresh`. That flag truncates and reloads the three project tables atomically. Use it only when intentionally replacing the dedicated snapshot. To serve the app after loading, prefer a separate read-only role with schema usage and SELECT on the three tables.

## Hosting options

**Static dashboard** · Place `OPEN_DASHBOARD.html` at the published root as `index.html` and keep `reports/CommerceIQ.xlsx` in its relative folder. Publish [ATTRIBUTION.md](../ATTRIBUTION.md) alongside it. Test the Excel link and CSV export from the published site. Only aggregate values are embedded in the HTML.

**Streamlit host** · Connect your repository, point the app at `app.py` and use Python 3.12 with `requirements.txt`. The repository must contain `data/`, including its manifest, and `reports/`. No secret is needed in snapshot mode. To switch to PostgreSQL, first load the tables from a trusted machine, then configure the read-only URI as an environment variable or top-level app secret. Restart the service after switching data sources.

**Docker** · From the project root, use the included Dockerfile.

```bash
docker build -t commerceiq .
docker run --rm -p 127.0.0.1:8501:8501 commerceiq
```

For a Docker web service, use this directory as the build context and `Dockerfile` as the Dockerfile path. The process binds to the supplied `PORT`, falling back to 8501. Use `/_stcore/health` for process health. Verify the headline figures separately to confirm data access. The app requires WebSocket support. No cloud resources have been created.

## Rebuild and troubleshooting

- **No Python available** · The HTML report works without Python, Excel or Power BI. Extract all files before opening it.
- **Wrong Python** · Create a new virtual environment with a 64-bit Python 3.11, 3.12 or 3.13 interpreter. The launcher prefers 3.13.
- **Checksum failure** · Restore the original `data/` directory or rebuild the entire snapshot. The lock file pins the bytes of eight uncompressed Olist v2 CSV files. Keep the source CSV names and line endings unchanged. The geolocation CSV is unused.
- **Rebuild safely** · First try `python -m commerceiq.build --source path/to/olist.zip --out data/rebuilt`. Run without `--out` to replace the local facts. Restart the app after rebuilding. For HTML and Power BI use the publish commands in the README. The Excel report is an independent workbook of the supplied version. Its input sheets can be updated in Excel. Changing the source dataset requires reviewing the expected totals, data types and reporting dates.
- **No database desired** · Remove `COMMERCEIQ_DATABASE_URL` from the process and restart. A configured database failure is shown explicitly. The app does not silently fall back to another source.
- **Public use** · Preserve the dataset attribution, noncommercial and share-alike terms. See [ATTRIBUTION.md](../ATTRIBUTION.md).
