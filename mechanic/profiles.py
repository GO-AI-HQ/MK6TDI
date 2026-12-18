"""Source-attributed profile definitions. Read-only interpretation of exported channels."""
import re
from statistics import mean

DSG_REF="https://catalog.polo.blue/self-study/ssp-094-diagnosis-of-the-automatic-gearboxes-0am-02e/measured-value-blocks-02e/"
DSG_TEMP_REF="https://wiki.ross-tech.com/wiki/index.php/6-Speed_Direct_Shift_Gearbox_%28DSG/02E%29"
DPF_REF="https://wiki.ross-tech.com/wiki/index.php/18885/P2453/009299"
SOOT_REF="https://wiki.ross-tech.com/wiki/index.php/Diesel_Particle_Filter_Emergency_Regeneration"

def ch(key,system,unit,aliases,block=None,sensor=None,source=None,unit_status="provisional",kind="numeric"):
    return {"id":key,"system":system,"expected_unit":unit,"unit_status":unit_status,
            "aliases":aliases,"candidate_block":block,"component":sensor,"reference":source,"kind":kind}

ENGINE=[
 ch("engine_rpm","engine","rpm",["DPF Temperatures: Engine speed (G28)","Engine speed (G28)"],sensor="G28",unit_status="display corroborated"),
 ch("dpf_pressure_offset","dpf","mbar",["Diesel particle filter: Particle filter offset differential pressure"],sensor="G450",source=DPF_REF,unit_status="display corroborated"),
 ch("dpf_ash_volume","dpf","mL",["Diesel particle filter: Particle filter oil ash volume"],"108.1",source=SOOT_REF,unit_status="display corroborated"),
 ch("dpf_pressure","dpf","mbar",["Diesel particle filter: Particle filter differential pressure"],"100.3","G450",DPF_REF,"display corroborated"),
 ch("egr_actual","egr","mg/stroke",["Exhaust gas recirculation (EGR): Exhaust gas recirculation (actual)"],"003.3"),
 ch("egr_requested","egr","mg/stroke",["Exhaust gas recirculation (EGR): Exhaust gas recirculation (specified)"],"003.2"),
 ch("driver_torque_request","torque","Nm",["Injection quantity limitation I (torque limitation): Torque request (driver)"],"008.2",unit_status="display corroborated"),
 ch("coolant_temperature","engine","°C",["Temperatures: Coolant temperature (G62)"],sensor="G62",unit_status="display corroborated"),
 ch("pedal_sensor_1","torque",None,["Accelerator pedal position sensor: Acceleration pedal position sensor 1 (G79)"],sensor="G79",unit_status="unknown"),
 ch("pedal_sensor_2","torque",None,["Accelerator pedal position sensor: Acceleration pedal position sensor 2 (G185)"],sensor="G185",unit_status="unknown"),
 ch("pedal_operation_status","torque",None,["Accelerator pedal position sensor: Operation status"],unit_status="unknown",kind="status"),
 ch("time_since_regeneration","dpf",None,["Last regeneration: Time elapsed since regeneration"],unit_status="unknown"),
 ch("maf_actual","airflow","mg/stroke",["Charge pressure control: Mass air flow (actual)"],sensor="G70"),
 ch("boost_actual","boost","mbar",["Charge pressure control: Boost pressure (actual)"],"011.3",unit_status="display corroborated"),
 ch("boost_requested","boost","mbar",["Charge pressure control: Boost pressure (specified)"],"011.2",unit_status="display corroborated"),
 ch("engine_torque_actual","torque","Nm",["Fuel consumption: Engine torque (actual)"],unit_status="display corroborated"),
 ch("soot_calculated","dpf","g",["Particle filter: soot mass calculated","Diesel particle filter: Particle filter soot mass calculated"],"108.2 / 241.2",source=SOOT_REF),
 ch("soot_measured","dpf","g",["Particle filter: soot mass measured","Diesel particle filter: Particle filter soot mass measured"],"108.3 / 241.3",source=SOOT_REF),
]
DSG=[
 ch("dsg_input_rpm","dsg","rpm",["Transmission input speed (G182)","Transmission input speed"],"008.1","G182",DSG_REF,"display corroborated"),
 ch("dsg_shaft_1_rpm","dsg","rpm",["Drive shaft 1 speed (G501)","Driveshaft 1 speed (G501)","Drive shaft 1 speed"],"008.2","G501",DSG_REF,"display corroborated"),
 ch("dsg_shaft_2_rpm","dsg","rpm",["Drive shaft 2 speed (G502)","Driveshaft 2 speed (G502)","Drive shaft 2 speed"],"008.3","G502",DSG_REF,"display corroborated"),
 ch("dsg_output_rpm","dsg","rpm",["Transmission output speed"],"008.4",source=DSG_REF,unit_status="display corroborated"),
 ch("dsg_fluid_temperature","dsg","°C",["Transmission fluid temperature (G93)","Temperature transmission fluid G93","Transmission fluid temperature"],"019.1","G93",DSG_TEMP_REF),
 ch("dsg_controller_temperature","dsg","°C",["Temperature control module G510","Control module temperature (G510)"],"019.2","G510",DSG_REF),
 ch("dsg_clutch_oil_temperature","dsg","°C",["Temperature clutch oil (G509)","Clutch oil temperature (G509)"],"019.3","G509",DSG_REF),
 ch("dsg_engine_torque","dsg","Nm",["Pedal angle and torque: Engine torque"],source=DSG_REF),
 ch("dsg_torque_loss","dsg","Nm",["Pedal angle and torque: Engine torque (loss)"],source=DSG_REF),
 ch("dsg_pedal_angle","dsg",None,["Pedal angle and torque: Accelerator pedal angle"],unit_status="unknown"),
 ch("dsg_current_gear","dsg",None,["Current gear","Actual gear","Gear selected by clutches: Current gear"],unit_status="unknown",kind="status"),
 ch("dsg_requested_gear","dsg",None,["Requested gear","Target gear","Gear selected by clutches: Requested gear"],unit_status="unknown",kind="status"),
 ch("dsg_k1_pressure","dsg",None,["Clutch K1 pressure","Clutch 1 pressure"],source=DSG_REF,unit_status="unknown"),
 ch("dsg_k2_pressure","dsg",None,["Clutch K2 pressure","Clutch 2 pressure"],source=DSG_REF,unit_status="unknown"),
]
# Exact export labels; meanings are provisional unless independently verified.
ENGINE.extend([
 ch("rail_actual","fuel","bar",["Fuel pressure control: High fuel pressure (actual)","Main injection: High fuel pressure (actual)","Injection quantity: High fuel pressure (actual)"]),
 ch("rail_requested","fuel","bar",["Fuel pressure control: High fuel pressure (specified)"]),
 ch("rail_control","fuel","%",["Fuel pressure control: High fuel pressure control valve"]),
 ch("injection_quantity","fuel","mg/stroke",["Injection quantity: Injection quantity"]),
 ch("injection_start","fuel",None,["Main injection: Injection start (specified)"],unit_status="unknown"),
 ch("injection_duration","fuel",None,["Main injection: Injection duration (specified)"],unit_status="unknown"),
 ch("turbo_actuator_requested","boost","%",["Channel 034: Value 2"],"034.2","G581","https://wiki.ross-tech.com/wiki/index.php/18995/P2563/009571"),
 ch("turbo_actuator_actual","boost","%",["Channel 034: Value 3"],"034.3","G581","https://wiki.ross-tech.com/wiki/index.php/18995/P2563/009571"),
 ch("turbo_actuator_voltage","boost","V",["Channel 120: Value 4"],"120.4","G581"),
 ch("boost_duty","boost","%",["Charge pressure control: Charge pressure control duty cycle"]),
 ch("torque_limit_candidate","torque","Nm",["Injection quantity limitation I (torque limitation): Torque limitation"]),
 ch("pedal_boost_context","torque",None,["Charge pressure control: Acceleration pedal position sensor 1 (G79)"],unit_status="unknown"),
 ch("egt_pre_turbo","dpf","°C",["DPF Temperatures: Temperature prior turbo charger"]),
 ch("egt_pre_dpf","dpf","°C",["DPF Temperatures: Temperature prior particle filter"]),
 ch("egt_post_dpf","dpf","°C",["DPF Temperatures: Temperature after particle filter"]),
 ch("regen_request_raw","dpf",None,["Diesel particle filter: Requested regenerations"],unit_status="unknown"),
 ch("regen_distance_raw","dpf",None,["Diesel particle filter: Driven distance since regeneration"],unit_status="unknown"),
 ch("regen_time_raw","dpf",None,["Diesel particle filter: Time elapsed since regeneration"],unit_status="unknown"),
 ch("carbon_actual_raw","dpf",None,["Diesel particle filter: Particle filter carbon mass (actual)"],unit_status="unknown"),
 ch("carbon_specified_raw","dpf",None,["Diesel particle filter: Particle filter carbon mass (specified)"],unit_status="unknown"),
 ch("egr_duty","egr","%",["Exhaust gas recirculation (EGR): Exhaust gas recirculation duty cycle"]),
 ch("intake_temperature","airflow","°C",["Temperatures: Intake air temperature (G72)"]),
 ch("supply_voltage","electrical","V",["Glow plugs: Supply voltage (terminal 30)"]),
 ch("glow_status_raw","electrical",None,["Glow plugs: Glow status"],unit_status="unknown"),
 ch("pre_glow_period_raw","electrical",None,["Glow plugs: Pre-glow period"],unit_status="unknown"),
])
ENGINE[0]["aliases"].append("Channel 062: RPM")
for cylinder in range(1,5):
    ENGINE.append(ch("injector_correction_"+str(cylinder),"fuel","mg/stroke",
        ["Idle stabilization (injection quantity deviation): Injection quantity deviation cylinder "+str(cylinder)],"013."+str(cylinder)))
