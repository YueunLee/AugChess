from __future__ import annotations
import importlib.util
import json
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "variants/fairyground/variant_catalog.json"
FANATIC_ZIP = ROOT / "assets/augmentchess_stage0_fanatic_piece_assets.zip"
PATCHER = ROOT / "scripts/patch_fairyground_augchess_ui.py"
PREPARE = ROOT / "scripts/prepare_fairyground_augchess_engines.py"
NL = chr(10)

def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(module)
    return module

class FairygroundAugChessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
        cls.patch = load_module(PATCHER, "augchess_fairyground_patcher")
        cls.prepare = load_module(PREPARE, "augchess_engine_preset_builder")

    def test_shell_scripts_parse_and_python_compiles(self):
        names = (
            "setup_fairyground_augchess.sh", "run_fairyground_augchess.sh",
            "start_fairyground_augchess.sh", "stop_fairyground_augchess.sh"
        )
        for name in names:
            subprocess.run(["bash", "-n", str(ROOT / "scripts" / name)], check=True)
        for path in (PATCHER, PREPARE):
            subprocess.run(["python3", "-m", "py_compile", str(path)], check=True)

    def test_catalog_has_all_stage0_piece_identities(self):
        variant = self.catalog["variants"][0]
        self.assertEqual(self.catalog["default_variant"], "augmentchess-stage0")
        self.assertEqual(variant["id"], "augmentchess-stage0")
        self.assertEqual(
            {piece["name"] for piece in variant["pieces"]},
            {"Alfil", "Alibaba", "Amazon", "Archbishop", "Camel",
             "Chancellor", "Fanatic", "Grasshopper", "Lobster", "Man"}
        )
        self.assertEqual({piece["fen"] for piece in variant["pieces"]}, set("axzhmcyglu"))

    def test_artwork_archives_cover_exact_twenty_color_images(self):
        variant = self.catalog["variants"][0]
        required = set(self.patch.required_piece_asset_filenames(variant))
        self.assertEqual(len(required), 20)
        self.assertIn("assets/augmentchess_shared_piece_assets.zip", self.catalog["artwork_archives"])
        self.assertIn("assets/augmentchess_stage0_fanatic_piece_assets.zip", self.catalog["artwork_archives"])
        with zipfile.ZipFile(FANATIC_ZIP) as archive:
            self.assertEqual(set(archive.namelist()), {"w_fanatic.svg", "b_fanatic.svg"})
        self.assertEqual(required - {"w_fanatic.svg", "b_fanatic.svg"}, {
            "w_alfil.svg", "b_alfil.svg", "w_alibaba.svg", "b_alibaba.svg",
            "w_amazon.svg", "b_amazon.svg", "w_archbishop.svg", "b_archbishop.svg",
            "w_camel.svg", "b_camel.svg", "w_chancellor.svg", "b_chancellor.svg",
            "w_grasshopper.webp", "b_grasshopper.webp", "w_lobster.webp", "b_lobster.webp",
            "w_man.svg", "b_man.svg"
        })
        combined = {}
        for archive_name in self.catalog["artwork_archives"]:
            with zipfile.ZipFile(ROOT / archive_name) as archive:
                for name in archive.namelist():
                    if name.endswith("/"):
                        continue
                    self.assertNotIn(name, combined, f"Duplicate archive member: {name}")
                    combined[name] = archive.read(name)
        installed = {}
        for filename in required:
            source = filename if filename in combined else "assets/pieces/" + filename
            self.assertIn(source, combined, f"Missing exact source artwork: {filename}")
            installed[filename] = combined[source]
        self.assertEqual(set(installed), required)

    def test_piece_theme_preserves_merida_and_adds_exact_custom_images(self):
        variant = self.catalog["variants"][0]
        merida = NL.join(
            f".merida .cg-wrap piece.{letter}-piece.{color} {{ background-image: url('images/pieces/merida/{letter}.svg'); }}"
            for letter in "kqrbnp" for color in ("white", "black")
        )
        css = self.patch.generate_piece_theme_css(merida, variant["piece_theme"], variant)
        self.assertEqual(css.count("images/pieces/merida/"), 12)
        self.assertEqual(css.count(f"images/pieces/{variant['piece_theme']}/"), 20)
        for filename in self.patch.required_piece_asset_filenames(variant):
            self.assertIn(filename, css)

    def test_source_patcher_adds_names_loader_engine_registration_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            index, main = root / "index.html", root / "main.js"
            tick, dollar = chr(96), chr(36)
            title = (
                "                title: " + tick + dollar + '{promoted ? "Promoted " : ""}'
                + dollar + '{white ? "white" : "black"} ' + dollar + '{letter} ('
                + dollar + '{white ? "First" : "Second"} mover)' + tick + "," + NL
            )
            source = NL.join((
                "        const pieceChoices = () => {",
                '          const dropdown = document.getElementById("dropdown-setpiece");',
                "          if (!dropdown) {", "            return [];", "          }",
                "          const choices = [];",
                "              const white = letter == letter.toUpperCase();"
            )) + NL + title + NL + NL.join((
                "                whenBundleReady(() => {",
                "                  loadMyVariantsIntoEngine();",
                "                  getVariants();",
                "                });",
                "          variantsystemready = true;",
                ""
            ))
            index.write_text(source, encoding="utf-8")
            main.write_text(
                '  window.ffishlib = loadedModule; //Used in dev tools for debugging purposes and transfer to <script>' + NL,
                encoding="utf-8"
            )
            self.patch.patch_source(index, main, self.catalog)
            patched = index.read_text(encoding="utf-8")
            self.assertIn('"x":"Alibaba"', patched)
            self.assertIn('"y":"Fanatic"', patched)
            self.assertIn(dollar + "{displayName} [" + dollar + "{letter}]", patched)
            self.assertIn("augmentchess_stage0_nnue.ini", patched)
            self.assertIn("augmentchess_engine_presets.json", patched)
            self.assertIn('selectVariant("augmentchess-stage0")', patched)
            self.assertIn("fairyground-variant-system-ready", patched)
            self.assertIn("loadSavedAugChessVariants", patched)
            self.assertIn("await loadSavedAugChessVariants()", patched)
            self.assertIn("fairyground-ffish-ready", main.read_text(encoding="utf-8"))
            self.patch.patch_source(index, main, self.catalog)

    def test_public_installer_uses_only_catalogued_exact_artwork(self):
        variant = self.catalog["variants"][0]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            public = root / "public"
            (public / "assets").mkdir(parents=True)
            merida = NL.join(
                f".merida .cg-wrap piece.{letter}-piece.{color} {{ background-image: url('merida.svg'); }}"
                for letter in "kqrbnp" for color in ("white", "black")
            )
            (public / "assets/theme-piece-merida.css").write_text(merida, encoding="utf-8")
            (public / "variantsettings.txt").write_text("#settings" + NL, encoding="utf-8")
            (public / "themes.txt").write_text("#themes" + NL, encoding="utf-8")
            repo = root / "repo"
            config = repo / variant["config"]
            config.parent.mkdir(parents=True)
            config.write_text("[augmentchess-stage0:chess]" + NL, encoding="utf-8")
            common = repo / "assets/augmentchess_shared_piece_assets.zip"
            extra = repo / "assets/augmentchess_stage0_fanatic_piece_assets.zip"
            common.parent.mkdir(parents=True)
            common_names = set(self.patch.required_piece_asset_filenames(variant)) - {"w_fanatic.svg", "b_fanatic.svg"}
            with zipfile.ZipFile(common, "w") as archive:
                for filename in sorted(common_names):
                    archive.writestr(filename, b"exact fixture art")
            extra.write_bytes(FANATIC_ZIP.read_bytes())
            self.patch.patch_public(public, repo, self.catalog)
            destination = public / "assets/images/pieces" / variant["piece_theme"]
            self.assertEqual(
                {path.name for path in destination.iterdir()},
                set(self.patch.required_piece_asset_filenames(variant))
            )
            self.assertTrue((public / variant["public_config"]).is_file())
            self.assertIn("augmentchess-stage0|augmentchessstage0|", (public / "themes.txt").read_text())
            self.assertIn("augmentchess-stage0|AugChess Variants|", (public / "variantsettings.txt").read_text())

    def test_engine_preset_points_to_gen5_network_and_selectable_wrapper(self):
        variant = self.catalog["variants"][0]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            config = repo / variant["config"]
            config.parent.mkdir(parents=True)
            config.write_text("[augmentchess-stage0:chess]" + NL, encoding="utf-8")
            network = repo / variant["engine"]["network"]
            network.parent.mkdir(parents=True)
            network.write_bytes(b"fixture-network")
            engine = repo / "stockfish"
            engine.write_text("#!/bin/sh" + NL + "exit 0" + NL, encoding="utf-8")
            engine.chmod(0o755)
            gui = root / "fairyground"
            (gui / "public").mkdir(parents=True)
            presets = self.prepare.prepare(CATALOG, repo, gui, engine)
            self.assertEqual(len(presets), 1)
            self.assertEqual(presets[0]["id"], "AugChess Stage 0 Gen5")
            options = {item["name"]: item["current"] for item in presets[0]["options"]}
            self.assertEqual(options["UCI_Variant"], "augmentchess-stage0")
            self.assertEqual(options["EvalFile"], str(network.resolve()))
            self.assertEqual(options["Use NNUE"], "true")
            self.assertTrue(Path(presets[0]["path"]).is_file())
            self.assertTrue((gui / "public/augmentchess_engine_presets.json").is_file())

if __name__ == "__main__":
    unittest.main()
