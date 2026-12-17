"""Conservative, traceable correlation of stored observations. No vehicle commands."""
from mechanic.obdeleven import parse_chart
from mechanic.core import FAULTS
from collections import defaultdict

def correlate(records):
    # Historical evidence is not current ECU status. Invalid records are excluded.
    usable=[r for r in records if r.get("confidence")!="invalid"]
    charts=sorted([r for r in usable if r["kind"]=="chart"],key=lambda r:(r["date"],r["id"]),reverse=True)
    latest={}
    errors=[]
    sample_count=0
    for r in charts:
        try:
            s=parse_chart(r["notes"])
        except ValueError:
            errors.append(str(r["id"]))
            continue
        sample_count+=s["samples"]
        profile=s["profile"]["profile_candidate"]
        if profile and profile not in latest:
            latest[profile]=(r,s)
    faults=defaultdict(list)
    for r in usable:
        if r["kind"]=="fault" and r.get("code"):
            faults[r["code"].upper()].append(r)
    def ref(r):
        return {"record_id":str(r["id"]),"date":r["date"],"title":r["title"],"confidence":r.get("confidence","unverified")}
    def dtc(code):
        return [{"type":"historical fault record","code":code,**ref(r)} for r in faults.get(code,[])]
    def signals(profile,keys):
        if profile not in latest:
            return []
        r,s=latest[profile]
        out=[]
        for m in s["profile"]["channels"]:
            mapping=m["mapping"]
            if mapping and mapping["id"] in keys:
                st=s["channels"][m["raw_label"]]
                out.append({"type":"chart channel",**ref(r),"parameter":mapping["id"],"raw_label":m["raw_label"],
                            "unit":mapping["expected_unit"],"unit_status":mapping["unit_status"],"condition":r.get("condition",""),
                            "samples":s["samples"],"numeric_samples":st["numeric_samples"],"min":st["min"],"mean":st["mean"],"max":st["max"]})
        return out
    def paired(profile,name):
        if profile not in latest:
            return []
        r,s=latest[profile]
        v=s["profile"]["paired_comparisons"].get(name)
        return [{"type":"paired comparison",**ref(r),"parameter":name,**v}] if v else []
    groups=[]
    def add(component,priority,status,evidence,assessment,checks,references=()):
        groups.append({"component":component,"priority":priority,"status":status,"evidence":evidence,
                       "assessment":assessment,"next_checks":checks,"references":list(references)})
    electrical=dtc("01314")+dtc("P068A")
    add("ABS / electrical communication","P0" if electrical else "P2",
        "historical faults recorded" if electrical else "insufficient evidence",electrical,
        "Recorded codes may be historical or intermittent; they do not establish current ABS status.",
        ["Professional braking-system inspection before driving if communication concerns remain; tow if braking is abnormal or a red warning is present.",
         "Confirm static/intermittent status, freeze frames, battery, grounds and power supply."],
        [FAULTS[c]["source"] for c in ("01314","P068A")])
    # Free-text symptom matches are leads only, not extracted proof of component failure.
    symptom_records=[r for r in usable if r["kind"]=="scan" and any(w in r.get("notes","").lower() for w in ("clatter","clanking","dual-mass flywheel","dmf"))]
    symptom_evidence=[{"type":"historical narrative; verify with owner",**ref(r)} for r in symptom_records[:10]]
    add("Dual-mass flywheel","P0" if symptom_evidence else "P2",
        "mechanical inspection indicated" if symptom_evidence else "insufficient evidence",symptom_evidence,
        "Narrative references to flywheel or clattering warrant review; telemetry cannot confirm a failed flywheel.",
        ["Have a technician localize noise and inspect DMF/drivetrain. Avoid load testing while significant clattering persists."])
    dpf=signals("cjaa",{"dpf_pressure","dpf_pressure_offset","dpf_ash_volume","soot_calculated","soot_measured","engine_rpm","coolant_temperature"})
    dpf_faults=dtc("P2002")+dtc("P0401")
    quotes=[{"type":"reported quote",**ref(r),"cost":r.get("cost")} for r in usable if r["kind"]=="quote" and "dpf" in (r["title"]+" "+r["notes"]).lower()][:10]
    add("DPF / EGR","P1" if dpf_faults or dpf else "P2",
        "investigation indicated" if dpf_faults else "telemetry only" if dpf else "insufficient evidence",dpf_faults+dpf+paired("cjaa","egr_airflow")+quotes,
        "Pressure, ash estimates and historical fault records are complementary evidence. Ash volume is not a physical measurement of clogging. Low-flow readings cannot establish high-load restriction or filter integrity.",
        ["Verify exact DTCs/subtypes and applicable VW service bulletin, including 2034898 if applicable.",
         "Inspect filter substrate/soot downstream, pressure sensor and hoses, and EGR filter before approving cleaning or replacement."],
        [FAULTS[c]["source"] for c in ("P2002","P0401")])
    boost=signals("cjaa",{"boost_actual","boost_requested","engine_rpm","driver_torque_request","engine_torque_actual"})+paired("cjaa","boost")
    add("Boost / torque delivery","P1" if boost else "P2","limited-condition evidence" if boost else "insufficient evidence",boost,
        "Paired pressure errors describe recorded conditions only. Driver torque request and actual torque are different quantities. No high-load boost or torque-limit verdict is inferred.",
        ["After mechanical clearance, obtain professionally supervised load data with verified units and requested/actual values."])
    inject=[{"type":"historical narrative; verify original fields",**ref(r)} for r in usable if r["kind"]=="scan" and ("injection corrections" in r.get("notes","").lower() or "injector baseline" in r["title"].lower())][:10]
    add("Fuel injection","P2","historical idle observations" if inject else "insufficient evidence",inject,
        "Idle correction observations are not a complete fuel-system test.",
        ["Verify controller field mapping, fuel pressure and injector balance if indicated by technician."])
    trans=signals("dq250",{"dsg_input_rpm","dsg_shaft_1_rpm","dsg_shaft_2_rpm","dsg_output_rpm","dsg_current_gear","dsg_requested_gear","dsg_fluid_temperature","dsg_k1_pressure","dsg_k2_pressure"})
    add("DSG transmission","P1" if symptom_evidence or trans else "P2","recording available; interpretation limited" if trans else "dynamic recording unavailable",trans,
        "Controller identity and units require confirmation. Shaft-speed differences alone do not establish clutch slip, wear or mechatronic failure.",
        ["Confirm transmission controller part/software number. Have technician evaluate mechanical noise, adaptation values and hydraulic pressure; defer road tests pending safety inspection."])
    groups.sort(key=lambda g:g["priority"])
    return {"record_count":len(records),"chart_count":len(charts),"numeric_recording_samples":sample_count,
            "invalid_chart_ids":errors,"latest_profile_charts":{k:ref(r) for k,(r,s) in latest.items()},
            "components":groups,"disclaimer":"Rule-based triage from stored evidence, not a diagnosis, manufacturer threshold, or roadworthiness determination. P0 = safety/mechanical inspection; P1 = targeted investigation; P2 = further evidence."}