for d in DSG:
    if d["id"]=="dsg_fluid_temperature":
        d["aliases"].append("Dsg Temperature: Temperature transmission fluid")
DSG.extend([
 ch("dsg_gear_raw_1","dsg",None,["Gear selected by clutches : Value 1"],unit_status="unknown"),
 ch("dsg_gear_raw_next","dsg",None,["Gear selected by clutches : Maybe next"],unit_status="unknown"),
 ch("dsg_gear_raw_current","dsg",None,["Gear selected by clutches : Actual current or unselected"],unit_status="unknown"),
])
PROFILES={
 "cjaa": {"name":"CJAA / 2.0 TDI","module":"01","controller_target":"03L997030M / 9983","applicability":"target ECU; chart identity is not proof of controller identity","channels":ENGINE},
 "dq250": {"name":"DQ250 / 02E DSG","module":"02","controller_target":None,"applicability":"candidate gearbox; confirm transmission controller ID and software","channels":DSG},
}
def norm(s):
    return " ".join(s.casefold().split())

def identify(label,definitions):
    normalized=norm(label)
    # Prefer full-label matches; allow exact final-segment aliases only.
    exact=[d for d in definitions if any(normalized==norm(a) for a in d["aliases"])]
    if exact:
        return exact[0] if len(exact)==1 else None
    if ":" in normalized:
        tail=normalized.rsplit(":",1)[1].strip()
        matches=[d for d in definitions if any(tail==norm(a) for a in d["aliases"] if ":" not in a)]
        if len(matches)==1:
            return matches[0]
    return None

