import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SETUP = ROOT / "scripts" / "setup_fairyground_m1.sh"
RUN = ROOT / "scripts" / "run_fairyground_m1.sh"
DOC = ROOT / "docs" / "fairyground_m1_gui_ko.md"
COMPOSE_EXAMPLE = ROOT / "deploy" / "compose.fairyground-ports.override.yaml.example"


class FairygroundM1GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.setup = SETUP.read_text(encoding="utf-8")
        cls.run = RUN.read_text(encoding="utf-8")
        cls.doc = DOC.read_text(encoding="utf-8")
        cls.compose_example = COMPOSE_EXAMPLE.read_text(encoding="utf-8")

    def test_shell_scripts_parse(self):
        subprocess.run(["bash", "-n", str(SETUP)], check=True)
        subprocess.run(["bash", "-n", str(RUN)], check=True)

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
        self.assertIn("ssh -N augchess-fairyground", self.doc)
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


if __name__ == "__main__":
    unittest.main()
