"""Build independent, hardware-free modules from pinned source trees.

Only the explicit files/functions below enter the workers. No workspace-wide
build, database extraction, protected labels, vehicle transport or GUI starts.
The original selected source and licences accompany the generated workers.
"""
import argparse
import ast
from pathlib import Path
import re
import shutil


def function(source, name):
    pattern = r"^    pub(?:\(crate\))? fn " + re.escape(name) + r"\b.*?^    }"
    matches = re.findall(pattern, source, re.M | re.S)
    if len(matches) != 1:
        raise ValueError("Upstream function changed: " + name)
    return matches[0]


def prepare(sources, target):
    target.mkdir(parents=True, exist_ok=True)
    src = target / "src"
    src.mkdir(exist_ok=True)
    archive = target / "sources"

    def original(repo, file):
        source = sources / repo / file
        dest = archive / repo / file
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        return source.read_text()

    for repo, license in [("vag-tool", "Cargo.toml"), ("mcd-diag-rs", "LICENSE.md"),
                          ("obdium", "LICENSE"), ("vag-blocks", "COPYING"),
                          ("PyVCDS", "LICENSE"), ("vagcan", "LICENSE")]:
        original(repo, license)

    for file in ("blocks.rs", "faults.rs"):
        (src / ("kwp_" + file)).write_text(original("vag-tool", "src/" + file))
    (src / "uds_dtc.rs").write_text(original("vagcan", "crates/uds/vag-uds-client/src/dtc.rs"))

    schema = target / "vendor/mcd-schema"
    schema.mkdir(parents=True, exist_ok=True)
    shutil.copytree(sources / "mcd-diag-rs/crates/mcd-schema/src", schema / "src", dirs_exist_ok=True)
    shutil.copytree(schema / "src", archive / "mcd-diag-rs/crates/mcd-schema/src", dirs_exist_ok=True)
    (schema / "Cargo.toml").write_text('[package]\nname="mcd-schema"\nversion="0.6.2"\nedition="2021"\nlicense="BSD-3-Clause"\n[dependencies]\nserde={version="1",features=["derive"]}\nserde_json="1"\n')
    for file in ("codec.rs", "scalar.rs"):
        (src / ("mcd_" + file)).write_text(original("mcd-diag-rs", "crates/mcd-db/src/" + file))

    for file in ("response.rs", "scalar.rs", "cmd.rs"):
        (src / ("obdium_" + file)).write_text(original("obdium", "backend/src/" + file))
    # The worker only replays supplied PID responses. It has no serial-port code.
    obd = original("obdium", "backend/src/obd.rs")
    methods = [function(obd, name) for name in ("parse_pid_response", "extract_ecu_names", "extract_payload_size", "strip_ecu_names", "format_response")]
    engine = original("obdium", "backend/src/pid/engine.rs")
    methods += [function(engine, name) for name in ("rpm", "engine_load", "coolant_temp")]
    (src / "obdium_methods.rs").write_text("impl OBD {\n" + "\n".join(methods) + "\n}\n")

    # Qt4 -> Qt5 spelling only; the numeric decoder is otherwise upstream code.
    kwp = original("vag-blocks", "kwp2000.cpp")
    decoder = re.search(r"^QVariant kwp2000::decodeBlockData\(.*?^}", kwp, re.M | re.S)
    if not decoder:
        raise ValueError("VAG Blocks decoder changed")
    text = decoder.group().replace("QChar::fromAscii", "QChar::fromLatin1")
    (target / "vag_blocks_decoder.cpp").write_text('#include "vag_blocks_worker.h"\n' + text + "\n")

    # Compile only the plaintext method, without importing optional plugins.
    label = original("PyVCDS", "label.py")
    tree = ast.parse(label)
    loader = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "LBLLoader")
    method = next(n for n in loader.body if isinstance(n, ast.FunctionDef) and n.name == "loadLabel")
    method.decorator_list = []
    code = ast.unparse(method).replace("int(tok[0], 16)", "int(tok[0], 10)")
    (target / "plain_label_loader.py").write_text("# Derived from PyVCDS label.py; original licence in sources/PyVCDS.\nimport re\nblkmatch = re.compile('[0-9]{3}')\n" + code + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.sources, args.output)
