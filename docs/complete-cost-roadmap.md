# Complete-cost comparison and care roadmap

The workspace accepts partial checkout observations and written supplier/shop quotes for a reviewed part. Monetary amounts are integer USD cents. Blank remains unknown, including a deliberately cleared item-price field. Zero requires owner confirmation that the quote explicitly includes or waives that cost. Catalog prices can visibly prefill the form; the saved quote remains an owner observation with its own source and date.

Delivered-item and installed-repair scopes never share a ranking. Installed scope requires hardware, consumables and labor amounts as well as delivery charges, tax, fees and core. Compare the same scope, quantity, condition and destination ZIP. The physical-vehicle fingerprint binds each quote; changing the delivery ZIP or mileage goal does not alter the fitment fingerprint.

Cash due includes the full core deposit. A possible refund is a separate conditional net and never determines the cash ranking. Incomplete, expired, superseded, other-vehicle or other-destination observations cannot become the cheapest current complete total. Checkout observations apply to their observation day; a future expiry is used only for a recorded written/shop quote. Calendar calculations use US Eastern dates.

The lowest complete cash total is distinct from an option ready for owner review. The latter additionally requires recorded supplier/VIN and OE/supersession evidence, known stock and warranty terms. Installed-repair review also needs labor warranty and shop findings. Neither state authorizes a purchase, a repair or a claim of independently verified manufacturer fitment.

## Maintenance history

Completed service entries are assigned to the current physical vehicle. Documented references can anchor a schedule; reported memory is retained but never silently promoted. Legacy maintenance entries remain visible for classification. Future dates, contradictory next-service instructions and mismatched mileage are rejected or surfaced. Duplicate saves retain one event.

The interval source is the [Volkswagen USA 2013 Jetta Sedan TDI factory maintenance card](https://pics.tdiclub.com/data/516/2013_Jetta_TDI.pdf), visually checked across its three pages. Only concise original summaries and numeric intervals are in source; the document and page images are not bundled. The published card stops at 130,000 miles. Later repetitions are labelled planning projections, with current VIN-specific instructions taking precedence. No repeated timing-belt replacement interval is inferred from the single first-replacement entry. DPF inspection and replacement are separate events. Missing history does not establish an overdue service or require replacement.

The mileage goal has a fixed starting odometer, so a later reading does not move the target. Future mileage milestones are projections, not claims that prior due work was completed. Actual documented service recalculates its next milestone. The existing diagnostic evidence continues to inform Review now / Plan next / Monitor; maintenance entries do not automatically clear historical faults.

## Endpoints and privacy

- Owner-only `POST /api/procurement/quotes` stores a structured private cost observation.
- Owner-only `POST /api/maintenance/services` stores documented or reported history.
- Authenticated `GET /api/maintenance/roadmap` reads the plan. The procurement response includes cost and care views.
- Private profile fields include the delivery ZIP and goal baseline. They are not sent to price sources.
- The decision brief is downloaded by the owner in the browser. It masks the VIN and is never emailed automatically.

Synthetic tests cover total-cost reversals, unknowns, refund handling, validity, scope/destination isolation, superseded observations, owner/read-only boundaries, recorded versus reported history, DPF state, timing-belt uncertainty, calendar arithmetic, goal stability and browser quote/service/download flows. No customer costs, VIN, ZIP or service assertions are in source.

Legacy maintenance ledger statements remain visible above the care roadmap and in the decision brief, including their confidence, notes and record IDs. Their date and mileage fields are not promoted to verified completion anchors, and their current-vehicle binding remains unverified. The existing JARVIS bridge receives a bounded summary through the maintained projection-note field, so a zero structured-history count cannot silently hide reported prior work. Original private records are unchanged.
