"""Conservative offline preview of authorized plaintext measuring-block labels.
Independent implementation of a narrow comma-delimited group,field,label format.
No encrypted label support, redirect resolution, file reads, commands or persistence.
"""
import csv
import hashlib
import io
import re

def preview_labels(raw, controller, source):
    if len(raw.encode("utf-8"))>50000 or not raw.strip():
        raise ValueError("Provide nonempty plaintext up to 50 KB")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._/-]{2,79}",controller):
        raise ValueError("Provide the exact controller part number/software as plain text")
    if not source.strip() or len(source)>240:
        raise ValueError("Provide authorized source attribution")
    if any(ord(c)<32 and c not in "\r\n\t" for c in raw):
        raise ValueError("Binary/encrypted labels are not supported")
    entries={}
    rejected=[]
    conflicts=set()
    for i,line in enumerate(raw.lstrip("\ufeff").splitlines(),1):
        if not line.strip() or line.lstrip().startswith((";","#")):
            continue
        # Accept simple label rows only, retaining optional text as context.
        try:
            row=next(csv.reader(io.StringIO(line),strict=True))
        except csv.Error:
            rejected.append(i)
            continue
        if len(row)<3 or not re.fullmatch(r"[0-9]{1,3}",row[0].strip()) or row[1].strip() not in ("1","2","3","4"):
            rejected.append(i)
            continue
        group=int(row[0])
        field=int(row[1])
        title=row[2].strip()
        if group>255 or not title or len(title)>240:
            rejected.append(i)
            continue
        key=f"{group:03d}.{field}"
        entry={"block":key,"label":title,"context":", ".join(v.strip() for v in row[3:])[:500],
               "source_line":i,"controller_claim":controller,"confidence":"unverified"}
        if key in entries and (entries[key]["label"],entries[key]["context"])!=(entry["label"],entry["context"]):
            conflicts.add(key)
        elif key not in entries:
            entries[key]=entry
        if len(entries)>1024:
            raise ValueError("Too many entries")
    for key in conflicts:
        entries.pop(key,None)
    return {"controller_claim":controller,"source":source,"sha256":hashlib.sha256(raw.encode()).hexdigest(),
            "fields":[entries[k] for k in sorted(entries)],"conflicts":sorted(conflicts),"unsupported_lines":rejected,
            "warnings":["Preview only. No labels are saved, used in diagnostic rules, or treated as verified controller mappings.",
                        "Only simple numeric group,field,label rows are parsed. Other formats, redirects and encrypted files are unsupported.",
                        "Confirm controller applicability and units with a licensed source and actual display."]}
