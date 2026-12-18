# Vehicle care and procurement workspace

The main view presents next steps, application-filtered part cards and a conditional value choice. Diagnostics, charts, workshop quotes, repository availability and original records remain available through progressive disclosure. The additional-mileage goal is a planning target, not a prediction of remaining life.

## Identity and fitment

The initial reviewed application is a 2013 Volkswagen Jetta 2.0 TDI with a CJAA controller-family candidate and DQ250 transmission. Saved profile and recorded controller conflicts stop supplier requests and exclude offers. A VIN is stored only in private record storage. The official [NHTSA vPIC](https://vpic.nhtsa.dot.gov/) decoder checks basic year, make, model and fuel identity; it does not establish an exact engine code, build, emissions configuration or part fitment. No VIN is sent to price sources.

Supplier confirmation is an owner-recorded reference for one source, one part and a vehicle fingerprint including the VIN, build/emissions fields and recorded engine/transmission controller revisions. A changed identity invalidates the association. A matching part number or a decoded VIN never creates confirmation automatically.

## Live supplier offers

Reviewed product pages are fixed in `mechanic/procurement.py`. The first flywheel sources are:

- [Cascade German LuK DMF126](https://cascadegerman.com/product/flywheel-common-rail-dsg/): the supplier documents CJAA/DSG application and OE reference 03L105266DC.
- [IDParts Sachs 2295000541](https://www.idparts.com/dsg-flywheel-2009-sachs-03l105266dc-2295000541-p-12992.html): a separate OE-supplier candidate.
- [FCP Euro LuK](https://www.fcpeuro.com/products/audi-vw-dual-mass-flywheel-luk-03l105266dc) and [Genuine VW](https://www.fcpeuro.com/products/vw-flywheel-genuine-vw-03l105266dc): same reviewed OE reference, not equivalent warranty or delivered cost by assumption.
- [Team Vehicle LuK DMF126](https://teamvehicle.com/products/luk-dmf126): exact manufacturer SKU/MPN, brand and USD offer. The source spells the manufacturer as LUK AUTOMOTIVE SYSTEMS; that exact alias is accepted. Seller warranty, delivered cost and VIN fitment still require confirmation.

DPF and low-pressure EGR-filter candidates use the existing reviewed references. The DSG service category deliberately has no automatically priced kit until exact fluid specification, quantity and kit scope are reviewed. Nothing invents an economy option merely to fill a column.

Only JSON-LD `Product` nodes matching a reviewed identifier and product URL can supply a price. Accept one unambiguous positive USD `Offer`, reject expired offers, ranges, related products, list-price placeholders, changed brands and explicit manual/solid-flywheel product titles. Unit-price specifications are accepted only when the non-list-price amount is unambiguous. Stock is reported only when explicitly supplied. Images use reviewed supplier/CDN HTTPS hosts and no-referrer requests; no generated product images or arbitrary image URLs.

Refresh is owner-initiated, bounded, redirect-restricted and has no automatic retries. Each source can fail independently. Access denial, unsupported schema and absent prices remain visible; no access control is bypassed. Cached prices expire after 15 minutes for recommendation purposes, while their previous values stay labelled for reference. Public price snapshots are stored privately and never added to source control.

## Recommendation policy

Economy, OE supplier and Genuine are provenance-based categories, not numeric quality scores. Among reviewed new OE-supplier/Genuine options with fresh USD prices and reported stock, select the lowest item price as a conditional value candidate. A single priced option is explicitly labelled as such; no cross-supplier savings are asserted. Shipping, tax, core, bolts, labor, warranty and fitment remain separate. Unknown amounts never become zero or a delivered total. A recommendation does not authorize a purchase or prescribe replacement from a fault code.

The matching diagnostic component supplies linked record IDs, measurements, fault codes, dates, confidence and next checks. The inspection step precedes a purchase. The existing eleven-tool MCP contract is unchanged.

## Validation

Backend coverage includes exact-offer parsing, variant/currency/expiry rejection, stale and unavailable stock, source-isolated failure, redirect restrictions, owner-only refresh, private profile storage, generic-record injection rejection and identity-bound fitment evidence. Browser checks cover the short default view, progressive disclosure, stock filtering, value labels, owner-initiated refresh, confirmation gating and mobile overflow. All test identities and offers are synthetic.
