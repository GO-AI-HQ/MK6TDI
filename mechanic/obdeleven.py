"""Parse original OBDeleven chart exports without inventing missing values or units."""
import csv
import hashlib
import io
import math
from statistics import mean
from mechanic.profiles import interpret

def parse_chart(raw: str) -> dict:
    if len(raw.encode("utf-8")) > 50000:
        raise ValueError("Chart exceeds 50 KB; export a shorter recording")
    reader = csv.reader(io.StringIO(raw.lstrip("\ufeff")), delimiter=";")
    header = next(reader, [])
    if not header or header[0].strip().lower() != "time" or not 2 <= len(header) <= 65:
        raise ValueError("Expected OBDeleven semicolon-separated chart with time column")
    channels = [h.strip() for h in header[1:]]
    if not all(channels):
        raise ValueError("Missing channel labels")
    keep = []
    duplicates = []
    seen = {}
    for i,name in enumerate(channels):
        if name in seen:
            duplicates.append((seen[name],i))
        else:
            seen[name]=i
            keep.append(i)
    times, rows = [], []
    for line, row in enumerate(reader, 2):
        if not row or not any(row):
            continue
        if len(row) != len(header) or len(rows) >= 10000:
            raise ValueError(f"Invalid row or sample limit at line {line}")
        try:
            t = float(row[0])
            if not math.isfinite(t) or t < 0 or (times and t <= times[-1]):
                raise ValueError()
        except ValueError:
            raise ValueError(f"Invalid/non-increasing timestamp at line {line}")
        if any(row[a+1].strip()!=row[b+1].strip() for a,b in duplicates):
            raise ValueError(f"Conflicting duplicate channel values at line {line}")
        values = []
        for v in (row[i+1] for i in keep):
            v = v.strip()
            try:
                x = float(v.replace(",", ".")) if v else None
                if x is not None and not math.isfinite(x):
                    raise ValueError()
            except ValueError:
                x = None
            values.append(x)
        times.append(t)
        rows.append(values)
    if not rows:
        raise ValueError("No chart samples")
    duplicate_labels=[channels[b] for a,b in duplicates]
    channels=[channels[i] for i in keep]
    stats = {}
    for i, name in enumerate(channels):
        valid = [r[i] for r in rows if r[i] is not None]
        stats[name] = {"numeric_samples":len(valid),"missing_or_nonnumeric":len(rows)-len(valid),
                       "min":min(valid) if valid else None,"max":max(valid) if valid else None,
                       "mean":mean(valid) if valid else None}
    pairs = {}
    for title, actual, specified in [
        ("boost","Charge pressure control: Boost pressure (actual)","Charge pressure control: Boost pressure (specified)"),
        ("egr","Exhaust gas recirculation (EGR): Exhaust gas recirculation (actual)","Exhaust gas recirculation (EGR): Exhaust gas recirculation (specified)")]:
        if actual in channels and specified in channels:
            a,b=channels.index(actual),channels.index(specified)
            diffs=[r[a]-r[b] for r in rows if r[a] is not None and r[b] is not None]
            if diffs:
                pairs[title]={"paired_samples":len(diffs),"mean_actual_minus_requested":mean(diffs),"mean_absolute_error":mean(abs(d) for d in diffs)}
    duration=times[-1]-times[0]
    result = {"sha256":hashlib.sha256(raw.encode()).hexdigest(),"samples":len(rows),"duration_ms":duration,
            "sample_hz":(len(rows)-1)*1000/duration if duration else None,"channels":stats,"paired_metrics":pairs,
            "warnings":["Time interpreted as milliseconds for OBDeleven chart exports.","Channel units are not supplied in this CSV; verify separately.","Statistics alone do not establish component health or roadworthiness."],
            "duplicate_identical_labels":duplicate_labels,"timestamps_ms":times,"series":rows,"channel_order":channels}

    result['profile'] = interpret(result)
    return result
