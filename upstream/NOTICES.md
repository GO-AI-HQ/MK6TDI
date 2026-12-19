# Worker source and notices

Each source revision is recorded in `manifest.json`; links resolve under `https://github.com/GO-AI-HQ/{repository}/tree/{revision}`. Full selected original files and licence notices accompany the image under `/opt/vehicle-upstreams/workers/sources`. Generated worker code and its build inputs are under `workers/corresponding-source`. The public MECHANIC repository contains the exact preparation and isolation wrappers needed to reproduce them.

VAG Blocks and obdium declare GPL-3.0-or-later/GPL-3.0. PyVCDS contains a placeholder GPLv2+ notice; retain it unchanged. The corresponding workers are separate programs, not imported into MECHANIC's application process. Their source and modifications remain available alongside the image. mcd-diag-rs declares BSD-3-Clause and its original copyright/disclaimer is retained. vag-tool declares MIT in its Cargo metadata, with no separate licence file in the pinned source; its cell-decoder comments also attribute GPL implementations. These declarations do not resolve all redistribution questions.

vagcan declares PolyForm Noncommercial 1.0.0. Its independent record-framing module is enabled for this personal, noncommercial car project. Do not carry this worker into a commercial distribution without permission. OBD2-mcp2 has no licence text in the pinned tree; obtain clarification before distribution. This build does not represent commercial release clearance.

OpenVAG declares MIT. Its published source contains a schema but not the advertised populated database. No replacement corpus, proprietary labels or vehicle-specific raw layout is represented as upstream data.
