"""Optional read-only RockAuto catalog discovery via an operator-approved MCP endpoint.

No default public endpoint, no scraping or automatic requests by MECHANIC.
Only known catalog references are sent, never a VIN, records, or free text.
"""
import asyncio
import json
import os
import hashlib
from datetime import datetime, timezone
from urllib.parse import urlsplit

SOURCE="https://github.com/BrianLeishman/rockauto-mcp"
REVISION="f41c2bf97a527d567beba6545e71ecaf7f935414"
PART_NUMBERS=("DMF126","4150740090","03L105266DC","2295000541","1K0254708GX","1K0254706LX","1K0253120")

def _endpoint():
    url=os.getenv("ROCKAUTO_MCP_URL","")
    try:
        p=urlsplit(url)
        if p.scheme!="https" or not p.hostname or p.username or p.password or p.query or p.fragment:
            return None
    except ValueError:
        return None
    return url

def endpoint_key():
    return hashlib.sha256((_endpoint() or "disabled").encode()).hexdigest()

def status(rows=None):
    configured=bool(_endpoint() and os.getenv("ROCKAUTO_MCP_APPROVED")=="yes")
    out={"supplier":"RockAuto","catalog":"https://www.rockauto.com/",
            "source":SOURCE,"reviewed_revision":REVISION,"status":
            "configured; no stored request receipt" if configured else "manual catalog; automated lookup disabled",
            "part_numbers":list(PART_NUMBERS),
            "price_status":"Exact-number upstream search does not return prices. Verify in catalog; record written quote separately.",
            "caution":"Third-party service, not an official RockAuto API. Operator must verify authorization, terms, endpoint and costs. No automatic purchase or VIN fitment confirmation."}
    out.update(automated_lookup_enabled=configured,last_checked_at=None,last_success_at=None,last_listing_count=None)
    if not configured:
        return out
    if rows is None:
        from mechanic.store import records
        rows=records()
    receipts=[]
    for row in rows:
        if row.get("kind")!="catalog" or row.get("confidence")!="confirmed":continue
        try:
            data=json.loads(row.get("notes",""))
            if data.get("provider")=="RockAuto" and data.get("endpoint_key")==endpoint_key():
                receipts.append((row["id"],data))
        except (ValueError,TypeError):continue
    if receipts:
        receipts.sort(key=lambda entry:entry[0],reverse=True)
        latest=receipts[0][1]
        success=next((data for _,data in receipts if data["result"]["status"] in ("results","no results returned")),None)
        out["last_checked_at"]=latest.get("checked_at") or latest["result"].get("retrieved_at")
        out["status"]="catalog connection verified by stored request" if latest["result"]["status"] in ("results","no results returned") else "latest catalog request unavailable"
        if success:
            out["last_success_at"]=success.get("checked_at") or success["result"].get("retrieved_at")
            out["last_listing_count"]=len(success["result"].get("listings",[]))
    return out

def _catalog_url(value):
    if not isinstance(value,str) or len(value)>2000:
        return None
    try:
        p=urlsplit(value)
        if p.scheme=="https" and p.hostname in ("www.rockauto.com","rockauto.com") and not p.username and not p.password and p.port in (None,443):
            return value
    except ValueError:
        pass
    return None

def normalize_rows(rows):
    if not isinstance(rows,list):
        raise ValueError("Expected catalog listing array")
    clean=[]
    for row in rows[:50]:
        if not isinstance(row,dict):
            continue
        number=row.get("partNumber")
        brand=row.get("manufacturer")
        if not isinstance(number,str) or not number.strip() or not isinstance(brand,str):
            continue
        description=row.get("description")
        clean.append({"manufacturer":brand[:100],"part_number":number[:100],
                      "description":description[:300] if isinstance(description,str) else "",
                      "catalog_url":_catalog_url(row.get("catalogUrl")),
                      "detail_url":_catalog_url(row.get("moreInfoUrl")),
                      "price":None,"currency":None,"availability":"unverified",
                      "fitment":"unverified candidate"})
    return clean

async def _call(url,part):
    import httpx
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    # Explicit TLS client; redirects disabled; endpoint fixed by operator.
    headers={}
    token=os.getenv("ROCKAUTO_MCP_TOKEN","")
    if token:
        headers["Authorization"]="Bearer "+token
    async with httpx.AsyncClient(headers=headers,timeout=15,follow_redirects=False,trust_env=False) as http:
        async with streamable_http_client(url,http_client=http) as (read,write,_):
            async with ClientSession(read,write) as session:
                await session.initialize()
                result=await session.call_tool("search_part_number",{"partNumber":part})
                if result.isError:
                    raise ValueError("Catalog tool reported an error")
                texts=[c.text for c in result.content if c.type=="text"]
                if len(texts)!=1 or len(texts[0])>200000:
                    raise ValueError("Unexpected catalog response")
                # The audited upstream explicitly emits this message for no matches.
                if texts[0]==f'No results found for part number "{part}".':
                    return []
                return json.loads(texts[0])

async def lookup(part):
    if part not in PART_NUMBERS:
        raise ValueError("Choose a listed candidate part number")
    url=_endpoint()
    if not url or os.getenv("ROCKAUTO_MCP_APPROVED")!="yes":
        return {"status":"disabled","part_number":part,"listings":[],
                "caution":"No external request made. Use the manual catalog until an authorized endpoint is configured."}
    try:
        async with asyncio.timeout(20):
            rows=normalize_rows(await _call(url,part))
    except Exception:
        # Do not expose credentials, URLs from exceptions or untrusted tool text.
        return {"status":"unavailable","part_number":part,"listings":[],
                "caution":"Provider request failed or response was unsupported. No retry; use manual catalog."}
    return {"status":"results" if rows else "no results returned","part_number":part,"listings":rows,
            "retrieved_at":datetime.now(timezone.utc).isoformat(),
            "caution":"Catalog discovery only. No price, inventory or VIN fitment established; verify directly before ordering."}
