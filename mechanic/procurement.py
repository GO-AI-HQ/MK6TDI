"""Source-attributed live offers for the supported CJAA / DQ250 application.

Only reviewed product URLs are fetched. Prices come from a matching Product's
USD Offer, never search snippets, related products, a quality label or a range.
"""
import asyncio
import json
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from urllib.parse import urlsplit, urljoin
import httpx
from mechanic import repair
from mechanic.vehicle import fitment_confirmed

MAX_HTML = 2000000
TTL_SECONDS = 900
TIERS = [
    {"id": "economy", "label": "Economy", "description": "Lower-cost aftermarket options, when application and quality evidence are sufficient."},
    {"id": "oe", "label": "OE supplier", "description": "Original-equipment supplier options; the default value comparison for a long service life."},
    {"id": "genuine", "label": "Genuine", "description": "Vehicle-manufacturer branded options. A higher price does not prove longer life."},
]
FAMILIES = {
    "dmf": {"label": "DSG dual-mass flywheel", "component": "Dual-mass flywheel", "oe": ["03L105266DC"], "scope": "One new DSG dual-mass flywheel; bolts and labor separate", "next": "Confirm the source of drivetrain noise before authorizing replacement."},
    "dpf": {"label": "DPF assembly", "component": "DPF / EGR", "oe": ["1K0254708GX"], "scope": "DPF/downpipe assembly; compare condition, core and emissions approval", "next": "Confirm filter integrity and emissions configuration before buying a DPF."},
    "egr": {"label": "Low-pressure EGR filter", "component": "DPF / EGR", "oe": ["1K0253120"], "scope": "Low-pressure EGR filter; not the complete EGR valve/cooler assembly", "next": "Confirm the exact filter suffix and whether replacement is indicated with the DPF inspection."},
    "dsg": {"label": "DSG service", "component": "DSG transmission", "oe": [], "scope": "DQ250 fluid, filter, seals and required quantity must match", "next": "Verify the last DSG service mileage and the gearbox-specific fluid specification."},
}


def source(ident, supplier, family, part, brand, tier, url, aliases=(), condition="new"):
    return {"id": ident, "supplier": supplier, "family": family, "part_number": part,
            "brand": brand, "tier": tier, "url": url, "aliases": [part, *aliases],
            "condition": condition, "image_hosts": [urlsplit(url).hostname, "cdn.shopify.com", "assets.fcpeuro.com"],
            "application": {"year": 2013, "make": "Volkswagen", "model": "Jetta", "engine_code": "CJAA", "transmission": "DQ250"}}


# Reviewed merchant application pages; these are candidate cross-references,
# not manufacturer VIN confirmations. No private vehicle identity is bundled.
SOURCES = [
    source("cascade-luk", "Cascade German", "dmf", "DMF126", "LuK", "oe", "https://cascadegerman.com/product/flywheel-common-rail-dsg/", ("03L105266DC", "4150740090")),
    source("idparts-sachs", "IDParts", "dmf", "2295000541", "Sachs", "oe", "https://www.idparts.com/dsg-flywheel-2009-sachs-03l105266dc-2295000541-p-12992.html", ("03L105266DC",)),
    source("fcp-luk", "FCP Euro", "dmf", "03L105266DC", "LuK", "oe", "https://www.fcpeuro.com/products/audi-vw-dual-mass-flywheel-luk-03l105266dc", ("DMF126", "LUK-03L105266DC")),
    source("fcp-genuine", "FCP Euro", "dmf", "03L105266DC", "Genuine Volkswagen", "genuine", "https://www.fcpeuro.com/products/vw-flywheel-genuine-vw-03l105266dc", ("VAG-03L105266DC",)),
    source("teamvehicle-luk", "Team Vehicle", "dmf", "DMF126", "LuK", "oe", "https://teamvehicle.com/products/luk-dmf126"),
    source("europa-dpf", "Europa Parts", "dpf", "1K0254708GX", "Genuine Volkswagen", "genuine", "https://www.europaparts.com/catalytic-converter-1k0254708gx.html", condition="remanufactured"),
    source("europa-egr", "Europa Parts", "egr", "1K0253120", "Genuine Volkswagen", "genuine", "https://www.europaparts.com/egr-filter-1k0253120.html"),
]