def interpret(summary):
    labels=summary["channel_order"]
    scores={key:sum(identify(l,p["channels"]) is not None for l in labels) for key,p in PROFILES.items()}
    best=max(scores.values(),default=0)
    candidates=[k for k,v in scores.items() if v==best and v>0]
    selected=candidates[0] if len(candidates)==1 else None
    definitions=PROFILES[selected]["channels"] if selected else []
    mapped=[]
    for label in labels:
        d=identify(label,definitions)
        mapped.append({"raw_label":label,"mapping":{k:v for k,v in d.items() if k!="aliases"} if d else None,
                       "numeric_samples":summary["channels"][label]["numeric_samples"]})
    by_id={}
    for row in mapped:
        if row["mapping"]:
            by_id.setdefault(row["mapping"]["id"],[]).append(row["raw_label"])
    pairs={}
    for name,a,b in [("boost","boost_actual","boost_requested"),("egr_airflow","egr_actual","egr_requested"),("fuel_rail","rail_actual","rail_requested"),("turbo_actuator","turbo_actuator_actual","turbo_actuator_requested")]:
        if len(by_id.get(a,[]))==1 and len(by_id.get(b,[]))==1:
            ia,ib=labels.index(by_id[a][0]),labels.index(by_id[b][0])
            diffs=[r[ia]-r[ib] for r in summary["series"] if r[ia] is not None and r[ib] is not None]
            if diffs:
                pairs[name]={"paired_samples":len(diffs),"mean_actual_minus_requested":mean(diffs),"mean_absolute_error":mean(abs(v) for v in diffs),"unit_status":"expected units; not embedded in CSV"}
    return {"profile_candidate":selected,"match_counts":scores,"mapped_channels":sum(x["mapping"] is not None for x in mapped),
            "channels":mapped,"paired_comparisons":pairs,
            "warnings":["Label-based candidate identification, not controller verification.",
                        "Expected units and measuring-block mappings require ECU/software validation; raw values are unchanged.",
                        "No diagnostic thresholds, clutch wear percentage, or roadworthiness conclusions are inferred."]}
