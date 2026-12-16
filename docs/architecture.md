# Integration map and guardrails

MK6TDI is the application; upstream forks remain independent. No upstream source has been copied or executed in v0.1.

| Repository (GO-AI-HQ) | Use | Status |
| --- | --- | --- |
| OpenVAG | optional private HTTP API for fault details | adapter implemented, service deployment pending |
| obd-mcp-server | safety policy architecture and simulator reference | evaluate before integration |
| obd2-mcp | generic OBD read-only reference | evaluate later |
| OBD2-mcp2 | alternative Bluetooth protocol reference | evaluate later |
| vag-blocks | KWP2000 measuring-block research | archived/unstable, no runtime use |
| vag-tool | raw CAN and TP2.0 research | different engine, simulator only; no runtime use |
| mcd-diag-rs | metadata processing | proprietary data must be legitimately licensed |
| PyVCDS | protocol research | archived, experimental |
| obdium | design inspiration | GPL obligations require review |
| vagcan | telemetry research | license and protocol compatibility review |

Verify code and data licenses independently. Pin reviewed revisions before any dependency installation. No raw CAN or write commands allowed from AI.

Data-quality policy: store original scan text and confidence. A missing block is not zero. Unlabeled, contradictory or implausible values are invalid until independently mapped to this ECU. Generic zero values are unverified, not healthy. Track operating conditions, units, date and mileage. Never infer physical flywheel health from lack of codes. Brake, steering or severe drivetrain symptoms require qualified assessment. No roadworthiness certification.

v0.1 rules are triage only, historical code occurrence is not active diagnosis. The dashboard does not predict remaining component life. For production: managed PostgreSQL, migrations, per-user authorization, OAuth, scoped remote MCP token, TLS, backups and audit logs. Separate this project from commercial production and never store personal records in GitHub.

Useful references: https://wiki.ross-tech.com/ ; https://www.nhtsa.gov/nhtsa-datasets-and-apis ; https://erwin.vw.com/ . Verify applicability by engine, ECU software and VIN privately.
