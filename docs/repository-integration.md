# Repository integration foundation

The ten fork revisions are pinned in mechanic/integrations.py. The registry is an inventory, not a package installation manifest. The only existing upstream data adapter is OpenVAG, which requires an authorized SQLite snapshot or trusted API. No upstream code is executed by the registry. Both OBD forks have now executed successfully in isolated CI; neither is installed into the MECHANIC runtime.

VAG Blocks and PyVCDS document plaintext label workflows. MECHANIC implements an independent, limited preview of comma-delimited group, field, label rows. Provide source attribution and exact controller identity. Example synthetic row: 003,1,Example label. Duplicate conflicting fields are excluded; unsupported rows (including redirects and group headings) are reported. Encrypted or binary labels are unsupported. Preview is owner-only, does not persist content or modify profiles, and never confirms applicability. No GPL source or proprietary diagnostic corpus is copied.

Other forks are reference-only or blocked pending compatible hardware, source license review, separate simulator testing and/or authorized data. In particular obd-mcp-server requires a different MCP SDK major version than MECHANIC; do not install it into the same environment without dependency verification. OBD2-mcp2 documents Bluetooth classic SPP, not verified OBDeleven connectivity. vag-tool targets a different engine. mcd-diag-rs consumes manufacturer data not bundled in the fork. No live hardware commands or fault clearing are enabled.

Authenticated GET /api/integrations lists real status. Owner-only POST /api/labels/preview previews labels. The existing eleven MCP tools remain unchanged for compatibility with JARVIS's explicit allowlist.

Next: obtain a licensed source dataset, validate exact ECU label mapping, test hardware-free simulator adapters in isolation, and extend diagnostics using the user's private chart exports. No personal vehicle data in public source.
