"""Apply a narrow extension to the inspected existing private JARVIS image."""
import hashlib
from pathlib import Path


def patch(root):
    root = Path(root)
    hashes = {"mechanic_bridge.py": "4fa1ca8a386f439b3f91366bb473b87725ed4c7dac3128179f6bfa238ea9dc97",
              "server.py": "2e2992bce4a4b09957ab649c93b977bf26f7a98e8ab64ea0c226cf9f77add0ac"}
    sources = {name: (root / name).read_text() for name in hashes}
    for name, expected in hashes.items():
        if hashlib.sha256(sources[name].encode()).hexdigest() != expected:
            raise ValueError("JARVIS source changed; inspect before applying the extension")
    source = sources["mechanic_bridge.py"]
    anchor = "    return {'record_count':data.get('record_count'),'chart_count':data.get('chart_count'),'components':groups,'disclaimer':str(data.get('disclaimer',''))[:500]}"
    if source.count(anchor) != 1: raise ValueError("Bridge presentation anchor changed")
    source = source.replace("import json\n", "import json\nfrom mechanic_decision import attach_decision\n", 1)
    source = source.replace(anchor, anchor.replace("return {", "return attach_decision({") + ", data.get('decision_brief'))")
    server = sources["server.py"]
    anchor = "If information is missing, say so. Do not claim tool access beyond the retrieved evidence."
    if server.count(anchor) != 1: raise ValueError("Bridge instructions changed")
    server = server.replace(anchor, "Supplier prices are cached item prices unless a current complete-cost quote says otherwise; show the observation time and unknown charges. Exact supplier VIN fitment may still be unverified. Simulator runtime checks never describe this vehicle. If information is missing, say so. Do not claim tool access beyond the retrieved evidence.")
    (root / "mechanic_bridge.py").write_text(source)
    (root / "server.py").write_text(server)


if __name__ == "__main__":
    patch("/app")
