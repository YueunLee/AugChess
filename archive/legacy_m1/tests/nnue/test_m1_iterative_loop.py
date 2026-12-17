import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "run_m1_iterative_loop.sh"


class M1IterativeLoopPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8")

    def test_shell_script_parses(self):
        subprocess.run(["bash", "-n", str(SCRIPT)], check=True)

    def test_gen1_starts_from_existing_lambda_05_candidate(self):
        self.assertIn('GEN1_NET="$INITIAL_ROOT-lambda-ablation/lambda_0p5/augmentchess-m1.nnue"', self.source)
        self.assertIn('CHAMPION_NAME="Gen1_lambda05"', self.source)

    def test_target_is_gen20_and_loop_is_sequential(self):
        self.assertIn("readonly TARGET_GENERATION=20", self.source)
        self.assertIn('STOP_REASON="in_progress"', self.source)
        self.assertIn("for ((GENERATION=COMPLETED_GENERATION+1; GENERATION<=TARGET_GENERATION; GENERATION++))", self.source)

    def test_lambda_is_fixed_to_half(self):
        self.assertIn('readonly TRAIN_LAMBDA="0.50"', self.source)
        self.assertNotIn('readonly LAMBDA=', self.source)
        self.assertIn('M1_DATA_DIR="$DATA_DIR" LAMBDA="$TRAIN_LAMBDA" RESUME_FROM_NET="$CHAMPION_NET"', self.source)

    def test_previous_generation_produces_data_and_initializes_next_model(self):
        self.assertIn('SEARCH_EVAL_FILE="$CHAMPION_NET"', self.source)
        self.assertIn('RESUME_FROM_NET="$CHAMPION_NET"', self.source)
        self.assertIn('CHAMPION_NET="$CANDIDATE_NET"', self.source)

    def test_no_strength_matches_or_promotion_gates(self):
        self.assertNotIn("run_m1_uci_match.py", self.source)
        self.assertNotIn("promote_a", self.source)
        self.assertNotIn("promote_b", self.source)
        self.assertNotIn("MATCH_CI_LEVEL", self.source)
        self.assertIn('"strength_comparisons_performed": 0', self.source)

    def test_resume_uses_existing_run_summary(self):
        self.assertIn("M1_ITERATIVE_RUN_ID", self.source)
        self.assertIn('SUMMARY_FILE="$ROOT/$RUN_DIR/summary.json"', self.source)
        self.assertIn("continuing existing run", self.source)

    def test_resume_reuses_complete_layouts_and_datasets(self):
        self.assertIn("[resume] reusing existing layout books:", self.source)
        self.assertIn("[resume] reusing complete self-play dataset:", self.source)
        self.assertIn("[resume] reusing complete OOD dataset:", self.source)

    def test_calibration_evaluates_only_current_candidate(self):
        self.assertIn('--candidate "${GEN_NAME}=$CANDIDATE_NET"', self.source)
        self.assertNotIn('--candidate "champion=', self.source)


if __name__ == "__main__":
    unittest.main()
