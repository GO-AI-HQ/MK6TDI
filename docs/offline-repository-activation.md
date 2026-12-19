# Offline repository activation

Live scanner access is parked. The release installs executable code from all ten pinned forks. It activates the specific functions below, not every upstream application or a verified controller database.

| Repository | Enabled function | Remaining limit |
| --- | --- | --- |
| obd-mcp-server | Real MCP process, synthetic vehicle, PID and DTC reads | No vehicle connection |
| obd2-mcp | Real Node MCP process, mock faults, freeze frames, readings and readiness | No vehicle connection |
| OBD2-mcp2 | Real MCP process, simulation, sensor discovery, readings, DTCs and vehicle information | No vehicle connection; upstream licence text absent |
| OpenVAG | Actual API health, stats and missing-DTC routes against disposable empty schema | Advertised populated database still absent |
| vag-blocks | Compiled upstream measuring-cell decoder | Qt desktop/serial functions inactive; uncertain formulas stay raw |
| PyVCDS | Upstream plaintext numeric label method | No verified controller labels; redirects and protected formats unsupported |
| vag-tool | Upstream KWP cells, fault/status and freeze-frame decoders | BMN-specific assumptions are not verified for CJAA; no transport or control functions |
| mcd-diag-rs | Upstream structured-payload decoder using supplied plaintext schema | No manufacturer database or verified CJAA schema; no extraction or vehicle functions |
| obdium | Upstream CAN response parser and RPM/load/coolant decoders for supplied recordings | Headless replay subset; desktop/serial functions inactive |
| vagcan | Upstream extended-data framing, including short/unknown records | Controller-specific bytes remain uninterpreted; personal noncommercial use only |

The dashboard shows a runtime receipt only after code from that exact installed revision passes fixed expected-output checks. Installation alone is not a pass. OpenVAG's code check does not make its reference corpus available. Its separately configured database/API adapter continues to report real coverage. HTTP stats containing zero counts now report `empty dataset` instead of available.

Six owner-only offline tools are under Repository intelligence → Open offline tool. Each starts with a synthetic example. The preview endpoint is `POST /api/integrations/offline/{repository}`. Inputs, outputs and controller claims are never saved to vehicle records, used as confirmed chart labels, or added to diagnostic correlation. Existing eleven read-only JARVIS tools keep their contract; the decision brief carries actual integration status and remaining limits. JARVIS does not gain a vehicle-write or arbitrary process tool.

## Build boundaries

`upstream/manifest.json` pins every fork. `fetch_sources.py` retrieves only explicitly selected files at those commits. `prepare_workers.py` builds an independent worker workspace from the approved plaintext decoders and schema modules. It does not build the upstream workspaces, desktop applications, extraction tools or vehicle transports. Original selected source, notices and generated corresponding source accompany the binaries in `/opt/vehicle-upstreams/workers/`.

The VAG Blocks decoder receives one Qt4-to-Qt5 spelling change. Its two explicitly uncertain formulas remain unknown in the adapter. The PyVCDS plaintext method is isolated without loading optional plugins; numeric group IDs use decimal instead of hexadecimal, and the wrapper handles blank/comment rows, rejects conflicting duplicates and accepts numeric rows only. Obdium replay accepts three standard PID response formats, validates their length/header before the legacy parser, and keeps SI units. Its upstream conversion paths with known incorrect formulas are not exposed.

Worker commands are fixed. They receive a fresh temporary directory and a minimal environment without dashboard credentials, cloud settings, private records or caller-selected paths. Inputs are bounded to 60 KB, nesting and node counts are bounded, processes time out, output is capped, and at most three offline processes run concurrently. Owner authentication and same-origin JSON checks apply to previews and revalidation. Read tokens cannot invoke them. Synthetic acceptance output remains separate from vehicle evidence.

## Validation

CI builds the actual production container, runs selected Rust module tests, initializes all three MCP servers and validates all ten receipts. It then exercises the six offline preview endpoints, unknown formulas, truncated data and the real plaintext worker through the browser. The vehicle ledger must remain empty before chart/browser fixtures are added. Existing chart, catalog and repair-workbench checks remain required.

## Release rights

This personal deployment is not a commercial release clearance. `vagcan` declares PolyForm Noncommercial 1.0.0. PyVCDS has a placeholder GPLv2+ notice, and the pinned OBD2-mcp2 source has no licence text. vag-tool declares MIT in Cargo metadata without a separate licence file, and its cell decoder attributes GPL implementations. These need explicit rights review before distributing or selling a combined product. No vendor label corpus is bundled.
