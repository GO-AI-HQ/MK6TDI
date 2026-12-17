# MECHANIC | MK6TDI
Private-by-design vehicle intelligence for JARVIS. An independent, read-only diagnostic application for the Mk6 Volkswagen TDI. No car control or live scanner connection is implemented.

## Run locally
Python 3.11+:
```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export MECHANIC_USER=mechanic
read -s MECHANIC_PASSWORD; export MECHANIC_PASSWORD
uvicorn mechanic.api:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000. Browser HTTP Basic login protects all data and API routes. Use a strong password; never expose plain HTTP to the internet. The local SQLite database defaults to data/mechanic.db. Back it up securely. Never commit it.

The dashboard supports manual diagnostic entries, source text imports, validated telemetry, maintenance/quotes, historical records, a local fault reference and optional OpenVAG lookup. Initial profile identifies the vehicle family only; enter private records after deploying securely. No sample values are presented as real readings.

## OpenVAG
Run a reviewed, pinned OpenVAG checkout separately using its own README; set OPENVAG_URL to its trusted private base URL. Lookups are best-effort and never substitute for OEM procedures. No upstream proprietary data or code is bundled.

## JARVIS MCP
```sh
export MECHANIC_API_URL=http://127.0.0.1:8000
python -m mechanic.mcp_server
```
Configure the MCP client for the stdio process above with MECHANIC_USER and MECHANIC_PASSWORD in its environment. The MCP exposes stored observations only; it cannot write data, send CAN commands, reset adaptations or clear codes. Use a separate restricted identity or gateway before any remote MCP deployment.

## HTTPS and production
The Dockerfile is a local/container starting point. For Cloud Run, do not use the ephemeral container filesystem as the system of record: migrate to managed PostgreSQL and configure authenticated HTTPS, service identities, secret management, access logs, backups and OAuth before real records are entered. Netlify frontend and custom hostname are planned, not configured. Do not publish personal vehicle records or scan files to GitHub. No hosting resources are created by this repository.

See docs/architecture.md for dependency decisions and diagnostic guardrails. Run pytest for automated tests.

## v0.2 cloud preview
Set MECHANIC_BUCKET to a dedicated private Google Cloud Storage bucket for durable records. The runtime identity needs object viewer and creator privileges on that bucket only. No shared production database required. Set a strong MECHANIC_PASSWORD and independent MECHANIC_READ_TOKEN via Secret Manager. The token allows read-only API access and is accepted by the stdio MCP bridge; it cannot save observations. Deploy behind HTTPS. Browser login uses Basic authentication for this personal preview; Google OAuth and custom domain are later improvements. Never share credentials or put them in GitHub. Health endpoint exposes only availability and storage mode. No live scanner access.

## v0.3 OBDeleven charts
Import original semicolon-delimited chart CSVs up to 50 KB via the dashboard. Original text and timestamped samples are retained privately; repeated identical exports are deduplicated on a best-effort basis. Missing values are not zero. Statistics and paired actual/requested errors are descriptive, not validated repair thresholds. Two read-only MCP chart tools expose historical chart records. No real vehicle exports are committed.

## v0.4 OpenVAG reference integration
Authenticated provider status, alias-aware local SQLite fault and component lookup, optional trusted HTTP API, and two read-only MCP tools. See [integration notes](docs/openvag-integration.md). An authorized database snapshot or reachable API is still required; no upstream corpus is bundled. Health endpoint: `/api/health`.

### CJAA / DQ250 measurement profiles
Chart analysis now includes candidate profile, exact channel matches, expected unit provenance, missing/unmapped data and descriptive boost/EGR paired deviations. GET /api/profiles and a read-only MCP tool expose profile definitions. See docs/measurement-profiles.md.

### Correlated diagnostics and telemetry explorer
Authenticated GET `/api/diagnostics` correlates stored historical fault records, narrative leads and the latest recognized chart for each candidate profile. Each component includes source record IDs, confidence, conditions, and suggested inspection steps. No hard-coded repair thresholds or safe-to-drive determinations. The dashboard adds selectable channels, matched-unit overlays, separate scales for different/unknown units, a timestamped sample cursor, and discontinuities for missing data. Existing private charts are reanalyzed without changing stored records. Read-only MCP tool: `get_correlated_diagnostics`.