class Document(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.blocks, self.image, self.buffer, self.active = [], None, [], False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self.active, self.buffer = True, []
        if tag == "meta" and a.get("property") == "og:image":
            self.image = a.get("content")

    def handle_data(self, data):
        if self.active:
            self.buffer.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.active:
            self.blocks.append("".join(self.buffer))
            self.active = False


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def has_type(value, name):
    types = value.get("@type", [])
    return name in (types if isinstance(types, list) else [types])


def cents(value):
    if isinstance(value, bool) or value is None:
        return None
    # Reject placeholders, currency ambiguity, quality tiers and 'from' prices.
    text = str(value).strip()
    if not re.fullmatch(r"\d{1,7}(?:\.\d{1,2})?", text):
        return None
    try:
        amount = Decimal(text)
        return int(amount * 100) if 0 < amount <= 1000000 else None
    except InvalidOperation:
        return None


def has_identifier(value, identifiers):
    text = str(value).upper()
    for ident in identifiers:
        compact = re.sub(r"[^A-Z0-9]", "", ident.upper())
        pattern = r"(?<![A-Z0-9])" + r"[\s-]*".join(map(re.escape, compact)) + r"(?![A-Z0-9])"
        if re.search(pattern, text):
            return True
    return False


def safe_image(value, item):
    if isinstance(value, list):
        value = value[0] if value else None
    if isinstance(value, dict):
        value = value.get("url") or value.get("contentUrl")
    if not isinstance(value, str) or len(value) > 2000:
        return None
    try:
        p = urlsplit(value)
        if p.scheme == "https" and p.hostname in item["image_hosts"] and not p.username and not p.password and p.port in (None, 443):
            return value
    except ValueError:
        pass
    return None


def base_offer(item):
    return {"source_id": item["id"], "supplier": item["supplier"], "family": item["family"],
            "part_number": item["part_number"], "brand": item["brand"], "tier": item["tier"],
            "condition": item["condition"], "url": item["url"], "image_url": None,
            "item_price_cents": None, "currency": None, "shipping_cents": None,
            "tax_cents": None, "core_cents": None, "delivered_total_cents": None,
            "availability": "unknown", "warranty": "Confirm supplier terms",
            "price_status": "not refreshed", "retrieved_at": None, "price_valid_until": None,
            "fitment": "application candidate; VIN confirmation needed", "fitment_evidence": None,
            "scope": FAMILIES[item["family"]]["scope"], "tier_basis": "Reviewed product brand and supplier application page; not a durability score"}


def parse_offer(html, item, now=None):
    now = now or datetime.now(timezone.utc)
    result = base_offer(item)
    result.update(price_status="price not published in a supported format", retrieved_at=now.isoformat())
    doc = Document()
    doc.feed(html)
    products = []
    for block in doc.blocks:
        try:
            products.extend(v for v in walk(json.loads(block)) if has_type(v, "Product"))
        except (ValueError, TypeError, RecursionError):
            continue
    for product in products:
        # A description can mention related/superseded parts. Prefer the actual
        # manufacturer's ID, then SKU, and only then an explicit product title.
        identity_text = product.get("mpn") or product.get("sku") or product.get("productID") or product.get("name", "")
        if not has_identifier(identity_text, item["aliases"]):
            continue
        # A related product with the same reference must not lend its offer to this page.
        link = product.get("url") or product.get("@id")
        if isinstance(link, str) and link.startswith("https://") and urlsplit(link).path.rstrip("/") != urlsplit(item["url"]).path.rstrip("/"):
            continue
        brand = product.get("brand")
        live_brand = brand.get("name", "") if isinstance(brand, dict) else brand
        allowed_brands = {re.sub(r"[^a-z0-9]", "", item["brand"].lower())}
        if item["brand"] == "LuK":
            allowed_brands.add("lukautomotivesystems")
        if item["tier"] == "genuine":
            allowed_brands.update(("genuineoem", "genuinevw", "genuineaudivw", "volkswagen", "vag"))
        if live_brand and re.sub(r"[^a-z0-9]", "", str(live_brand).lower()) not in allowed_brands:
            result["price_status"] = "product brand changed; review required"
            continue
        if item["family"] == "dmf" and re.search(r"manual transmission|single.mass|solid.flywheel", str(product.get("name", "")), re.I):
            result["price_status"] = "application changed; review required"
            continue
        result["image_url"] = safe_image(product.get("image") or doc.image, item)
        offers = product.get("offers", [])
        if isinstance(offers, dict):
            offers = [offers]
        valid = []
        for offer in offers if isinstance(offers, list) else []:
            if not isinstance(offer, dict) or not has_type(offer, "Offer"):
                continue
            offer_id = offer.get("mpn") or offer.get("sku")
            if offer_id and not has_identifier(offer_id, item["aliases"]):
                continue
            price, currency = offer.get("price"), offer.get("priceCurrency")
            if price is None:
                specs = offer.get("priceSpecification", [])
                if isinstance(specs, dict):
                    specs = [specs]
                specs = [s for s in specs if isinstance(s, dict) and not s.get("priceType")]
                if len(specs) == 1:
                    price, currency = specs[0].get("price"), specs[0].get("priceCurrency")
            amount = cents(price)
            if currency != "USD" or amount is None:
                continue
            expires = offer.get("priceValidUntil")
            if expires:
                try:
                    if datetime.fromisoformat(str(expires)[:10]).date() < now.date():
                        continue
                except ValueError:
                    continue
            valid.append((amount, offer))
        if len({amount for amount, _ in valid}) != 1:
            result["price_status"] = "multiple variant prices need confirmation" if valid else "no current exact USD offer"
            continue
        amount, offer = valid[0]
        availability = str(offer.get("availability", "")).rsplit("/", 1)[-1]
        result.update(item_price_cents=amount, currency="USD", price_status="live supplier offer",
                      price_valid_until=offer.get("priceValidUntil"),
                      availability={"InStock": "in stock", "OutOfStock": "out of stock", "BackOrder": "backorder", "PreOrder": "preorder", "Discontinued": "discontinued"}.get(availability, "unknown"))
        return result
    return result


async def fetch_html(item):
    url = item["url"]
    allowed = {urlsplit(url).hostname}
    async with httpx.AsyncClient(timeout=12, follow_redirects=False, trust_env=False,
                                 headers={"User-Agent": "MECHANIC/0.6 catalog comparison"}) as client:
        for _ in range(3):
            async with client.stream("GET", url) as response:
                if response.is_redirect:
                    target = urljoin(url, response.headers.get("location", ""))
                    p = urlsplit(target)
                    if p.scheme != "https" or p.hostname not in allowed or p.username or p.password or p.port not in (None, 443):
                        raise ValueError("Unsupported supplier redirect")
                    url = target
                    continue
                response.raise_for_status()
                if "text/html" not in response.headers.get("content-type", "").lower():
                    raise ValueError("Unsupported catalog content type")
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    data.extend(chunk)
                    if len(data) > MAX_HTML:
                        raise ValueError("Catalog document exceeds supported size")
                return data.decode("utf-8", errors="replace")
    raise ValueError("Too many supplier redirects")


async def refresh(family):
    if family not in FAMILIES:
        raise ValueError("Choose a supported repair category")
    async def read(item):
        try:
            async with asyncio.timeout(16):
                return parse_offer(await fetch_html(item), item)
        except Exception:
            # Never show provider response bodies, credential data or guessed prices.
            result = base_offer(item)
            result.update(price_status="supplier unavailable; check seller", retrieved_at=datetime.now(timezone.utc).isoformat())
            return result
    return {"schema_version": 1, "family": family, "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "offers": await asyncio.gather(*(read(s) for s in SOURCES if s["family"] == family))}


def catalog(rows, vehicle, diagnostic, family="dmf", now=None):
    if family not in FAMILIES:
        raise ValueError("Choose a supported repair category")
    now = now or datetime.now(timezone.utc)
    snapshots = []
    for row in rows:
        if row.get("kind") != "catalog" or row.get("confidence") == "invalid":
            continue
        try:
            snapshot = json.loads(row.get("notes", ""))
            if snapshot.get("schema_version") == 1 and snapshot.get("family") == family:
                snapshots.append((row["id"], snapshot))
        except (ValueError, TypeError):
            continue
    snapshot = max(snapshots, key=lambda s: s[0])[1] if snapshots else {}
    offers = []
    if vehicle["catalog_supported"]:
        # Join by a reviewed source ID. Never accept arbitrary URLs from stored snapshots.
        saved = {o.get("source_id"): o for o in snapshot.get("offers", []) if isinstance(o, dict)}
        for item in SOURCES:
            if item["family"] != family:
                continue
            row = saved.get(item["id"], base_offer(item)).copy()
            row.update(source_id=item["id"], supplier=item["supplier"], family=family,
                       part_number=item["part_number"], brand=item["brand"], tier=item["tier"], url=item["url"], condition=item["condition"])
            row["image_url"] = safe_image(row.get("image_url"), item)
            try:
                timestamp = datetime.fromisoformat(row["retrieved_at"])
                stale = not (0 <= (now - timestamp).total_seconds() <= TTL_SECONDS)
            except (ValueError, TypeError, KeyError):
                stale = True
            row["stale"] = stale
            row["live"] = row.get("price_status") == "live supplier offer" and not stale
            evidence = fitment_confirmed(rows, vehicle, item["id"], item["part_number"])
            row["fitment_evidence"] = evidence
            row["fitment"] = "supplier confirmation recorded" if evidence else "application candidate; VIN confirmation needed"
            offers.append(row)
    eligible = [o for o in offers if o["live"] and o.get("item_price_cents") and o["tier"] in ("oe", "genuine")
                and o.get("availability") == "in stock" and o["condition"] == "new"]
    choice = min(eligible, key=lambda o: o["item_price_cents"]) if eligible else None
    recommendation = {"source_id": choice["source_id"] if choice else None,
                      "title": "Best current item-price value" if choice else "Refresh prices before comparing value",
                      "reason": "Lowest current item price among the reviewed new OE-supplier/Genuine options. Shipping, tax, hardware and warranty still affect total cost." if choice else "No fresh, comparable supplier offer is available yet.",
                      "purchase_ready": False,
                      "next_step": FAMILIES[family]["next"]}
    if choice and not choice.get("fitment_evidence"):
        recommendation["reason"] += " Confirm this exact part against the saved VIN before ordering."
    if len(eligible) == 1:
        recommendation["title"] = "Current priced option to verify"
        recommendation["reason"] = "Only one reviewed new OE-quality option currently has a usable in-stock offer. No cross-supplier saving is established yet. Confirm VIN fitment, shipping, tax, hardware and warranty before ordering."
    component = next((c for c in diagnostic.get("components", []) if c["component"] == FAMILIES[family]["component"]), None)
    return {"family": family, "category": FAMILIES[family], "families": [{"id": k, **v} for k, v in FAMILIES.items()],
            "tiers": TIERS, "vehicle": vehicle, "offers": offers, "recommendation": recommendation,
            "refreshed_at": snapshot.get("retrieved_at"), "refresh_after_seconds": TTL_SECONDS,
            "evidence": component, "work_order": repair.plan(diagnostic),
            "quality_policy": "Compare exact application, part scope, condition, supplier provenance and warranty before price. Avoid repeat labor by preferring documented OE-quality parts for critical drivetrain work.",
            "goal": "Plan for another {:,} miles; service life depends on condition, maintenance and repair verification.".format(vehicle["additional_miles_goal"]),
            "excluded_note": "Manual-transmission, gasoline-engine, other-model and unreviewed cross-reference listings are excluded. VIN-specific exceptions remain unverified until supplier confirmation is recorded."}
