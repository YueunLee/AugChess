import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SETUP = ROOT / "scripts" / "setup_fairyground_m1.sh"
RUN = ROOT / "scripts" / "run_fairyground_m1.sh"
START = ROOT / "scripts" / "start_fairyground_m1.sh"
STOP = ROOT / "scripts" / "stop_fairyground_m1.sh"
WIN_DIR = ROOT / "deploy" / "windows"
WIN_OPEN = WIN_DIR / "open_fairyground.ps1"
WIN_CLOSE = WIN_DIR / "close_fairyground.ps1"
WIN_OPEN_CMD = WIN_DIR / "open_fairyground.cmd"
WIN_CLOSE_CMD = WIN_DIR / "close_fairyground.cmd"
DOC = ROOT / "docs" / "fairyground_m1_gui_ko.md"
COMPOSE_EXAMPLE = ROOT / "deploy" / "compose.fairyground-ports.override.yaml.example"


class FairygroundM1GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.setup = SETUP.read_text(encoding="utf-8")
        cls.run = RUN.read_text(encoding="utf-8")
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
        self.assertIn('exec "$ENGINE_BIN" load "$VARIANT_CONFIG"', self.run)

    def test_runner_uses_gen20_network_default(self):
        self.assertIn("gen20-data/augmentchess-m1.nnue", self.run)
        self.assertIn("M1_GEN20_NET", self.run)
        self.assertIn('GEN20_NET_REL="${GEN20_NET_INPUT#"$ROOT"/}"', self.run)
        self.assertIn('GEN20_NET_ABS="$ROOT/$GEN20_NET_REL"', self.run)
        self.assertIn('verify_m1_nnue_file.sh" "$GEN20_NET_REL"', self.run)

    def test_runner_checks_configured_bind_host_before_start(self):
        self.assertIn("FAIRYGROUND_BIND_HOST", self.run)
        self.assertIn("IMPORTANT: publish Docker host ports 5015/5016 on 127.0.0.1 only.", self.run)
        self.assertIn("exec node server.js", self.run)

    def test_guide_has_secure_tunnel_and_engine_options(self):
        self.assertIn("open_fairyground.cmd", self.doc)
        self.assertIn("close_fairyground.cmd", self.doc)
        self.assertIn("FAIRYGROUND_BIND_HOST=0.0.0.0 bash scripts/start_fairyground_m1.sh", self.doc)
        self.assertIn("LocalForward 5015 127.0.0.1:5015", self.doc)
        self.assertIn("LocalForward 5016 127.0.0.1:5016", self.doc)
        self.assertIn("127.0.0.1:5015:5015", self.doc)
        self.assertIn("127.0.0.1:5016:5016", self.doc)
        self.assertIn("FAIRYGROUND_BIND_HOST=0.0.0.0", self.doc)
        self.assertIn("EvalFile", self.doc)
        self.assertIn("Use NNUE", self.doc)
        self.assertIn("Load As 1st Engine", self.doc)
        self.assertIn("Load As 2nd Engine", self.doc)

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
        self.assertIn("kill -TERM", self.stop)
        self.assertIn("node server.js", self.stop)

    def test_windows_double_click_launcher_manages_only_its_tunnel(self):
        self.assertIn("augchess-fairyground", self.win_open)
        self.assertIn("BatchMode=yes", self.win_open)
        self.assertIn('"-N"', self.win_open)
        self.assertIn('LocalForward 5015 127.0.0.1:5015', self.doc)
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
