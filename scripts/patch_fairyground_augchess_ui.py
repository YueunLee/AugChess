#!/usr/bin/env python3
"""Install catalog-driven AugChess variants, labels and exact supplied artwork in Fairyground."""
from __future__ import annotations
import argparse
import json
import shutil
import zipfile
from pathlib import Path

ORTHODOX_NAMES = {"k":"King","q":"Queen","r":"Rook","b":"Bishop","n":"Knight","p":"Pawn"}

def load_catalog(path: Path) -> dict:
    data=json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not data.get("variants"):
        raise ValueError("Unsupported or empty AugChess variant catalog.")
    ids, themes=set(), set()
    for v in data["variants"]:
        vid, theme=v.get("id"), v.get("piece_theme")
        if not vid or vid in ids or not theme or theme in themes or not theme[0].isalpha():
            raise ValueError(f"Missing/duplicate variant id or piece theme: {vid!r}/{theme!r}")
        ids.add(vid); themes.add(theme)
        letters,names,assets=set(),set(),set()
        for p in v.get("pieces",[]):
            fen, name, asset, ext=p.get("fen"),p.get("name"),p.get("asset"),p.get("extension")
            if not isinstance(fen,str) or len(fen)!=1 or not fen.isalpha() or fen.lower() in ORTHODOX_NAMES:
                raise ValueError(f"Invalid custom FEN letter: {fen!r}")
            if fen.lower() in letters or not name or name in names:
                raise ValueError(f"Duplicate FEN letter or piece name: {fen!r}/{name!r}")
            if not isinstance(asset,str) or not asset.replace("-","").isalnum() or ext not in ("svg","webp","png") or asset in assets:
                raise ValueError(f"Invalid/duplicate exact asset mapping: {p!r}")
            letters.add(fen.lower()); names.add(name); assets.add(asset)
        for k in ("config","public_config"):
            if not v.get(k): raise ValueError(f"Missing {k} in {vid}")
        for k in ("id","wrapper","network"):
            if not v.get("engine",{}).get(k): raise ValueError(f"Missing engine.{k} in {vid}")
    if data.get("default_variant") not in ids:
        raise ValueError("default_variant must refer to a registered variant.")
    if not data.get("artwork_archives"):
        raise ValueError("Catalog artwork_archives is empty.")
    return data

def required_piece_asset_filenames(variant: dict) -> tuple[str,...]:
    return tuple(f"{side}_{p['asset']}.{p['extension']}" for p in variant["pieces"] for side in ("w","b"))

def generate_piece_theme_css(merida_css: str, theme: str, variant: dict) -> str:
    if not merida_css.strip(): raise ValueError("Pinned Fairyground Merida CSS is empty.")
    base=merida_css.replace(".merida", "."+theme)
    for letter in ORTHODOX_NAMES:
        for color in ("white","black"):
            if f".{theme} .cg-wrap piece.{letter}-piece.{color}" not in base:
                raise RuntimeError(f"Merida theme lacks orthodox selector for {letter}/{color}")
    rules=[f"/* Exact supplied AugChess art for {variant['id']}; orthodox pieces use Merida. */",""]
    for p in variant["pieces"]:
        letter=p["fen"].lower()
        for color,side in (("white","w"),("black","b")):
            filename=f"{side}_{p['asset']}.{p['extension']}"
            rules += [
                f".{theme} .cg-wrap piece.{letter}-piece.{color},",
                f".{theme} .cg-wrap piece.p{letter}-piece.{color} {{",
                f"  background-image: url('images/pieces/{theme}/{filename}');","}",""
            ]
    return base.rstrip()+"\n\n"+"\n".join(rules)

def install_piece_assets(public: Path, root: Path, catalog: dict) -> None:
    merida=public/"assets/theme-piece-merida.css"
    if not merida.is_file(): raise FileNotFoundError(f"Fairyground Merida CSS missing: {merida}")
    combined={}
    for name in catalog["artwork_archives"]:
        archive_path=(root/name).resolve()
        if root.resolve() not in archive_path.parents or not archive_path.is_file():
            raise FileNotFoundError(f"Exact user artwork archive missing/outside repository: {archive_path}")
        with zipfile.ZipFile(archive_path) as z:
            for member in z.namelist():
                if member.endswith("/"): continue
                payload=z.read(member)
                if member in combined and combined[member] != payload:
                    raise RuntimeError(f"Conflicting duplicate artwork file: {member}")
                combined[member]=payload
    for v in catalog["variants"]:
        required=required_piece_asset_filenames(v); resolved={}; missing=[]
        for fn in required:
            source=next((x for x in (fn,"assets/pieces/"+fn) if x in combined),None)
            if source is None: missing.append(fn)
            else: resolved[fn]=source
        if missing:
            raise RuntimeError("Required exact artwork missing for "+v["id"]+": "+", ".join(sorted(missing))+". No substitutes will be used.")
        dest=public/"assets/images/pieces"/v["piece_theme"]
        shutil.rmtree(dest,ignore_errors=True); dest.mkdir(parents=True,exist_ok=True)
        for fn,source in resolved.items(): (dest/fn).write_bytes(combined[source])
        css=generate_piece_theme_css(merida.read_text(encoding="utf-8-sig"),v["piece_theme"],v)
        (public/"assets"/("theme-piece-"+v["piece_theme"]+".css")).write_text(css,encoding="utf-8")
        if {p.name for p in dest.iterdir() if p.is_file()} != set(required):
            raise RuntimeError(f"Installed artwork set mismatch for {v['id']}")

