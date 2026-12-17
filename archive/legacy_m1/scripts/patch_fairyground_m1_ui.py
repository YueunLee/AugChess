#!/usr/bin/env python3
"""Patch the pinned Fairyground frontend for the AugChess M1 variant."""

from __future__ import annotations

import argparse
import shutil
import zipfile
from pathlib import Path


VARIANT_ID = "augmentchess-m1"
VARIANT_SETTINGS_LINE = (
    "augmentchess-m1|AugChess Variants|AugChess M1|"
    "Augment Chess M1 with the standard six types and twelve M1 piece identities.|"
    "https://github.com/YueunLee/AugChess"
)
THEME_NAME = "augmentchessm1"
THEME_CSS_FILENAME = "theme-piece-augmentchessm1.css"
THEME_LINE = "augmentchess-m1|augmentchessm1|"

# Exact artwork files from the user's assets.zip. Eagle uses Alibaba artwork
# because the M1 variant defines Eagle with AD (Alfil + Dabbaba) movement.
M1_PIECE_ASSETS = {
    "c": ("chancellor", "svg"),
    "h": ("archbishop", "svg"),
    "e": ("alibaba", "svg"),
    "z": ("amazon", "svg"),
    "m": ("camel", "svg"),
    "g": ("grasshopper", "webp"),
    "u": ("man", "svg"),
    "f": ("knightmaster", "svg"),
    "a": ("alfil", "svg"),
    "t": ("bat", "webp"),
    "l": ("lobster", "webp"),
    "s": ("squire", "webp"),
}


def replace_once(text: str, old: str, new: str, label: str) -> str:
    if new in text:
        return text
    count = text.count(old)
    if count != 1:
        raise RuntimeError(
            f"Expected exactly one {label} anchor; found {count}. "
            "The pinned Fairyground source may have changed."
        )
    return text.replace(old, new, 1)


def patch_source(index_path: Path) -> None:
    source = index_path.read_text(encoding="utf-8-sig")

    old_palette_anchor = """        const pieceChoices = () => {
          const dropdown = document.getElementById("dropdown-setpiece");
          if (!dropdown) {
            return [];
          }
          const choices = [];
"""
    new_palette_anchor = """        const pieceChoices = () => {
          const dropdown = document.getElementById("dropdown-setpiece");
          if (!dropdown) {
            return [];
          }
          const m1PieceNames = {
            a: "Alfil",
            b: "Bishop",
            c: "Chancellor",
            e: "Eagle",
            f: "Knightmaster",
            g: "Grasshopper",
            h: "Archbishop",
            k: "King",
            l: "Lobster",
            m: "Camel",
            n: "Knight",
            p: "Pawn",
            q: "Queen",
            r: "Rook",
            s: "Squire",
            t: "Bat",
            u: "Man",
            z: "Amazon",
          };
          const activeVariant = document.getElementById("dropdown-variant")?.value;
          const choices = [];
"""
    source = replace_once(
        source, old_palette_anchor, new_palette_anchor, "piece palette"
    )

    old_white = "              const white = letter == letter.toUpperCase();\n"
    new_white = (
        "              const white = letter == letter.toUpperCase();\n"
        "              const displayName =\n"
        '                activeVariant === "augmentchess-m1"\n'
        "                  ? m1PieceNames[letter.toLowerCase()] || letter\n"
        "                  : letter;\n"
    )
    source = replace_once(source, old_white, new_white, "piece name")

    dollar = chr(36)
    tick = chr(96)
    old_title = (
        "                title: " + tick + dollar
        + '{promoted ? "Promoted " : ""}' + dollar
        + '{white ? "white" : "black"} ' + dollar
        + '{letter} (' + dollar
        + '{white ? "First" : "Second"} mover)' + tick + ","
    )
    new_title = (
        "                title: " + tick + dollar
        + '{promoted ? "Promoted " : ""}' + dollar
        + '{white ? "white" : "black"} ' + dollar
        + '{displayName} [' + dollar
        + '{letter}] (' + dollar
        + '{white ? "First" : "Second"} mover)' + tick + ","
    )
    source = replace_once(source, old_title, new_title, "piece tooltip")

    old_autoload = """                whenBundleReady(() => {
                  loadMyVariantsIntoEngine();
                  getVariants();
                });
"""
    new_autoload = """                const waitForFairygroundSignal = (target, isReady, eventName, label) =>
                  new Promise((resolve, reject) => {
                    if (isReady()) {
                      resolve();
                      return;
                    }
                    const onReady = () => {
                      window.clearTimeout(timeout);
                      resolve();
                    };
                    const timeout = window.setTimeout(() => {
                      target.removeEventListener(eventName, onReady);
                      reject(new Error("Timed out waiting for " + label + "."));
                    }, 30000);
                    target.addEventListener(eventName, onReady, { once: true });
                    if (isReady()) {
                      onReady();
                    }
                  });
                const waitForFfishReady = () =>
                  waitForFairygroundSignal(
                    window,
                    () => !!window.ffishlib,
                    "fairyground-ffish-ready",
                    "ffish.js initialization",
                  );
                const waitForVariantSystemReady = () =>
                  waitForFairygroundSignal(
                    document,
                    () => variantsystemready,
                    "fairyground-variant-system-ready",
                    "Fairyground variant metadata",
                  );
                whenBundleReady(async () => {
                  try {
                    loadMyVariantsIntoEngine();
                    await Promise.all([waitForFfishReady(), waitForVariantSystemReady()]);
                    const response = await fetch("./augmentchess_m1_nnue.ini", {
                      cache: "no-store",
                    });
                    if (!response.ok) {
                      throw new Error("HTTP " + response.status);
                    }
                    const configText = await response.text();
                    const loaded = await loadIniIntoEngine(
                      configText,
                      "/augmentchess_m1_nnue.ini",
                    );
                    if (!loaded || !isLoadedVariant("augmentchess-m1")) {
                      throw new Error("Fairy-Stockfish did not register augmentchess-m1 in both engines.");
                    }
                    selectVariant("augmentchess-m1");
                    console.info("AugChess M1 variant loaded and selected.");
                  } catch (error) {
                    console.error("Cannot initialize the AugChess M1 variant:", error);
                    window.alert(
                      "AugChess M1 was not loaded. Check the browser console and the Fairyground server log, then reload the page.",
                    );
                    getVariants();
                  }
                });
"""
    source = replace_once(
        source, old_autoload, new_autoload, "automatic M1 config loading"
    )

    variant_ready_line = "          variantsystemready = true;\n"
    variant_signal_line = '          document.dispatchEvent(new Event("fairyground-variant-system-ready"));\n'
    if variant_signal_line not in source:
        count = source.count(variant_ready_line)
        if count < 1:
            raise RuntimeError("Could not find Fairyground variant-system readiness assignments.")
        source = source.replace(
            variant_ready_line,
            variant_ready_line + variant_signal_line,
        )
    required_markers = (
        "m1PieceNames",
        "waitForFfishReady",
        "waitForVariantSystemReady",
        'await Promise.all([waitForFfishReady(), waitForVariantSystemReady()]);',
        'isLoadedVariant("augmentchess-m1")',
        'selectVariant("augmentchess-m1")',
        "Cannot initialize the AugChess M1 variant:",
    )
    missing_markers = [marker for marker in required_markers if marker not in source]
    if missing_markers:
        raise RuntimeError(
            "Fairyground source patch verification failed; missing: "
            + ", ".join(missing_markers)
        )
    index_path.write_text(source, encoding="utf-8")


