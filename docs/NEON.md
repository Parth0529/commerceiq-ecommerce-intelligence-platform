# Run CommerceIQ with Neon

The Streamlit dashboard runs on your computer. Neon hosts the historical Olist records and a private copy of the Excel report. A cloud data connection does not publish a public web page.

## Windows

1. Extract the whole archive to a fresh folder. Install Python 3.11–3.13, Node.js 22.12+ and Microsoft Edge.
2. Double-click `SETUP_NEON.cmd`. It sets up a virtual environment and npm packages. Sign in to the account with access to the CommerceIQ project when prompted. If sign-in fails, run `neon login` in PowerShell and retry. The CLI reads the included project link and applies the private bucket configuration.
3. Wait for the dashboard and download checks to finish. Open [the local dashboard](http://127.0.0.1:8503). Keep the terminal running. Press Ctrl+C to stop it.
4. On subsequent visits, run `npm start` from this folder. For a fresh verification use `npm run live`. If credentials expire, repeat setup.

The launcher expects the existing snapshot on the production branch. It never replaces records. If your network blocks port 5432, run the following in the extracted folder in PowerShell after deployment.

```powershell
$env:COMMERCEIQ_TRANSPORT = "https"
npm run live
```

## Manual setup

Use an activated virtual environment. Start from the directory containing app.py. The included .neon file contains only the project identifiers. A fresh Git checkout can restore that link using the init command below.

```sh
python -m pip install -r requirements-dev.txt
npm ci --include=dev
npm i -g neon@latest
neon login
neon init -y --org-id org-restless-pine-93624107 --project-id divine-star-15179306 --branch production --services postgres,object-storage
neon deploy --project-id divine-star-15179306 --branch production
npm run build
npm run live -- --once
```

If the global install fails, use `npx neon@latest` instead of `neon`. Verification uses Edge on Windows and Chrome elsewhere. Set `COMMERCEIQ_BROWSER_PATH` to another installed Chromium executable as needed. To check a running instance on port 8503, run `npm run verify`.

## Data and access

- The dedicated database is `commerceiq_db`. The dashboard uses Psycopg and the pooled `DATABASE_URL` for read-only snapshot queries. The optional HTTPS transport is restricted to this project and reads the immutable release in pages.
- The private bucket is `uploads`. The server uses the four AWS variables in [.env.example](../.env.example) for S3-compatible requests. The workbook key includes its SHA-256 digest. An unsuccessful read or byte mismatch disables the download. The browser receives only the report bytes.
- Configuration priority is explicit offline mode, local `COMMERCEIQ_DATABASE_URL`, process environment, then .env if present or .env.local otherwise. Keep each connection bundle together. Never commit these files or share their contents. Use server-side secrets for hosting.
- `npm run build` validates the bucket declaration, compiles Python, runs lint and tests offline. The optional writer tests require a disposable PostgreSQL database. Never set `COMMERCEIQ_TEST_WRITER` on production.
- Only for a missing snapshot, `npm run provision` checks the direct database identity, imports through `DATABASE_URL_UNPOOLED` if the schema is absent and uploads the report if missing. It requires TCP and write access. Verification checks 89,860 delivered orders, 86,960 buyers, R$12,342,450.49 in merchandise and zero aggregation gaps. The 505 source payment differences are retained.
- The dashboard caches reads for 15 minutes. Restart Streamlit after changing configuration. The standalone HTML file always uses historical local data.

