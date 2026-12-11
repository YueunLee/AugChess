import importlib.util
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SETUP = ROOT / "scripts" / "setup_fairyground_m1.sh"
RUN = ROOT / "scripts" / "run_fairyground_m1.sh"
PATCH_UI = ROOT / "scripts" / "patch_fairyground_m1_ui.py"
START = ROOT / "scripts" / "start_fairyground_m1.sh"
STOP = ROOT / "scripts" / "stop_fairyground_m1.sh"
WIN_DIR = ROOT / "deploy" / "windows"
WIN_OPEN = WIN_DIR / "open_fairyground.ps1"
WIN_CLOSE = WIN_DIR / "close_fairyground.ps1"
WIN_OPEN_CMD = WIN_DIR / "open_fairyground.cmd"
WIN_CLOSE_CMD = WIN_DIR / "close_fairyground.cmd"
DOC = ROOT / "docs" / "fairyground_m1_gui_ko.md"
COMPOSE_EXAMPLE = ROOT / "deploy" / "compose.fairyground-ports.override.yaml.example"
PIECE_ASSET_ZIP = ROOT / "assets" / "augmentchess_m1_piece_assets.zip"


class FairygroundM1GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.setup = SETUP.read_text(encoding="utf-8")
        cls.run_script = RUN.read_text(encoding="utf-8")
        cls.patch_ui = PATCH_UI.read_text(encoding="utf-8")
        cls.start = START.read_text(encoding="utf-8")
        cls.stop = STOP.read_text(encoding="utf-8")
        cls.win_open = WIN_OPEN.read_text(encoding="utf-8")
        cls.win_close = WIN_CLOSE.read_text(encoding="utf-8")
        cls.win_open_cmd = WIN_OPEN_CMD.read_text(encoding="utf-8")
        cls.win_close_cmd = WIN_CLOSE_CMD.read_text(encoding="utf-8")
        cls.doc = DOC.read_text(encoding="utf-8")
        cls.compose_example = COMPOSE_EXAMPLE.read_text(encoding="utf-8")

    def test_shell_scripts_parse(self):
        subprocess.run(["bash", "-n", str(SETUP)], check=True)
        subprocess.run(["bash", "-n", str(RUN)], check=True)
        subprocess.run(["bash", "-n", str(START)], check=True)
        subprocess.run(["bash", "-n", str(STOP)], check=True)
        subprocess.run(["python3", "-m", "py_compile", str(PATCH_UI)], check=True)

    def test_fairyground_commit_is_pinned(self):
        self.assertIn("dee73aeb6b5d7ad84894e0eb19996b05a135ecb9", self.setup)

    def test_setup_supports_safe_container_bind_hosts(self):
        self.assertIn("FAIRYGROUND_BIND_HOST", self.setup)
        self.assertIn("127.0.0.1|0.0.0.0", self.setup)
        self.assertIn("bind_host = sys.argv[2]", self.setup)
        self.assertIn("app.listen(port", self.setup)
        self.assertIn("WebSocketServer", self.setup)
        self.assertIn("npm ci --no-audit --no-fund", self.setup)
        self.assertIn("NODE_MAJOR", self.setup)
        self.assertIn('-ge 18', self.setup)
        self.assertIn("npm run build", self.setup)

    def test_engine_wrapper_loads_m1_variant_before_uci(self):
        self.assertIn('exec "$ENGINE_BIN" load "$VARIANT_CONFIG"', self.run_script)

    def test_runner_uses_gen20_network_default(self):
        self.assertIn("gen20-data/augmentchess-m1.nnue", self.run_script)
        self.assertIn("M1_GEN20_NET", self.run_script)
        self.assertIn('GEN20_NET_REL="${GEN20_NET_INPUT#"$ROOT"/}"', self.run_script)
        self.assertIn('GEN20_NET_ABS="$ROOT/$GEN20_NET_REL"', self.run_script)
        self.assertIn('verify_m1_nnue_file.sh" "$GEN20_NET_REL"', self.run_script)

    def test_runner_checks_configured_bind_host_before_start(self):
        self.assertIn("FAIRYGROUND_BIND_HOST", self.run_script)
        self.assertIn("keep ports private; forward 5015/5016 through SSH", self.run_script)
        self.assertIn("exec node server.js", self.run_script)

    def test_setup_applies_source_and_public_m1_ui_patches(self):
        self.assertIn('patch_fairyground_m1_ui.py', self.setup)
        self.assertIn('--stage source', self.setup)
        self.assertIn('--stage public', self.setup)
        self.assertIn('m1PieceNames', self.patch_ui)
        self.assertEqual(self.patch_ui.count('    new_autoload = """'), 1)
        self.assertIn('loadIniIntoEngine', self.patch_ui)
        self.assertIn('augmentchess_m1_nnue.ini', self.patch_ui)
        self.assertNotIn('augmentchess-m1|merida,letters|', self.patch_ui)
        self.assertIn('theme-piece-merida.css', self.patch_ui)
        self.assertIn('theme-piece-augmentchessm1.css', self.patch_ui)
        self.assertIn('augmentchess-m1|augmentchessm1|', self.patch_ui)
        self.assertNotIn('augmentchess-m1|merida,augmentchessm1|', self.patch_ui)
        self.assertIn('generate_m1_piece_theme_css(merida_css_path.read_text', self.patch_ui)
        self.assertIn('zipfile.ZipFile', self.patch_ui)
        self.assertIn('assets/pieces/{filename}', self.patch_ui)
        self.assertIn('--piece-assets-zip', self.setup)
        self.assertIn('assets/augmentchess_m1_piece_assets.zip', self.setup)
        self.assertIn('assets/fairyground_m1_piece_assets.zip', self.setup)
        self.assertIn('FAIRYGROUND_M1_PIECE_ASSETS_ZIP', self.setup)
        self.assertIn('git pull --ff-only origin main', self.setup)
        self.assertIn('theme-piece-augmentchessm1.css', self.setup)
        self.assertIn('Expected 24 black/white M1 piece images', self.setup)
        self.assertIn('for standard_piece in k q r b n p', self.setup)
        self.assertIn('for piece_color in white black', self.setup)
        self.assertIn('augmentchess-m1|augmentchessm1|', self.setup)
        self.assertIn('patch_ffish_ready', self.patch_ui)
        self.assertIn('fairyground-ffish-ready', self.patch_ui)
        self.assertIn('fairyground-variant-system-ready', self.patch_ui)
        self.assertIn('waitForFfishReady', self.patch_ui)
        self.assertIn('waitForVariantSystemReady', self.patch_ui)
        self.assertIn('isLoadedVariant("augmentchess-m1")', self.patch_ui)
        self.assertIn('selectVariant("augmentchess-m1")', self.patch_ui)
        self.assertIn('Cannot initialize the AugChess M1 variant:', self.patch_ui)
        self.assertIn('fairyground-ffish-ready', self.setup)
        self.assertIn('fairyground-variant-system-ready', self.setup)

    def test_repository_contains_the_exact_m1_piece_archive(self):
        self.assertTrue(PIECE_ASSET_ZIP.is_file())
        with zipfile.ZipFile(PIECE_ASSET_ZIP) as archive:
            names = set(archive.namelist())
        expected = {
            f"{side}_{asset}.{extension}"
            for asset, extension in (
                ("chancellor", "svg"), ("archbishop", "svg"),
                ("alibaba", "svg"), ("amazon", "svg"), ("camel", "svg"),
                ("grasshopper", "webp"), ("man", "svg"),
                ("knightmaster", "svg"), ("alfil", "svg"),
                ("bat", "webp"), ("lobster", "webp"), ("squire", "webp"),
            )
            for side in ("b", "w")
        }
        self.assertEqual(names, expected)

    def test_m1_artwork_mapping_covers_all_twelve_pieces_and_both_sides(self):
        spec = importlib.util.spec_from_file_location("fairyground_m1_patch", PATCH_UI)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        self.assertEqual(len(module.M1_PIECE_ASSETS), 12)
        self.assertEqual(len(module.required_piece_asset_filenames()), 24)
        merida_css = "\n".join(
            f".merida .cg-wrap piece.{piece}-piece.{color} "
            "{ background-image: url('images/pieces/merida/example.svg'); }"
            for piece in ("k", "q", "r", "b", "n", "p")
            for color in ("white", "black")
        )
        css = module.generate_m1_piece_theme_css(merida_css)

        # The M1 selection must carry all ordinary pieces under the same theme class.
        self.assertNotIn(".merida", css)
        self.assertEqual(css.count("images/pieces/merida/example.svg"), 12)
        for piece in ("k", "q", "r", "b", "n", "p"):
            for color in ("white", "black"):
                self.assertIn(
                    f".augmentchessm1 .cg-wrap piece.{piece}-piece.{color}",
                    css,
                )

        # The 24 supplied M1 images are appended after Merida, overriding
        # any overlapping piece-letter rules from the inherited stylesheet.
        self.assertEqual(css.count("images/pieces/augmentchessm1/"), 24)
        for asset in (
            "chancellor", "archbishop", "alibaba", "amazon", "camel",
            "grasshopper", "man", "knightmaster", "alfil", "bat",
            "lobster", "squire",
        ):
            self.assertIn(asset, css)
        self.assertIn("w_alibaba.svg", css)
        self.assertIn("b_alibaba.svg", css)
        self.assertIn("w_squire.webp", css)
        self.assertIn("b_squire.webp", css)

    def test_installed_piece_assets_produce_one_complete_theme(self):
        spec = importlib.util.spec_from_file_location("fairyground_m1_patch", PATCH_UI)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        merida_css = "\n".join(
            f".merida .cg-wrap piece.{piece}-piece.{color} "
            "{ background-image: url('images/pieces/merida/example.svg'); }"
            for piece in ("k", "q", "r", "b", "n", "p")
            for color in ("white", "black")
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            public_dir = Path(temporary_directory) / "public"
            assets_dir = public_dir / "assets"
            assets_dir.mkdir(parents=True)
            (assets_dir / "theme-piece-merida.css").write_text(
                merida_css, encoding="utf-8"
            )

            module.install_m1_piece_assets(public_dir, PIECE_ASSET_ZIP)

            image_dir = assets_dir / "images" / "pieces" / "augmentchessm1"
            self.assertEqual(
                {path.name for path in image_dir.iterdir() if path.is_file()},
                set(module.required_piece_asset_filenames()),
            )
            css_path = assets_dir / "theme-piece-augmentchessm1.css"
            self.assertTrue(css_path.is_file())
            css = css_path.read_text(encoding="utf-8")

            self.assertNotIn(".merida", css)
            self.assertEqual(css.count("images/pieces/merida/example.svg"), 12)
            self.assertEqual(css.count("images/pieces/augmentchessm1/"), 24)
            for piece in ("k", "q", "r", "b", "n", "p"):
                for color in ("white", "black"):
                    self.assertIn(
                        f".augmentchessm1 .cg-wrap piece.{piece}-piece.{color}",
                        css,
                    )

            # M1 rules occur after the inherited Merida rules, so they win
            # when an M1 FEN letter overlaps an orthodox theme letter.
            merida_rule = css.index("images/pieces/merida/example.svg")
            m1_rule = css.index("images/pieces/augmentchessm1/w_chancellor.svg")
            self.assertGreater(m1_rule, merida_rule)

    def test_guide_has_m1_setup_and_gen20_game_flow(self):
        self.assertIn('AugChess M1', self.doc)
        self.assertIn('assets/augmentchess_m1_piece_assets.zip', self.doc)
        self.assertIn('별도로 전송하거나 복사할 필요가 없다', self.doc)
        self.assertIn('Board Setup', self.doc)
        self.assertIn('Continue from the current position', self.doc)
        self.assertIn('External engine', self.doc)
        self.assertIn('Load As 1st Engine', self.doc)
        self.assertIn('Load As 2nd Engine', self.doc)
        self.assertIn('augmentchess-m1-gen20', self.doc)
        self.assertIn('gen20-data/augmentchess-m1.nnue', self.doc)
        for piece in ['Chancellor', 'Archbishop', 'Eagle', 'Amazon', 'Camel',
                      'Grasshopper', 'Man', 'Knightmaster', 'Alfil', 'Bat',
                      'Lobster', 'Squire']:
            self.assertIn(piece, self.doc)

    def test_compose_override_publishes_only_on_host_loopback(self):
        self.assertIn("REPLACE_WITH_YOUR_EXISTING_COMPOSE_SERVICE:", self.compose_example)
        self.assertIn('published: "5015"', self.compose_example)
        self.assertIn('published: "5016"', self.compose_example)
        self.assertEqual(self.compose_example.count("host_ip: 127.0.0.1"), 2)
        self.assertNotIn("0.0.0.0", self.compose_example)

    def test_container_server_can_run_in_background(self):
        self.assertIn("nohup env FAIRYGROUND_BIND_HOST", self.start)
        self.assertIn("fairyground.pid", self.start)
        self.assertIn("fairyground.log", self.start)
        self.assertIn("/dev/tcp/127.0.0.1/5015", self.start)
        self.assertIn("/dev/tcp/127.0.0.1/5016", self.start)
        self.assertIn("Forward both ports through SSH to this container bridge IP", self.start)
        self.assertIn("kill -TERM", self.stop)
        self.assertIn("node server.js", self.stop)

    def test_windows_double_click_launcher_manages_only_its_tunnel(self):
        self.assertIn("augchess-fairyground", self.win_open)
        self.assertIn("BatchMode=yes", self.win_open)
        self.assertIn('"-N"', self.win_open)
        self.assertIn("5015", self.doc)
        self.assertIn("5016", self.doc)
        self.assertIn("Start-Process -FilePath $sshCommand.Source", self.win_open)
        self.assertIn("Invoke-WebRequest -Uri $Url", self.win_open)
        self.assertIn("Start-Process $Url", self.win_open)
        self.assertIn("fairyground-tunnel.json", self.win_open)
        self.assertIn("fairyground-tunnel.json", self.win_close)
        self.assertIn('CommandLine.Contains("-N")', self.win_close)
        self.assertIn("Stop-Process -Id $processId -Force", self.win_close)
        self.assertIn("open_fairyground.ps1", self.win_open_cmd)
        self.assertIn("close_fairyground.ps1", self.win_close_cmd)


if __name__ == "__main__":
    unittest.main()
