"""Per-record descriptive metrics. No OEM thresholds or cross-session joins."""
from statistics import mean, median

def analyze(summary):
    labels=summary["channel_order"]
    rows=summary["series"]
    times=summary["timestamps_ms"]
    by={}
    for x in summary["profile"]["channels"]:
        if x["mapping"]:
            by.setdefault(x["mapping"]["id"],[]).append(labels.index(x["raw_label"]))
    def col(key):
        idx=by.get(key,[])
        return [r[idx[0]] for r in rows] if len(idx)==1 else [None]*len(rows)
    def pairs(a,b):
        return [(x,y) for x,y in zip(col(a),col(b)) if x is not None and y is not None]
    out={}
    for name,a,b,windows,unit in [
        ("fuel_rail","rail_actual","rail_requested",[25,50,100],"bar"),
        ("turbo_actuator","turbo_actuator_actual","turbo_actuator_requested",[2,5,10],"percentage points (provisional)"),
        ("boost","boost_actual","boost_requested",[50,100,200],"mbar"),
        ("egr","egr_actual","egr_requested",[],"expected airflow units unverified")]:
        p=pairs(a,b)
        if p:
            d=[x-y for x,y in p]
            out[name]={"paired_samples":len(d),"mean_signed_error":mean(d),"mean_absolute_error":mean(map(abs,d)),
                       "max_absolute_error":max(map(abs,d)),"unit":unit,"descriptive_windows":[{"within":w,"count":sum(abs(v)<=w for v in d)} for w in windows],
                       "caution":"Descriptive agreement only; no manufacturer pass/fail threshold."}
    # Detect a step using adjacent samples, not a claim of turbo spool time.
    actual,requested=col("boost_actual"),col("boost_requested")
    steps=[]
    for i in range(1,len(rows)):
        if requested[i-1] is None or requested[i] is None or actual[i] is None or times[i]-times[i-1]>1000:
            continue
        if requested[i]-requested[i-1]<500 or requested[i]-actual[i]<300:
            continue
        hit=None
        for j in range(i+1,len(rows)):
            if times[j]-times[i]>5000 or times[j]-times[j-1]>1000 or requested[j] is None or actual[j] is None or requested[j]<requested[i]-200:
                break
            if abs(actual[j]-requested[j])<=100:
                hit=(times[j]-times[i])/1000
                break
        steps.append({"start_seconds":(times[i]-times[0])/1000,"request_step":requested[i]-requested[i-1],"initial_deficit":requested[i]-actual[i],"observed_catchup_seconds":hit})
    if steps:
        out["boost_steps"]={"events":steps[:50],"event_count":len(steps),
            "method":"Adjacent request rise >=500 mbar, initial deficit >=300; first subsequent sample within 100 mbar, within 5 seconds, with no >1s sampling gap or major request drop.",
            "caution":"Heuristic sample agreement, not a spool-time specification; null means no qualifying observation."}
    p=pairs("engine_rpm","dpf_pressure")
    if p:
        bins=[]
        for low,high in [(0,1000),(1000,1500),(1500,2000),(2000,3000),(3000,100000)]:
            values=[v for rpm,v in p if low<=rpm<high]
            if values:
                bins.append({"rpm_from":low,"rpm_below":high,"samples":len(values),"median_pressure":median(values),"max_pressure":max(values)})
        out["dpf_pressure_by_rpm"]={"bins":bins,"unit":"mbar (expected)","caution":"RPM bins do not control for exhaust mass flow, temperature or load; no blockage threshold."}
    inject=[]
    for i in range(1,5):
        vals=[v for v in col("injector_correction_"+str(i)) if v is not None]
        if vals:
            inject.append({"cylinder":i,"samples":len(vals),"mean":mean(vals),"min":min(vals),"max":max(vals)})
    if inject:
        out["injector_corrections"]={"cylinders":inject,"unit":"mg/stroke (expected)","caution":"Recording may include non-idle conditions. No injector wear or replacement inference."}
    g1,g2=col("dsg_gear_raw_1"),col("dsg_gear_raw_current")
    if any(v is not None for v in g1) and any(v is not None for v in g2):
        speed,s1,s2=col("dsg_input_rpm"),col("dsg_shaft_1_rpm"),col("dsg_shaft_2_rpm")
        gears=[]
        for gear in range(1,7):
            diffs=[]
            for i in range(1,len(rows)-1):
                # Both ambiguous gear fields must agree throughout a three-sample window.
                if not all(g1[j]==g2[j]==gear for j in (i-1,i,i+1)):
                    continue
                if max(times[i]-times[i-1],times[i+1]-times[i])>1000:
                    continue
                shaft=(s1 if gear%2 else s2)[i]
                if shaft is not None and speed[i] is not None:
                    diffs.append(abs(speed[i]-shaft))
            if diffs:
                gears.append({"reported_gear":gear,"samples":len(diffs),"mean_absolute_speed_difference":mean(diffs),"within_32_rpm":sum(v<=32 for v in diffs)})
        out["dsg_synchronization"]={"gear_fields_disagree":sum(a!=b for a,b in zip(g1,g2) if a is not None and b is not None),
            "gears":gears,"method":"Candidate odd/even shaft assignment; both raw gear fields agree in adjacent samples, no >1s gap.",
            "caution":"Raw gear meaning and quantization unverified; speed agreement is not clutch slip or wear diagnosis."}
    return out
