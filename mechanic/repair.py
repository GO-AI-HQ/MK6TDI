"""Read-only repair planning and owner-entered quote arithmetic.
Public reference links only; no VINs, private prices or OEM manuals bundled.
"""
from datetime import date
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from mechanic.obdeleven import parse_chart

OEM="https://vw-us.erwin-store.com/erwin/showHome.do"
PARTS="https://www.partslink24.com/"
TSB="https://oemdtc.com/tsb/10214486/"
MAINT="https://pics.tdiclub.com/data/516/2013_Jetta_TDI.pdf"
REFERENCES=[
 {"id":"dmf","part":"Dual-mass flywheel","references":["LuK DMF126","4150740090","VW 03L105266DC","Sachs 2295000541"],"fitment":"candidate; verify VIN, gearbox and current supersession","condition":"New OE-quality preferred; warranty and hardware separate","sources":["https://cascadegerman.com/product/flywheel-common-rail-dsg/","https://www.idparts.com/dsg-flywheel-2009-sachs-03l105266dc-2295000541-p-12992.html"]},
 {"id":"dsg","part":"DQ250 fluid and filter service kit","references":[],"fitment":"verify gearbox-specific fluid specification, filter, seals and fill procedure","condition":"New fluid and filter; drain/fill, not power flush","sources":[MAINT,OEM]},
 {"id":"dpf","part":"Diesel particulate filter","references":["1K0254708GX","1K0254706LX (earlier reference)"],"fitment":"candidate; verify VIN, emissions configuration and supersession","condition":"New or warranted compliant remanufactured; confirm substrate integrity","sources":["https://www.europaparts.com/catalytic-converter-1k0254708gx.html","https://kermatdi.com/i-1071-remanufactured-oem-vw-dpf-system-with-downpipe-2-0l-tdi-2009-2014.html"]},
 {"id":"egr","part":"Low-pressure EGR filter (not whole EGR assembly)","references":["1K0253120 family"],"fitment":"candidate; verify exact suffix and required hardware","condition":"New OEM-equivalent as indicated by inspection","sources":["https://www.europaparts.com/egr-filter-1k0253120.html",TSB]},
]
SUPPLIERS=[
 {"name":"RockAuto","parts":["dmf","dsg","dpf","egr"],"url":"https://www.rockauto.com/","note":"Manual catalog and exact-number discovery; no stock or fitment claim"},
 {"name":"Cascade German","parts":["dmf","dpf"],"url":"https://cascadegerman.com/product/flywheel-common-rail-dsg/"},
 {"name":"IDParts","parts":["dmf","egr"],"url":"https://www.idparts.com/dsg-flywheel-2009-sachs-03l105266dc-2295000541-p-12992.html"},
 {"name":"Europa Parts","parts":["dpf","egr"],"url":"https://www.europaparts.com/catalytic-converter-1k0254708gx.html"},
 {"name":"KermaTDI","parts":["dpf","egr"],"url":"https://kermatdi.com/i-1071-remanufactured-oem-vw-dpf-system-with-downpipe-2-0l-tdi-2009-2014.html"},
 {"name":"Hans Auto Parts","parts":[],"url":"https://www.hansautoparts.com/Contact.aspx","note":"Inquiry only; relevant inventory not established"},
]
SCOPES={"dmf":"Flywheel only","dmf_dsg":"Flywheel + DSG service","inspection":"Mechanical/emissions inspection only","dpf_egr":"DPF + low-pressure EGR filter","combined":"Flywheel + DSG service + DPF/EGR replacement"}
class RepairQuote(BaseModel):
    model_config=ConfigDict(extra="forbid")
    date: date
    supplier: str=Field(min_length=1,max_length=100)
    scope: Literal["dmf","dmf_dsg","inspection","dpf_egr","combined"]
    source: str=Field(min_length=1,max_length=300)
    part_numbers: str=Field(default="",max_length=300)
    fitment: Literal["unverified","supplier-confirmed","shop-confirmed"]="unverified"
    condition: Literal["new","remanufactured","mixed","not applicable","unknown"]="unknown"
    warranty: str=Field(default="",max_length=300)
    availability: Literal["unknown","in stock","backorder","quote only"]="unknown"
    # Integer cents avoid ambiguous currency/rounding. Taxes and fees are explicit.
    parts_cents: int=Field(ge=0,le=100000000)
    labor_cents: int=Field(ge=0,le=100000000)
    shipping_cents: int=Field(ge=0,le=100000000)
    fees_cents: int=Field(ge=0,le=100000000)
    tax_cents: int=Field(ge=0,le=100000000)
    core_deposit_cents: int=Field(ge=0,le=100000000)
    potential_core_refund_cents: int=Field(ge=0,le=100000000)
    standalone_labor_cents: int|None=Field(default=None,ge=0,le=100000000)
    overlap_confirmed_by_shop: bool=False
    notes: str=Field(default="",max_length=1000)

    @model_validator(mode="after")
    def check(self):
        if sum(getattr(self,k) for k in ("parts_cents","labor_cents","shipping_cents","fees_cents","tax_cents","core_deposit_cents"))>100000000:
            raise ValueError("Quote total exceeds supported limit")
        if self.potential_core_refund_cents>self.core_deposit_cents:
            raise ValueError("Potential core refund cannot exceed deposit")
        if self.standalone_labor_cents is not None and self.standalone_labor_cents<self.labor_cents:
            raise ValueError("Standalone labor cannot be below combined labor")
        if self.overlap_confirmed_by_shop and self.standalone_labor_cents is None:
            raise ValueError("Confirmed overlap requires standalone labor for comparison")
        return self

