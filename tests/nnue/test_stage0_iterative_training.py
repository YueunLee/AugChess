from __future__ import annotations

import ast
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/run_stage0_iterative_training.sh"
WRAPPER = ROOT / "scripts/run_stage0_training_pipeline.sh"
TRAINER = ROOT / "scripts/train_stage0_nnue.sh"
DATA_GENERATOR = ROOT / "scripts/generate_stage0_nnue_data.sh"
SELECTOR = ROOT / "scripts/select_stage0_best_checkpoint.py"
EVALUATOR = ROOT / "scripts/evaluate_stage0_nnue_targets.py"
SETUP = ROOT / "scripts/setup_stage0_nnue.sh"
CODEC_CHECKER = ROOT / "tools/extend_nnue_piece_types.py"
VENDORED_TRAINER = ROOT / "vendor/variant-nnue-pytorch"
VENDORED_TOOLS = ROOT / "vendor/variant-nnue-tools"
PYTHON_SCRIPTS = (
    ROOT / "scripts/generate_stage0_layout_books.py",
    ROOT / "scripts/check_epd_split.py",
    ROOT / "scripts/evaluate_stage0_nnue_targets.py",
    ROOT / "scripts/select_stage0_best_checkpoint.py",
    CODEC_CHECKER,
)


class Stage0IterativeTrainingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8")
        cls.wrapper = WRAPPER.read_text(encoding="utf-8")
        cls.trainer = TRAINER.read_text(encoding="utf-8")
        cls.data_generator = DATA_GENERATOR.read_text(encoding="utf-8")
        cls.selector = SELECTOR.read_text(encoding="utf-8")
        cls.evaluator = EVALUATOR.read_text(encoding="utf-8")
        cls.setup = SETUP.read_text(encoding="utf-8")
        cls.vendored_train = (VENDORED_TRAINER / "train.py").read_text(encoding="utf-8")
        cls.vendored_decoder = (VENDORED_TRAINER / "lib/nnue_training_data_formats.h").read_text(encoding="utf-8")
        cls.vendored_generator = (VENDORED_TOOLS / "src/tools/training_data_generator.cpp").read_text(encoding="utf-8")
        cls.vendored_packer = (VENDORED_TOOLS / "src/tools/sfen_packer.cpp").read_text(encoding="utf-8")
        cls.vendored_uci = (VENDORED_TOOLS / "src/uci.cpp").read_text(encoding="utf-8")

    def test_shell_and_python_syntax(self):
        for path in (SCRIPT, WRAPPER, TRAINER, SETUP, DATA_GENERATOR):
            subprocess.run(["bash", "-n", str(path)], check=True)
        for path in PYTHON_SCRIPTS:
            ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

    def test_six_generations_and_fixed_lambda(self):
        self.assertIn("readonly TARGET_GENERATION=5 TRAIN_LAMBDA=0.5 PIPELINE_SCHEMA=3", self.source)
        self.assertIn("for ((g=COMPLETED+1; g<=TARGET_GENERATION; g++))", self.source)
        self.assertIn('LAMBDA="$TRAIN_LAMBDA"', self.source)
        self.assertIn('LAMBDA="${LAMBDA:-0.5}"', self.trainer)
        self.assertIn("value+0 != 0.5", self.trainer)

    def test_train_and_validation_layouts_are_disjoint(self):
        self.assertIn('TRAIN_LAYOUTS="${TRAIN_LAYOUTS:-256}"', self.source)
        self.assertIn('VALIDATION_LAYOUTS="${VALIDATION_LAYOUTS:-64}"', self.source)
        self.assertIn("--mode validation-only", self.source)
        self.assertIn("--mode train-only", self.source)
        self.assertIn("--exclude-book", self.source)
        self.assertIn("LAYOUT_SPLIT_MODE=disjoint", self.source)
        self.assertIn('LAYOUT_SPLIT_MODE="${LAYOUT_SPLIT_MODE:-disjoint}"', self.data_generator)
        self.assertIn("VALIDATION_BOOK", self.source)
        self.assertNotIn("OOD_VAL_COUNT", self.source)
        self.assertNotIn("ood_data", self.source)

    def test_validation_layouts_are_fixed_and_train_layouts_change_per_generation(self):
        self.assertIn('VALIDATION_BOOK="$VALIDATION_LAYOUT_DIR/validation.epd"', self.source)
        self.assertIn('"$tag-train-layouts"', self.source)
        self.assertIn('seed=', self.source)
        self.assertIn('layout="$LAYOUT_BASE/gen$g"', self.source)
        self.assertIn("validation layout set is fixed for this run", self.source)

    def test_gen0_classical_and_scratch(self):
        self.assertIn("use_nnue=false", self.source)
        self.assertIn('from_net="$PARENT_NET"', self.source)
        self.assertIn('COMPLETED=-1 PARENT_NAME=none PARENT_NET=""', self.source)

    def test_next_generation_uses_parent(self):
        self.assertIn('use_nnue=true parent_sha="$(sha "$PARENT_NET")" eval_file="$PARENT_NET"', self.source)
        self.assertIn('RESUME_FROM_NET="$from_net"', self.source)
        self.assertIn('PARENT_NET="$candidate"', self.source)

    def test_resume_hashes_and_no_strength_gate(self):
        self.assertIn("STAGE0_ITERATIVE_RUN_ID", self.source)
        self.assertIn("parent_network_sha256", self.source)
        self.assertIn("search_eval_sha256", self.source)
        self.assertIn("sha256sum -c", self.source)
        self.assertIn('"strength_comparisons_performed":0', self.source)
        self.assertIn("pipeline_schema", self.source)
        self.assertIn("validation_layout_book_sha256", self.source)
        self.assertIn("Fixed validation layout book SHA-256 differs", self.source)
        self.assertIn('["mode"]', self.source)

    def test_validate_only_after_final_epoch_and_select_final_checkpoint(self):
        self.assertIn("VALIDATE_EVERY_N_EPOCHS=0", self.source)
        self.assertIn("--only-validation", self.source)
        self.assertIn('NNUE_VALIDATE_EVERY_N_EPOCHS="$VALIDATE_EVERY_N_EPOCHS"', self.trainer)
        self.assertIn("validation_interval_epochs=$VALIDATE_EVERY_N_EPOCHS", self.trainer)
        self.assertIn("limit_val_batches", self.vendored_train)
        self.assertIn("trainer.save_checkpoint(os.path.join(logdir, \"final_epoch.ckpt\"))", self.vendored_train)
        self.assertIn("final_validation_after_training=true", self.trainer)
        self.assertIn("final_epoch.ckpt", self.selector)
        self.assertIn("max(checkpoints", self.selector)
        self.assertIn("final checkpoint", self.selector)
        self.assertIn("--only-validation", self.evaluator)
        self.assertIn("if not args.only_validation:", self.evaluator)

    def test_generator_optimization_and_profiling_are_vendored(self):
        self.assertNotIn("patch_stage0_dependencies.py", self.setup)
        self.assertIn("reuse_root_multipv", self.vendored_generator)
        self.assertIn("multipv_reused_calls", self.vendored_generator)
        self.assertIn("root_search_integrated_multipv_detail", self.vendored_generator)
        self.assertIn("root_search_single_detail", self.vendored_generator)
        self.assertIn("[stage0-profile]", self.vendored_generator)
        self.assertIn("eval_diff_filter", self.vendored_generator)
        self.assertIn("sfen_flush wall_ms", self.vendored_generator)
        self.assertIn("piece_type_code_bits", self.vendored_packer)
        self.assertIn("pieceTypeCodeBits", self.vendored_uci)

    def test_generator_resource_and_random_multipv_settings_are_recorded(self):
        self.assertIn('GENERATOR_THREADS="${GENERATOR_THREADS:-20}"', self.source)
        self.assertIn('GENERATOR_HASH_MB="${GENERATOR_HASH_MB:-1024}"', self.source)
        self.assertIn('DEPTH="${DEPTH:-6}" BATCH_SIZE="${BATCH_SIZE:-2048}"', self.source)
        self.assertIn('DEPTH="${DEPTH:-6}"', self.data_generator)
        self.assertIn('THREADS="${THREADS:-${GENERATOR_THREADS:-20}}"', self.data_generator)
        self.assertIn('HASH_MB="${GENERATOR_HASH_MB:-1024}"', self.data_generator)
        self.assertIn('RANDOM_MULTIPV_COUNT="${RANDOM_MULTIPV_COUNT:-4}"', self.data_generator)
        self.assertIn('RANDOM_MULTIPV_DEPTH="${RANDOM_MULTIPV_DEPTH:-$DEPTH}"', self.data_generator)
        self.assertIn('setoption name Hash value $HASH_MB', self.data_generator)
        self.assertIn('random_multi_pv_depth $RANDOM_MULTIPV_DEPTH', self.data_generator)
        self.assertIn('hash_mb=$HASH_MB', self.data_generator)
        self.assertIn('random_multi_pv_depth=$RANDOM_MULTIPV_DEPTH', self.data_generator)
        self.assertIn('random_move_count=$RANDOM_MOVE_COUNT', self.data_generator)
        self.assertIn('random_multi_pv=$RANDOM_MULTIPV_COUNT', self.data_generator)
        self.assertNotIn("random_move_count=8\nrandom_multi_pv=4", self.data_generator)
        self.assertIn('"generator_hash_mb":int(gen_hash)', self.source)
        self.assertIn('"random_multipv_depth":int(multipv_depth)', self.source)
        self.assertIn('EXPERIMENT_SEED_TAG="${STAGE0_EXPERIMENT_SEED_TAG:-$RUN_ID}"', self.source)
        self.assertIn('"experiment_seed_tag":experiment_seed_tag', self.source)

    def test_benchmark_only_artifacts_are_removed(self):
        obsolete = (
            ROOT / "scripts/benchmark_stage0_generator.sh",
            ROOT / "scripts/benchmark_stage0_final.sh",
            ROOT / "scripts/benchmark_stage0_fixed_depth.py",
            ROOT / "scripts/analyze_stage0_training_bin.py",
            ROOT / "tests/nnue/test_stage0_bin_analyzer.py",
        )
        for path in obsolete:
            with self.subTest(path=path.name):
                self.assertFalse(path.exists())

    def test_tensor_core_matmul_precision_defaults_to_high_and_is_recorded(self):
        self.assertIn('MATMUL_PRECISION="${NNUE_FLOAT32_MATMUL_PRECISION:-high}"', self.trainer)
        self.assertIn('float32_matmul_precision=$MATMUL_PRECISION', self.trainer)
        self.assertIn('NNUE_FLOAT32_MATMUL_PRECISION="$MATMUL_PRECISION"', self.trainer)
        self.assertIn('os.environ.get("NNUE_FLOAT32_MATMUL_PRECISION", "high")', self.vendored_train)
        self.assertIn("torch.set_float32_matmul_precision(matmul_precision)", self.vendored_train)

    def test_vendored_dependency_revisions_are_recorded_consistently(self):
        import re

        for path in (
            ROOT / "engine/UPSTREAM.md",
            ROOT / "vendor/variant-nnue-tools/UPSTREAM.md",
            ROOT / "vendor/variant-nnue-pytorch/UPSTREAM.md",
        ):
            content = path.read_text(encoding="utf-8")
            self.assertRegex(
                content,
                r"(?m)^- Vendored source revision: `[0-9a-f]{40}`$",
                msg=f"Missing canonical vendored revision metadata in {path}",
            )
        self.assertIn("Could not read vendored dependency revisions.", self.trainer)

    def test_training_entrypoint_uses_staged_vendored_dependencies_without_patching(self):
        self.assertNotIn("patch_stage0_dependencies.py", self.trainer)
        self.assertNotIn('"$TOOLS_DIR/.git"', self.trainer)
        self.assertNotIn('"$TRAINER_DIR/.git"', self.trainer)
        self.assertIn("build/vendor/variant-nnue-tools", self.trainer)
        self.assertIn("build/vendor/variant-nnue-pytorch", self.trainer)
        self.assertNotIn("git clone", self.setup)
        self.assertIn('vendor/variant-nnue-tools', self.setup)
        self.assertIn('vendor/variant-nnue-pytorch', self.setup)
        self.assertIn("ENCODED_PIECE_TYPES", self.vendored_decoder)
        self.assertIn("PIECE_TYPE_CODE_BITS", self.vendored_decoder)
        self.assertIn("NNUE_FLOAT32_MATMUL_PRECISION", self.vendored_train)

    def test_legacy_entrypoint(self):
        self.assertIn("run_stage0_iterative_training.sh", self.wrapper)


if __name__ == "__main__":
    unittest.main(verbosity=2)
