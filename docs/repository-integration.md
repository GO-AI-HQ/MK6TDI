# Repository integration foundation

The ten fork revisions are pinned in mechanic/integrations.py. The registry is an inventory, not a package installation manifest. The only existing upstream data adapter is OpenVAG, which requires an authorized SQLite snapshot or trusted API. No upstream code is executed by the registry. Both OBD forks now install in isolated environments in the container and execute fixed simulator reads at startup. Runtime receipts distinguish a successful check from installation or old CI evidence. See runtime-activation.md.

VAG Blocks and PyVCDS document plaintext label workflows. MECHANIC implements an independent, limited preview of comma-delimited group, field, label rows. Provide source attribution and exact controller identity. Example synthetic row: 003,1,Example label. Duplicate conflicting fields are excluded; unsupported rows (including redirects and group headings) are reported. Encrypted or binary labels are unsupported. Preview is owner-only, does not persist content or modify profiles, and never confirms applicability. No GPL source or proprietary diagnostic corpus is copied.

Other forks are reference-only or blocked pending compatible hardware, source license review, separate simulator testing and/or authorized data. In particular obd-mcp-server requires a different MCP SDK major version than MECHANIC; do not install it into the same environment without dependency verification. OBD2-mcp2 documents Bluetooth classic SPP, not verified OBDeleven connectivity. vag-tool targets a different engine. mcd-diag-rs consumes manufacturer data not bundled in the fork. No live hardware commands or fault clearing are enabled.

Authenticated GET /api/integrations lists real status. Owner-only POST /api/labels/preview previews labels. The eleven MCP tool names remain compatible with JARVIS's explicit allowlist; get_correlated_diagnostics adds the purchasing, maintenance and integration decision brief.

Remaining dependencies: obtain a licensed source dataset, validate exact ECU label mapping, and validate a compatible local hardware transport before enabling live scanner reads. No personal vehicle data in public source.