def quote_totals(q):
    cash=sum(getattr(q,k) for k in ("parts_cents","labor_cents","shipping_cents","fees_cents","tax_cents","core_deposit_cents"))
    saving=None if q.standalone_labor_cents is None else q.standalone_labor_cents-q.labor_cents
    return {"cash_due_cents":cash,"net_if_full_stated_refund_cents":cash-q.potential_core_refund_cents,
            "potential_overlap_saving_cents":saving,
            "overlap_status":"shop-confirmed input" if q.overlap_confirmed_by_shop else "unconfirmed scenario",
            "caution":"Owner-entered quote, not a live price. Refund conditional; confirm taxes, all scope items and warranty."}

def quote_groups(records):
    groups={}
    legacy=[]
    for r in records:
        if r.get("kind")!="quote" or r.get("confidence")=="invalid":
            continue
        if r.get("repair_quote"):
            try:
                q=RepairQuote.model_validate(r["repair_quote"])
            except ValueError:
                continue
            groups.setdefault(q.scope,[]).append({"record_id":str(r["id"]),**q.model_dump(mode="json"),**quote_totals(q)})
        else:
            legacy.append({"record_id":str(r["id"]),"title":r["title"],"date":r["date"],"cost":r.get("cost"),"confidence":r.get("confidence"),"notes":r.get("notes","")})
    return {"by_scope":{k:sorted(v,key=lambda x:(x["cash_due_cents"],x["record_id"])) for k,v in groups.items()},
            "historical_unitemized":legacy,"scope_labels":SCOPES,"caution":"Compare like-for-like scope only; low price does not confirm fitment, availability, warranty or complete coverage."}

