# RockAuto supplier integration

Manual catalog and owner-entered quotes are available without an external service. The optional adapter is disabled by default. It uses the single read-only tool search_part_number with a fixed candidate list and sends only the part number. No VIN, diagnostic records, private quotes, purchases, arbitrary URL requests or scheduled calls.

Reviewed third-party source: https://github.com/BrianLeishman/rockauto-mcp/tree/f41c2bf97a527d567beba6545e71ecaf7f935414 . README describes MIT; a separate LICENSE at the root was not available in the review. No upstream code copied or installed. Exact-number lookup drops price fields in the upstream implementation. Vehicle search does not accept an engine parameter. Therefore neither is adequate for verified pricing or fitment. The local adapter uses exact-number discovery only and never infers price or stock. All results are untrusted catalog candidates.

Before enabling an operator must establish authorization to access the catalog, review terms and provider cost, and validate the approved HTTPS Streamable HTTP MCP endpoint with its expected schema. Configure ROCKAUTO_MCP_URL and ROCKAUTO_MCP_APPROVED=yes only after that review; if required, store ROCKAUTO_MCP_TOKEN in Secret Manager. No public endpoint is configured by default. No automatic retries. The SDK connection is bounded by a 20-second timeout and redirects are disabled. The tests simulate responses and do not establish live provider availability.

Apify's third-party catalog-price actor documents price, core and fitment fields: https://apify.com/dataspryva/rockauto-catalog-price-and-fitment-lookup . It is not an official RockAuto service; it is metered and its documented proxy behavior requires separate review. No Apify account, token, scraping run, or paid subscription is enabled by this release.

JARVIS's existing eleven-tool allowlist remains unchanged. The owner explicitly initiates external supplier lookups from the MECHANIC dashboard; quotes can be entered after direct confirmation.
