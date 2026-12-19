"""A bounded mechanic-ready request built from the existing evidence and offers."""
from datetime import datetime
from html import escape
import re
from zoneinfo import ZoneInfo
from mechanic import costing, maintenance, procurement, repair, scans


def clean(value,limit=350):
    text=re.sub(r"[\x00-\x1f\x7f]"," ",str(value or ""))
    # A portable workshop brief excludes full VINs even inside free-text notes.
    return re.sub(r"\b[A-HJ-NPR-Z0-9]{17}\b","[VIN withheld]",text,flags=re.I)[:limit]


def redact(value):
    if isinstance(value,str):return re.sub(r"\b[A-HJ-NPR-Z0-9]{17}\b","[VIN withheld]",value,flags=re.I)
    if isinstance(value,list):return [redact(v) for v in value]
    if isinstance(value,dict):return {k:redact(v) for k,v in value.items()}
    return value


def build(rows,profile,diagnostic):
    work=repair.plan(diagnostic)
    lookup={g["component"]:g for g in diagnostic.get("components",[])}
    ordered=sorted(work["tasks"],key=lambda t:max((e.get("date","") for e in lookup[t["component"]]["evidence"]),default=""),reverse=True)
    ordered.sort(key=lambda t:t["priority"])
    priorities=[]
    for task in ordered[:3]:
        group=lookup[task["component"]]
        dated=[e.get("date") for e in group["evidence"] if e.get("date")]
        priorities.append({"component":task["component"],"priority":task["priority"],"working_assessment":clean(group["assessment"]),
            "diagnosis_status":"Inspection needed; failed component not confirmed",
            "evidence_count":len(group["evidence"]),"latest_evidence_date":max(dated) if dated else None,
            "evidence_ids":task["evidence_ids"],"request":clean(task["inspection"]),"verify_after_repair":clean(task["validation"])})
    families=list(dict.fromkeys(f for t in work["tasks"] for f in t["part_candidates"]))[:4]
    parts=[]
    for family in families:
        catalog=procurement.catalog(rows,profile,diagnostic,family)
        offers=catalog["offers"]
        preferred=catalog["recommendation"]["source_id"]
        ordered=sorted(offers,key=lambda o:(o["source_id"]!=preferred if preferred else False,
            not o["live"],o["tier"]!="oe",o.get("item_price_cents") or float("inf")))[:2]
        candidates=[{k:o.get(k) for k in ("source_id","supplier","brand","part_number","tier","url","image_url","condition","retrieved_at","fitment")}|
            {"item_price_cents":o.get("item_price_cents") if o["live"] else None,"price_status":"current item price" if o["live"] else "refresh required",
             "availability":o.get("availability") if o["live"] else "not current","supplier_fitment_recorded":bool(o.get("fitment_evidence"))} for o in ordered]
        comparison=costing.compare(rows,profile,family)
        quotes=[{k:q.get(k) for k in ("supplier","shop","scope","quantity","condition","cash_due_cents","missing_components","review_gates","observed_on","reference")}
                for q in comparison["quotes"] if q["current"] and q["current_vehicle"] and q["current_destination"] and not q["superseded"]][:2]
        parts.append({"family":family,"label":catalog["category"]["label"],"candidates":candidates,"current_quotes":quotes,
            "value_note":catalog["recommendation"]["reason"],"before_buying":catalog["recommendation"]["next_step"],"purchase_ready":False})
    care=maintenance.roadmap(rows,profile,diagnostic)
    history=[{"title":clean(r["title"],120),"note":clean(r.get("notes"),180),"status":"Previously reported; completion date/mileage unverified"}
             for r in care.get("unclassified_history",[])][:6]
    owner_reports=[r for r in rows if r.get("kind")=="scan" and r.get("confidence")!="invalid" and r.get("condition")=="Owner-reported symptoms"]
    owner=max(owner_reports,key=lambda r:(r["date"],r["id"])) if owner_reports else None
    return redact({"schema_version":1,"generated_at":datetime.now(ZoneInfo("America/New_York")).isoformat(),
        "vehicle":{k:profile.get(k) for k in ("year","make","model","engine_code","transmission","current_mileage","catalog_supported")},
        "scan":scans.summary(rows,profile),"priorities":priorities,"parts":parts,"reported_history":history,
        "owner_report":{"date":owner["date"],"notes":clean(owner["notes"]),"record_id":str(owner["id"])} if owner else None,
        "evidence_summary":{"records":diagnostic["record_count"],"charts":diagnostic["chart_count"],"samples":diagnostic["numeric_recording_samples"]},
        "request":"Please diagnose the priorities below before replacing parts. Quote inspection separately, then itemize confirmed repairs, required hardware/fluids, labor, tax and warranty. Confirm exact VIN fitment and credit any genuinely shared labor. Obtain owner approval before work.",
        "goal":"Preserve this paid-off car with cost-effective, durable repairs; plan for another {:,} miles without promising that service life.".format(profile["additional_miles_goal"]),
        "next_evidence":"Import a full OBDeleven scan and preserve freeze-frame/status information. Mechanical noise still needs a hands-on inspection.",
        "limits":"Working assessments from recorded evidence, not confirmed component failures. Item prices exclude delivery and installation unless a current itemized quote says otherwise. Missing databases do not block this workflow."})