def patch_ffish_ready(main_js_path: Path) -> None:
    source = main_js_path.read_text(encoding="utf-8-sig")
    old = '  window.ffishlib = loadedModule; //Used in dev tools for debugging purposes and transfer to <script>\n'
    new = old + '  window.dispatchEvent(new Event("fairyground-ffish-ready"));\n'
    source = replace_once(source, old, new, "ffish.js ready signal")
    if "fairyground-ffish-ready" not in source:
        raise RuntimeError("ffish.js ready signal patch verification failed.")
    main_js_path.write_text(source, encoding="utf-8")

def append_unique_line(path: Path, line: str, key: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"Fairyground file not found: {path}")
    text = path.read_text(encoding="utf-8-sig")
    for existing in text.splitlines():
        if (
            existing
            and not existing.startswith("#")
            and existing.split("|", 1)[0] == key
        ):
            return
    path.write_text(text.rstrip() + "\n" + line + "\n", encoding="utf-8")


def upsert_unique_line(path: Path, line: str, key: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"Fairyground file not found: {path}")
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    result = []
    inserted = False
    for existing in lines:
        if existing and not existing.startswith("#") and existing.split("|", 1)[0] == key:
            if not inserted:
                result.append(line)
                inserted = True
            continue
        result.append(existing)
    if not inserted:
        result.append(line)
    path.write_text("\n".join(result).rstrip() + "\n", encoding="utf-8")


def required_piece_asset_filenames() -> tuple[str, ...]:
    return tuple(
        f"{side}_{asset}.{extension}"
        for asset, extension in M1_PIECE_ASSETS.values()
        for side in ("b", "w")
    )