def upsert_line(path: Path, line: str, key: str) -> None:
    lines=path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    out=[]; inserted=False
    for old in lines:
        if old and not old.startswith("#") and old.split("|",1)[0]==key:
            if not inserted: out.append(line); inserted=True
        else: out.append(old)
    if not inserted: out.append(line)
    path.write_text("\n".join(out).rstrip()+"\n",encoding="utf-8")

def patch_public(public: Path, root: Path, catalog: dict) -> None:
    install_piece_assets(public,root,catalog)
    for v in catalog["variants"]:
        config=(root/v["config"]).resolve()
        if root.resolve() not in config.parents or not config.is_file():
            raise FileNotFoundError(f"Variant config missing/outside repository: {config}")
        shutil.copy2(config,public/v["public_config"])
        upsert_line(public/"variantsettings.txt","|".join((v["id"],v["variant_type"],v["display_name"],v["description"],v.get("wiki",""))),v["id"])
        upsert_line(public/"themes.txt",f"{v['id']}|{v['piece_theme']}|",v["id"])
    (public/"augmentchess_variant_catalog.json").write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def patch_source(index_path: Path, main_path: Path, catalog: dict) -> None:
    source=index_path.read_text(encoding="utf-8-sig")
    names={v["id"]:{p["fen"].lower():p["name"] for p in v["pieces"]} for v in catalog["variants"]}
    anchor='        const pieceChoices = () => {\n          const dropdown = document.getElementById("dropdown-setpiece");\n          if (!dropdown) {\n            return [];\n          }\n          const choices = [];'
    if "augchessVariantPieceNames" not in source:
        if source.count(anchor)!=1: raise RuntimeError("Pinned Fairyground piece-palette anchor changed.")
        source=source.replace(anchor,"        const augchessVariantPieceNames = "+json.dumps(names,ensure_ascii=False,separators=(",",":"))+";\n        const augchessOrthodoxPieceNames = "+json.dumps(ORTHODOX_NAMES,separators=(",",":"))+";\n"+anchor,1)
    white='              const white = letter == letter.toUpperCase();\n'
    if "const displayName = variantNames" not in source:
        if source.count(white)!=1: raise RuntimeError("Pinned Fairyground piece-color anchor changed.")
        source=source.replace(white,white+
            '              const activeVariantId = document.getElementById("dropdown-variant")?.value;\n'
            '              const variantNames = augchessVariantPieceNames[activeVariantId] || {};\n'
            '              const displayName = variantNames[letter.toLowerCase()] || augchessOrthodoxPieceNames[letter.toLowerCase()] || letter;\n',1)
    dollar,tick=chr(36),chr(96)
    old_title='                title: '+tick+dollar+'{promoted ? "Promoted " : ""}'+dollar+'{white ? "white" : "black"} '+dollar+'{letter} ('+dollar+'{white ? "First" : "Second"} mover)'+tick+',\n'
    new_title='                title: '+tick+dollar+'{promoted ? "Promoted " : ""}'+dollar+'{white ? "white" : "black"} '+dollar+'{displayName} ['+dollar+'{letter}] ('+dollar+'{white ? "First" : "Second"} mover)'+tick+',\n'
    if new_title not in source:
        if source.count(old_title)!=1: raise RuntimeError("Pinned Fairyground piece-title anchor changed.")
        source=source.replace(old_title,new_title,1)
    old_start="                whenBundleReady(() => {\n                  loadMyVariantsIntoEngine();\n                  getVariants();\n                });\n"
    if "const augChessVariantConfigs =" not in source:
        if source.count(old_start)!=1: raise RuntimeError("Pinned Fairyground startup anchor changed.")
        configs=[{"id":v["id"],"file":v["public_config"]} for v in catalog["variants"]]
        default=json.dumps(catalog["default_variant"])
        new_start=f'''                const waitForAugChessSignal = (target, ready, eventName, label) =>
                  new Promise((resolve, reject) => {{
                    if (ready()) {{ resolve(); return; }}
                    const onReady = () => {{ window.clearTimeout(timeout); resolve(); }};
                    const timeout = window.setTimeout(() => {{
                      target.removeEventListener(eventName, onReady);
                      reject(new Error("Timed out waiting for " + label));
                    }}, 30000);
                    target.addEventListener(eventName, onReady, {{ once: true }});
                    if (ready()) onReady();
                  }});
                const augChessVariantConfigs = {json.dumps(configs,ensure_ascii=False)};
                const waitForAugChessFfish = () => waitForAugChessSignal(window, () => !!window.ffishlib, "fairyground-ffish-ready", "ffish.js");
                const waitForAugChessVariantSystem = () => waitForAugChessSignal(document, () => variantsystemready, "fairyground-variant-system-ready", "variant metadata");
                const registerAugChessEnginePresets = async () => {{
                  try {{
                    const response = await fetch("./augmentchess_engine_presets.json", {{ cache: "no-store" }});
                    if (!response.ok) throw new Error("HTTP " + response.status);
                    const presets = await response.json();
                    const key = "fairyground-EngineList";
                    const current = localStorage.getItem(key) || "";
                    const entries = current ? current.split("\\x01").filter(Boolean) : [];
                    const ids = new Set(entries.map((entry) => entry.split(";", 1)[0]));
                    for (const preset of presets) {{
                      if (ids.has(preset.id)) continue;
                      const options = (preset.options || []).map((o) => o.name + "=" + o.current).join(",");
                      entries.push([preset.id,preset.path,preset.working_directory,preset.protocol || "UCI",options].join(";"));
                      ids.add(preset.id);
                    }}
                    localStorage.setItem(key, entries.join("\\x01"));
                    console.info("AugChess engine presets registered. Open Engine Management and choose Load Engine List.");
                  }} catch (error) {{ console.warn("Could not register AugChess engine presets:", error); }}
                }};
                const loadSavedAugChessVariants = async () => {{
                  if (myVariants().length === 0) return;
                  await new Promise((resolve, reject) => {{
                    const listener = (line) => {{
                      if (line !== "uciok") return;
                      window.clearTimeout(timer);
                      stockfish.removeMessageListener(listener);
                      ini_engine_quiet = false;
                      resolve();
                    }};
                    const timer = window.setTimeout(() => {{
                      stockfish.removeMessageListener(listener);
                      ini_engine_quiet = false;
                      reject(new Error("Timed out loading previously saved Fairyground variants."));
                    }}, 30000);
                    ini_engine_quiet = true;
                    stockfish.addMessageListener(listener);
                    try {{
                      loadMyVariantsIntoEngine();
                    }} catch (error) {{
                      window.clearTimeout(timer);
                      stockfish.removeMessageListener(listener);
                      ini_engine_quiet = false;
                      reject(error);
                    }}
                  }});
                }};
                whenBundleReady(async () => {{
                  try {{
                    await loadSavedAugChessVariants();
                    await Promise.all([waitForAugChessFfish(),waitForAugChessVariantSystem()]);
                    for (const item of augChessVariantConfigs) {{
                      const response = await fetch("./" + item.file, {{ cache: "no-store" }});
                      if (!response.ok) throw new Error("Cannot fetch " + item.file + ": HTTP " + response.status);
                      const loaded = await loadIniIntoEngine(await response.text(), "/" + item.file);
                      if (!loaded || !isLoadedVariant(item.id)) throw new Error("Fairy-Stockfish did not register " + item.id);
                    }}
                    await registerAugChessEnginePresets();
                    selectVariant({default});
                    console.info("AugChess variants loaded; selected " + {default} + ".");
                  }} catch (error) {{
                    console.error("Cannot initialize AugChess Fairyground integration:", error);
                    window.alert("AugChess variants were not loaded. Check the browser console and Fairyground server log before placing variant pieces.");
                    getVariants();
                  }}
                }});
'''
        source=source.replace(old_start,new_start,1)
    event='          document.dispatchEvent(new Event("fairyground-variant-system-ready"));\n'
    if event not in source:
        ready='          variantsystemready = true;\n'
        if ready not in source: raise RuntimeError("Fairyground variant readiness anchor missing.")
        source=source.replace(ready,ready+event)
    index_path.write_text(source,encoding="utf-8")
    main=main_path.read_text(encoding="utf-8-sig")
    line='  window.ffishlib = loadedModule; //Used in dev tools for debugging purposes and transfer to <script>\n'
    ffish='  window.dispatchEvent(new Event("fairyground-ffish-ready"));\n'
    if ffish not in main:
        if main.count(line)!=1: raise RuntimeError("Fairyground ffish.js readiness anchor missing.")
        main=main.replace(line,line+ffish,1)
    main_path.write_text(main,encoding="utf-8")

def main() -> None:
    p=argparse.ArgumentParser()
    p.add_argument("--fairyground-dir",required=True,type=Path)
    p.add_argument("--repo-root",required=True,type=Path)
    p.add_argument("--catalog",required=True,type=Path)
    p.add_argument("--stage",required=True,choices=("source","public","all"))
    a=p.parse_args(); root=a.repo_root.resolve(); catalog=load_catalog(a.catalog.resolve())
    for v in catalog["variants"]:
        config=(root/v["config"]).resolve()
        if root not in config.parents or not config.is_file(): raise FileNotFoundError(f"Variant config missing/outside repo: {config}")
    fg=a.fairyground_dir.resolve()
    if a.stage in ("source","all"):
        patch_source(fg/"src/html/index.html",fg/"src/js/main.js",catalog)
        print("[fairyground-augchess] Patched catalog-driven variant names and multi-variant startup.")
    if a.stage in ("public","all"):
        patch_public(fg/"public",root,catalog)
        print("[fairyground-augchess] Installed exact mapped configs and piece artwork.")

if __name__ == "__main__": main()