def money(value):
    return "Unknown" if value is None else "${:,.2f}".format(value/100)


def text(data):
    vehicle=data["vehicle"]
    lines=["MECHANIC — workshop request"," ".join(str(vehicle.get(k) or "") for k in ("year","make","model","engine_code","transmission")),
        "Recorded mileage: "+str(vehicle.get("current_mileage") or "unknown"),"Prepared: "+data["generated_at"],"",data["request"],"",
        "SCAN: "+data["scan"]["status"]+(" · "+data["scan"]["captured_on"] if data["scan"]["captured_on"] else "")]
    lines.append("Reported codes: "+(", ".join(c["code"] for c in data["scan"]["codes"]) or "No supported codes extracted / report needed"))
    if data["owner_report"]:lines += ["Owner report ("+data["owner_report"]["date"]+"): "+data["owner_report"]["notes"]]
    for i,p in enumerate(data["priorities"],1):
        lines += ["",str(i)+". "+p["component"]+" — "+p["diagnosis_status"],p["working_assessment"],"Please: "+p["request"],
                  "Evidence: "+str(p["evidence_count"])+" observations; latest "+str(p["latest_evidence_date"])+"; records "+", ".join(p["evidence_ids"])]
    for part in data["parts"]:
        lines += ["","PART CANDIDATES: "+part["label"],part["before_buying"]]
        for o in part["candidates"]:
            lines += [clean(o["brand"])+" "+clean(o["part_number"])+" · "+clean(o["supplier"])+" · "+money(o["item_price_cents"])+" item only · "+o["price_status"],
                      "Fitment: "+o["fitment"]+"; checked "+str(o["retrieved_at"]),o["url"]]
        if not part["current_quotes"]:lines.append("Delivered / installed total: unknown; itemized quote required.")
        for q in part["current_quotes"]:
            lines += ["Quote: "+clean(q["supplier"])+" / "+clean(q["shop"])+" · "+q["scope"]+" · quantity "+str(q["quantity"])+" · "+q["condition"]+" · "+money(q["cash_due_cents"]),
                      "Missing / checks: "+"; ".join(q["missing_components"]+q["review_gates"])]
    if data["reported_history"]:
        lines += ["","CHECK PRIOR WORK BEFORE REPEATING IT"]
        lines += [h["title"]+": "+h["note"]+" ("+h["status"]+")" for h in data["reported_history"]]
    lines += ["",data["goal"],data["limits"]]
    return re.sub(r"\b[A-HJ-NPR-Z0-9]{17}\b","[VIN withheld]","\n".join(lines),flags=re.I)


def html(data):
    return '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MECHANIC workshop request</title><style>body{max-width:850px;margin:36px auto;padding:0 20px;font:14px/1.5 system-ui;color:#192c2a;background:#fff}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}@media print{body{margin:0;font-size:10pt}@page{margin:16mm}}</style><body><pre>'+escape(text(data))+'</pre></body></html>'
