"""Retrieve only explicitly selected source files at reviewed fork revisions."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

FILES = {
    "vag-tool": ["Cargo.toml", "src/blocks.rs", "src/faults.rs"],
    "mcd-diag-rs": ["LICENSE.md", "crates/mcd-schema/src/", "crates/mcd-db/src/codec.rs", "crates/mcd-db/src/scalar.rs"],
    "obdium": ["LICENSE", "backend/src/obd.rs", "backend/src/response.rs", "backend/src/scalar.rs", "backend/src/cmd.rs", "backend/src/pid/engine.rs"],
    "vag-blocks": ["COPYING", "kwp2000.cpp"],
    "PyVCDS": ["LICENSE", "label.py"],
    "vagcan": ["LICENSE", "AGENTS.md", "crates/uds/vag-uds-client/src/dtc.rs"],
    "OpenVAG": ["LICENSE", "pyproject.toml", "app/", "db/schema.sql"],
    "OBD2-mcp2": ["LICENSE", "pyproject.toml", "obd_mcp/"],
}


def fetch(destination):
    pins = json.loads((Path(__file__).parent / "manifest.json").read_text())
    for name, wanted in FILES.items():
        with tempfile.TemporaryDirectory(prefix="upstream-fetch-") as tmp:
            def git(*args):
                return subprocess.check_output(["git", "-C", tmp, *args])
            git("init", "-q")
            git("remote", "add", "origin", "https://github.com/GO-AI-HQ/" + name + ".git")
            git("fetch", "--quiet", "--depth", "1", "--filter=blob:none", "origin", pins[name])
            assert git("rev-parse", "FETCH_HEAD").decode().strip() == pins[name]
            paths = git("ls-tree", "-r", "--name-only", "FETCH_HEAD").decode().splitlines()
            selected = [p for p in paths if any(p == w or w.endswith("/") and p.startswith(w) for w in wanted)]
            if not selected:
                raise ValueError("Source selection empty: " + name)
            for path in selected:
                out = destination / name / path
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(git("show", "FETCH_HEAD:" + path))


if __name__ == "__main__":
    fetch(Path(sys.argv[1]))
