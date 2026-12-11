#!/usr/bin/env python3
"""Patch the pinned Fairyground frontend for the AugChess M1 variant."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


VARIANT_ID = "augmentchess-m1"
VARIANT_SETTINGS_LINE = (
    "augmentchess-m1|AugChess Variants|AugChess M1|"
    "Augment Chess M1 with the standard six types and twelve M1 piece identities.|"
    "https://github.com/YueunLee/AugChess"
)
THEME_LINE = "augmentchess-m1|merida,letters|"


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
    new_autoload = """                whenBundleReady(async () => {
                  loadMyVariantsIntoEngine();
                  try {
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
                    if (!loaded) {
                      throw new Error("Fairy-Stockfish rejected the M1 variant config.");
                    }
                  } catch (error) {
                    console.error("Cannot auto-load the AugChess M1 variant config:", error);
                  }
                  getVariants();
                });
"""
    source = replace_once(
        source, old_autoload, new_autoload, "automatic M1 config loading"
    )

    if "m1PieceNames" not in source or "Cannot auto-load the AugChess M1" not in source:
        raise RuntimeError("Fairyground source patch verification failed.")
    index_path.write_text(source, encoding="utf-8")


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


def patch_public(public_dir: Path, variant_config: Path) -> None:
    if not variant_config.is_file():
        raise FileNotFoundError(f"M1 variant config not found: {variant_config}")
    assets = public_dir / "assets"
    for theme_file in (
        assets / "theme-piece-merida.css",
        assets / "theme-piece-letters.css",
    ):
        if not theme_file.is_file():
            raise FileNotFoundError(
                f"Required Fairyground piece theme is missing: {theme_file}"
            )

    shutil.copy2(variant_config, public_dir / "augmentchess_m1_nnue.ini")
    append_unique_line(
        public_dir / "variantsettings.txt",
        VARIANT_SETTINGS_LINE,
        VARIANT_ID,
    )
    append_unique_line(public_dir / "themes.txt", THEME_LINE, VARIANT_ID)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fairyground-dir", required=True, type=Path)
    parser.add_argument("--variant-config", required=True, type=Path)
    parser.add_argument(
        "--stage", required=True, choices=("source", "public", "all")
    )
    args = parser.parse_args()

    fairyground = args.fairyground_dir.resolve()
    if args.stage in ("source", "all"):
        patch_source(fairyground / "src" / "html" / "index.html")
        print("[fairyground-m1] Patched board editor labels and automatic M1 config loading.")
    if args.stage in ("public", "all"):
        patch_public(fairyground / "public", args.variant_config.resolve())
        print("[fairyground-m1] Installed M1 variant config, variant metadata and piece themes.")


if __name__ == "__main__":
    main()
