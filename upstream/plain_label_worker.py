"""Bounded plaintext input for the isolated upstream PyVCDS method."""
import json
from pathlib import Path
import re
import sys
import tempfile
from plain_label_loader import loadLabel


def parse(data):
    text = data["text"]
    if not isinstance(text, str) or len(text.encode()) > 50000:
        raise ValueError("Plaintext labels up to 50 KB required")
    clean, seen = [], {}
    for line in text.splitlines():
        line = line.split(";", 1)[0].strip()
        if not line:
            continue
        row = line.split(",")
        if len(row) not in (3, 4) or not re.fullmatch(r"[0-9]{3}", row[0]) or int(row[0]) > 255 or row[1] not in ("0", "1", "2", "3", "4"):
            raise ValueError("Only numeric plaintext block rows are supported")
        if not row[2].strip() or len(row[2]) > 240 or (row[1] != "0" and len(row) != 4):
            raise ValueError("Label and explicit unit column required")
        key = tuple(row[:2])
        if key in seen and seen[key] != row:
            raise ValueError("Conflicting label rows")
        seen[key] = row
        clean.append(",".join(row))
    if not clean:
        raise ValueError("No plaintext measuring-block rows")
    with tempfile.TemporaryDirectory(prefix="plain-label-") as tmp:
        path = Path(tmp) / "input.lbl"
        path.write_text("\n".join(clean))
        result = loadLabel("SYNTHETIC-PART", str(path))
    fields = [{"group":group, "field":field+1, "label":value[0].strip(), "unit_claim":value[1].strip()}
              for group, values in result.items() for field, value in values.items() if isinstance(field, int)]
    return {"fields":fields, "controller_mapping_verified":False}


if __name__ == "__main__":
    print(json.dumps(parse(json.loads(sys.stdin.read(65537)))))
