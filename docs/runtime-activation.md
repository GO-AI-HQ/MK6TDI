# Runtime activation and JARVIS decision brief

The original two-server activation below is now extended by [offline repository activation](offline-repository-activation.md): a third MCP simulator, six isolated offline workers, and an actual OpenVAG API/schema check. That document defines the enabled subsets and remaining data/licence limits. Live scanner access remains parked.

The container installs two exact upstream revisions in separate environments:

| Repository | Revision | Runtime mode |
| --- | --- | --- |
| obd-mcp-server | d317182138804af555214321bb57e9ec7139abfc | Python virtual environment, synthetic simulator |
| obd2-mcp | fa378ac836adef077ff0b0cef63bb6f38d06168a | Compiled Node server, explicit mock connection |

The Python server uses its own locked MCP 2 environment; MECHANIC retains MCP 1. The Node build uses its lockfile and removes development and optional hardware dependencies after compilation. Upstream source, licenses and notices remain in the image. Git revisions are checked at build time and matched to the installed manifest at runtime.

At application startup, MECHANIC initializes each real upstream MCP process, lists its tools and invokes four fixed reads. The Python check verifies synthetic standard PIDs and DTC provenance. The Node check verifies simulated faults, freeze frame, sensor readings and readiness. Processes receive a minimal environment with no dashboard, cloud or read-token environment variables. Connections and arguments are fixed in application code. No arbitrary dispatch, physical adapter selection or clearing tool is exposed. Responses and elapsed work are bounded; processes and temporary issue databases are removed after the check.

GET /api/integrations reports actual execution receipts for this container process. Owner-only POST /api/integrations/validate repeats the checks. An installed dependency is not called operational until its reads pass. Simulator data never enters the private vehicle ledger, chart analysis, maintenance history or procurement recommendations. A failed probe does not claim vehicle connectivity. Local source-only installs honestly report the runtimes as not installed.

JARVIS keeps the existing eleven-tool contract. get_correlated_diagnostics now adds decision_brief: application-filtered cached supplier offers and images, observed complete-cost comparisons, documented maintenance projections and integration availability. These are additive fields; old diagnostic fields remain. Reading this tool does not refresh supplier prices, create records or execute simulators. Offer timestamps and incomplete amounts remain explicit. The private VIN is excluded from the brief's vehicle identity fields. The read token remains unable to write records or invoke owner validation.

RockAuto request receipts persist privately alongside catalog records, keyed to the configured endpoint. Status distinguishes a successful stored catalog request, the last failed request, and a provider never checked in this installation. A catalog success never establishes pricing, inventory or exact vehicle fitment.

OpenVAG still requires an authorized database or API; the pinned source does not include the advertised populated corpus. Plaintext label previews require supplied authorized controller labels. Hardware-oriented repositories cannot become a live vehicle connection without compatible local hardware and a validated transport. None of these dependencies is represented as active merely because its repository was forked.

Validation includes unit tests for environment isolation, fixed mock arguments, provenance rejection, owner/read-token boundaries, manifest mismatch and persistent RockAuto status. The CI container smoke verifies both actual installed processes and confirms the vehicle ledger remains empty. Existing chart, catalog and workbench browser checks remain required.

The JARVIS image overlay in deployment/Jarvis.Dockerfile extends the inspected existing private image without copying that image's source into this public repository. Its patcher checks both source hashes before adding bounded decision-brief presentation and instructions to distinguish cached item prices, incomplete totals, fitment gaps and simulator status. It preserves the original owner verification, MCP endpoint allowlist, eleven tool names, token binding and unrelated conversation isolation. Presentation keeps unknowns and timestamps, explicitly marks omitted details, and stays below the existing model-context ceiling.
