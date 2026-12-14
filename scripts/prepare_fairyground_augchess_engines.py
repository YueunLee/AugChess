#!/usr/bin/env python3
"""Generate Fairyground UCI wrapper executables and selectable engine presets from the catalog."""
from __future__ import annotations
import argparse, json, os, re, shlex
from pathlib import Path


def safe_field(value: str, field: str) -> str:
    value = str(value)
    if not value or any(c in value for c in (";", ",", "\x01", "\n", "\r")):
        raise ValueError(f"{field} contains a delimiter unsupported by Fairyground engine-list format: {value!r}")
    return value


def prepare(catalog_path: Path, repo_root: Path, fairyground_dir: Path, engine_bin: Path) -> list[dict]:
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    root, gui = repo_root.resolve(), fairyground_dir.resolve()
    engine = engine_bin.resolve()
    if not engine.is_file() or not os.access(engine, os.X_OK):
        raise FileNotFoundError(f"AugChess Fairy-Stockfish engine is not executable: {engine}")
    wrappers = gui / "engines"
    wrappers.mkdir(parents=True, exist_ok=True)
    presets = []
    for variant in catalog["variants"]:
        spec = variant["engine"]
        network = (root / spec["network"]).resolve()
        config = (root / variant["config"]).resolve()
        if root not in network.parents or root not in config.parents:
            raise ValueError(f"Network/config path escapes repository for {variant['id']}")
        if not config.is_file():
            raise FileNotFoundError(f"Variant config missing: {config}")
        if not network.is_file():
            if spec.get("required", False):
                raise FileNotFoundError(f"Required trained NNUE network missing for {variant['id']}: {network}")
            continue
        wrapper_name = safe_field(spec["wrapper"], "wrapper")
        wrapper = wrappers / wrapper_name
        wrapper.write_text(
            "#!/usr/bin/env bash\nset -euo pipefail\n"
            f"exec {shlex.quote(str(engine))} load {shlex.quote(str(config))}\n",
            encoding="utf-8",
        )
        wrapper.chmod(0o700)
        opts = [
            {"name": "UCI_Variant", "current": variant["id"]},
            {"name": "EvalFile", "current": str(network)},
            {"name": "Use NNUE", "current": "true"},
            {"name": "Threads", "current": str(int(spec.get("threads", 4)))},
            {"name": "Hash", "current": str(int(spec.get("hash_mb", 1024)))},
        ]
        for field in (spec["id"], str(wrapper), str(root), variant["id"], str(network)):
            safe_field(field, "engine preset field")
        presets.append({
            "id": spec["id"], "path": str(wrapper),
            "working_directory": str(root), "protocol": "UCI", "options": opts,
        })
    output = gui / "public" / "augmentchess_engine_presets.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(presets, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return presets


def main() -> None:
    p=argparse.ArgumentParser()
    p.add_argument("--catalog", required=True, type=Path)
    p.add_argument("--repo-root", required=True, type=Path)
    p.add_argument("--fairyground-dir", required=True, type=Path)
    p.add_argument("--engine-bin", required=True, type=Path)
    a=p.parse_args()
    presets=prepare(a.catalog.resolve(),a.repo_root.resolve(),a.fairyground_dir.resolve(),a.engine_bin.resolve())
    print(f"[fairyground-augchess] Prepared {len(presets)} selectable engine preset(s).")
    for item in presets: print("  - "+item["id"])

if __name__ == "__main__": main()