def plan(diagnostic):
    groups={g["component"]:g for g in diagnostic.get("components",[])}
    controllers=diagnostic.get("controller_identities",{})
    engine=controllers.get("01",{})
    gearbox=controllers.get("02",{})
    cjaa=engine.get("confidence")=="confirmed" and engine.get("software_number","").upper().startswith("03L997030")
    dq250=gearbox.get("confidence")=="confirmed" and gearbox.get("hardware_number","").upper().startswith("02E")
    specs=[
      ("ABS / electrical communication","Brake/ESC and power-supply inspection","Inspect present warning status, power, grounds and communication; check cold tire pressures.","Document current faults, physical braking inspection and technician assessment.",[],[]),
      ("Dual-mass flywheel","Localize flywheel/drivetrain noise","Inspect DMF before replacement. If confirmed, quote gearbox removal, required fasteners and seals; inspect mounts and leaks.","Technician confirms abnormal noise resolved; check start/stop and idle.",["dmf"],[OEM]),
      ("DPF / EGR","Inspect DPF integrity and low-pressure EGR filter","Check G450/hoses, downstream soot and applicability of VW bulletin 2034898/23; replace DPF and EGR filter together if bulletin criteria are met. Do not infer blockage from ash estimate alone.","Document substrate/soot findings, fault recurrence and comparable pressure/airflow readings.",["dpf","egr"],[TSB,OEM]),
      ("Boost / torque delivery","Inspect boost control if symptoms remain","Review actuator, vacuum and charge-air system after mechanical clearance; no speculative turbo replacement.","Compare requested/actual boost and actuator tracking under matching supervised conditions.",[],[OEM]),
      ("DSG transmission","Verify service history and gearbox condition","If due, combine correct fluid/filter drain-fill with DMF job. Confirm 40,000-mile schedule and fluid spec; do not power flush or assume clutch failure.","Document service, correct fluid level and technician-authorized operation.",["dsg"],[MAINT,OEM]),
      ("Fuel injection","Review recorded fuel-system evidence","No injector or pump replacement based solely on descriptive tracking metrics.","Compare rail pressure and warm-idle correction data if further testing indicated.",[],[OEM]),
    ]
    tasks=[]
    for component,title,inspection,validation,parts,refs in specs:
        g=groups.get(component)
        if not g or not g.get("evidence"):
            continue
        ids=list(dict.fromkeys(str(e["record_id"]) for e in g["evidence"] if e.get("record_id")))
        tasks.append({"component":component,"priority":g["priority"],"title":title,"inspection":inspection,"validation":validation,
                      "evidence_ids":ids,"part_candidates":parts if cjaa and dq250 else [],"references":refs,
                      "authorization":"inspection/quote only; owner approval and technician confirmation required"})
    tasks.sort(key=lambda t:t["priority"])
    return {"title":"MECHANIC — proposed workshop work order","tasks":tasks,"catalog_applicability":"controller-supported candidate" if cjaa and dq250 else "unverified controller applicability",
            "parts":REFERENCES if cjaa and dq250 else [],
            "suppliers":[{**s,"availability_status":"not verified","price_status":"quote required"} for s in SUPPLIERS] if cjaa and dq250 else [],
            "labor_overlap":{"operations":["Gearbox removal/subframe access if required","DPF access if required","DSG fluid/filter service"],"status":"shop confirmation required","caution":"Do not assume subframe removal is identical or labor is fully shared. Obtain separate and combined quotes including fasteners and alignment."},
            "factory_resources":[OEM,PARTS],"caution":"Inspection and planning only. No roadworthiness decision, confirmed fitment, purchase or repair authorization. Do not drive with unresolved significant clatter/braking concerns."}

def compare_recordings(before,after):
    if before["id"]==after["id"] or before["date"]>after["date"]:
        raise ValueError("Select distinct recordings in chronological order")
    if not before.get("condition","").strip() or before["condition"].strip()!=after.get("condition","").strip():
        raise ValueError("Matching explicit operating-condition descriptions required")
    if before.get("confidence")=="invalid" or after.get("confidence")=="invalid":
        raise ValueError("Invalid recordings cannot be compared")
    a,b=parse_chart(before["notes"]),parse_chart(after["notes"])
    if not a["profile"]["profile_candidate"] or a["profile"]["profile_candidate"]!=b["profile"]["profile_candidate"]:
        raise ValueError("Matching candidate controller profiles required")
    common=[]
    for label,stats in a["channels"].items():
        other=b["channels"].get(label)
        if other and stats["numeric_samples"] and other["numeric_samples"]:
            common.append({"raw_label":label,"before_mean":stats["mean"],"after_mean":other["mean"],"delta":other["mean"]-stats["mean"],
                           "before_samples":stats["numeric_samples"],"after_samples":other["numeric_samples"]})
    return {"before_id":str(before["id"]),"after_id":str(after["id"]),"condition_claim":before["condition"],"channels":common,
            "caution":"Owner-entered condition match and same export labels do not prove matched loads or units. Descriptive differences only; no repair success or safety determination."}