def generate_m1_piece_theme_css(merida_theme_css: str) -> str:
    """Build one complete theme: Merida artwork for orthodox pieces plus M1 artwork."""
    if not merida_theme_css.strip():
        raise ValueError("The pinned Fairyground Merida piece theme CSS is empty.")

    # Fairyground selects one piece-theme class at a time. Copy the complete
    # Merida stylesheet under the M1 theme class rather than relying on two
    # simultaneous theme classes (which Fairyground does not support).
    base_css = merida_theme_css.replace(".merida", f".{THEME_NAME}")
    for letter in ("k", "q", "r", "b", "n", "p"):
        for color in ("white", "black"):
            selector = f".{THEME_NAME} .cg-wrap piece.{letter}-piece.{color}"
            if selector not in base_css:
                raise RuntimeError(
                    "The pinned Merida stylesheet is missing an orthodox "
                    f"piece selector: {selector}"
                )

    lines = [
        "/* Merged Fairyground Merida + supplied AugChess M1 artwork. */",
        "/* Keep the original Merida CSS rules and URLs for orthodox pieces. */",
        "",
    ]
    for letter, (asset, extension) in M1_PIECE_ASSETS.items():
        for color, side in (("white", "w"), ("black", "b")):
            filename = f"{side}_{asset}.{extension}"
            lines.extend(
                [
                    f".{THEME_NAME} .cg-wrap piece.{letter}-piece.{color},",
                    f".{THEME_NAME} .cg-wrap piece.p{letter}-piece.{color} {{",
                    f"  background-image: url('images/pieces/{THEME_NAME}/{filename}');",
                    "}",
                    "",
                ]
            )
    return base_css.rstrip() + "\n\n" + "\n".join(lines)


def install_m1_piece_assets(public_dir: Path, piece_assets_zip: Path) -> None:
    if not piece_assets_zip.is_file():
        raise FileNotFoundError(f"M1 piece asset archive not found: {piece_assets_zip}")

    destination = public_dir / "assets" / "images" / "pieces" / THEME_NAME
    shutil.rmtree(destination, ignore_errors=True)
    destination.mkdir(parents=True, exist_ok=True)
    required = required_piece_asset_filenames()

    with zipfile.ZipFile(piece_assets_zip) as archive:
        available = set(archive.namelist())
        source_names = {}
        missing = []
        for filename in required:
            candidates = (filename, f"assets/pieces/{filename}")
            source_name = next((candidate for candidate in candidates if candidate in available), None)
            if source_name is None:
                missing.append(filename)
            else:
                source_names[filename] = source_name
        if missing:
            raise RuntimeError(
                "M1 piece asset archive is incomplete; missing: " + ", ".join(sorted(missing))
            )
        for filename, source_name in source_names.items():
            # Only copy the explicit allow-list above; ignore all other archive entries.
            (destination / filename).write_bytes(archive.read(source_name))

    merida_css_path = public_dir / "assets" / "theme-piece-merida.css"
    if not merida_css_path.is_file():
        raise FileNotFoundError(
            f"Required Fairyground Merida piece theme is missing: {merida_css_path}"
        )
    css_path = public_dir / "assets" / THEME_CSS_FILENAME
    css_path.write_text(
        generate_m1_piece_theme_css(merida_css_path.read_text(encoding="utf-8-sig")),
        encoding="utf-8",
    )
    installed = sorted(path.name for path in destination.iterdir() if path.is_file())
    if installed != sorted(required):
        raise RuntimeError(
            "Installed M1 piece asset set is inconsistent: "
            + ", ".join(installed)
        )


def patch_public(public_dir: Path, variant_config: Path, piece_assets_zip: Path) -> None:
    if not variant_config.is_file():
        raise FileNotFoundError(f"M1 variant config not found: {variant_config}")
    assets = public_dir / "assets"
    for theme_file in (assets / "theme-piece-merida.css",):
        if not theme_file.is_file():
            raise FileNotFoundError(
                f"Required Fairyground piece theme is missing: {theme_file}"
            )

    install_m1_piece_assets(public_dir, piece_assets_zip)
    shutil.copy2(variant_config, public_dir / "augmentchess_m1_nnue.ini")
    append_unique_line(
        public_dir / "variantsettings.txt",
        VARIANT_SETTINGS_LINE,
        VARIANT_ID,
    )
    # Replace the old temporary Merida/Letters mapping with the image-backed theme.
    upsert_unique_line(public_dir / "themes.txt", THEME_LINE, VARIANT_ID)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fairyground-dir", required=True, type=Path)
    parser.add_argument("--variant-config", required=True, type=Path)
    parser.add_argument(
        "--stage", required=True, choices=("source", "public", "all")
    )
    parser.add_argument("--piece-assets-zip", type=Path)
    args = parser.parse_args()

    fairyground = args.fairyground_dir.resolve()
    if args.stage in ("source", "all"):
        patch_source(fairyground / "src" / "html" / "index.html")
        patch_ffish_ready(fairyground / "src" / "js" / "main.js")
        print("[fairyground-m1] Patched board editor labels and automatic M1 config loading.")
    if args.stage in ("public", "all"):
        if args.piece_assets_zip is None:
            parser.error("--piece-assets-zip is required for public/all stages")
        patch_public(
            fairyground / "public",
            args.variant_config.resolve(),
            args.piece_assets_zip.resolve(),
        )
        print("[fairyground-m1] Installed M1 variant config, artwork, CSS theme and metadata.")


if __name__ == "__main__":
    main()
