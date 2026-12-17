# OpenVAG integration — v0.4
Reference API and schema: https://github.com/GO-AI-HQ/OpenVAG/tree/407d5e042cf46d55087ed4ae4e056605f2b04f08
The upstream README describes 995 DTC entries, 1,103 variants and 341 components. These are documentation figures, not verified runtime counts. The database is ignored by Git; the documented initialization script and database were not found at the pinned revision. Obtain an authorized snapshot or trusted running API from the maintainer before populating the integration. Do not scrape or import proprietary diagnostic data without permission.

## Options
- `OPENVAG_DB_PATH`: path to an authorized, immutable SQLite snapshot with the documented schema. Use a read-only mount or include a permitted snapshot in a private build context. Set `OPENVAG_DATASET_REVISION` to the verified snapshot version/hash. No write or initialization is performed by MECHANIC.
- `OPENVAG_URL`: trusted HTTPS API (HTTP only for loopback). Only normalized fault codes and component identifiers are sent, never vehicle records or credentials. Prefer local database.
- Neither configured: local fault notes remain available. Provider status explicitly reports not configured.
Authenticated endpoints: GET /api/integrations/openvag, GET /api/fault/{code}, GET /api/components/{identifier}. The read-only MCP bridge exposes provider status and component lookup. No vehicle state changes are supported.
No genuine upstream corpus is included in this release; CI uses synthetic schema fixtures only. Database license and provenance must be verified separately from upstream software licensing.
