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
BENCHMARK = ROOT / "scripts/benchmark_stage0_generator.sh"
FINAL_BENCHMARK = ROOT / "scripts/benchmark_stage0_final.sh"
BIN_ANALYZER = ROOT / "scripts/analyze_stage0_training_bin.py"
FIXED_DEPTH_BENCHMARK = ROOT / "scripts/benchmark_stage0_fixed_depth.py"
PATCHER = ROOT / "tools/patch_stage0_dependencies.py"
PYTHON_SCRIPTS = (
    ROOT / "scripts/generate_stage0_layout_books.py",
    ROOT / "scripts/check_epd_split.py",
    ROOT / "scripts/evaluate_stage0_nnue_targets.py",
    ROOT / "scripts/select_stage0_best_checkpoint.py",
    BIN_ANALYZER,
    FIXED_DEPTH_BENCHMARK,
    PATCHER,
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
        cls.benchmark = BENCHMARK.read_text(encoding="utf-8")
        cls.patcher = PATCHER.read_text(encoding="utf-8")

    def test_shell_and_python_syntax(self):
        for path in (SCRIPT, WRAPPER, TRAINER, SETUP, DATA_GENERATOR, BENCHMARK, FINAL_BENCHMARK):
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
        self.assertIn("limit_val_batches", self.patcher)
        self.assertIn("trainer.save_checkpoint(os.path.join(logdir, \"final_epoch.ckpt\"))", self.patcher)
        self.assertIn("final_validation_after_training=true", self.trainer)
        self.assertIn("final_epoch.ckpt", self.selector)
        self.assertIn("max(checkpoints", self.selector)
        self.assertIn("final checkpoint", self.selector)
        self.assertIn("--only-validation", self.evaluator)
        self.assertIn("if not args.only_validation:", self.evaluator)

    def test_generator_optimization_and_profiling_are_applied_during_setup(self):
        self.assertIn("patch_stage0_dependencies.py", self.setup)
        self.assertIn("reuse_root_multipv", self.patcher)
        self.assertIn("multipv_reused_calls", self.patcher)
        self.assertIn("root_search_integrated_multipv_detail", self.patcher)
        self.assertIn("root_search_single_detail", self.patcher)
        self.assertIn("[stage0-profile]", self.patcher)
        self.assertIn("eval_diff_filter", self.patcher)
        self.assertIn("sfen_flush wall_ms", self.patcher)
        self.assertIn("NNUE_VALIDATE_EVERY_N_EPOCHS", self.patcher)

    def test_generator_resource_and_random_multipv_settings_are_recorded(self):
        self.assertIn('GENERATOR_THREADS="${GENERATOR_THREADS:-20}"', self.source)
        self.assertIn('GENERATOR_HASH_MB="${GENERATOR_HASH_MB:-1024}"', self.source)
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

    def test_generator_benchmark_is_standalone_and_minimal(self):
        self.assertIn('MODE="${1:-smoke}"', self.benchmark)
        self.assertIn('case "$MODE" in smoke|resources|multipv|depth)', self.benchmark)
        self.assertIn('COUNT="${BENCH_COUNT:-10000}"', self.benchmark)
        self.assertIn('THREAD_LIST="${BENCH_THREADS:-8,20,40}"', self.benchmark)
        self.assertIn('BASE_HASH_MB="${BENCH_HASH_MB:-1024}"', self.benchmark)
        self.assertIn('COMPARE_HASH_MB="${BENCH_COMPARE_HASH_MB:-16}"', self.benchmark)
        self.assertIn('MULTIPV_DEPTH="${BENCH_MULTIPV_DEPTH:-$DEPTH}"', self.benchmark)
        self.assertIn('MULTIPV_REPEATS="${BENCH_MULTIPV_REPEATS:-3}"', self.benchmark)
        self.assertIn('[[ "$MULTIPV_DEPTH" -eq "$DEPTH" ]]', self.benchmark)
        self.assertIn('candidate_order=(4 2)', self.benchmark)
        self.assertIn('candidate_order=(2 4)', self.benchmark)
        self.assertIn('trial_seed="${SEED}-pair${rep}"', self.benchmark)
        self.assertIn('multipv_pair${rep}_n${multipv_count}', self.benchmark)
        self.assertIn('random_multi_pv $multipv_count', self.benchmark)
        self.assertIn('DEPTH_HIGH="${BENCH_DEPTH_HIGH:-$DEPTH}"', self.benchmark)
        self.assertIn('trial_depth="${7:-$DEPTH}"', self.benchmark)
        self.assertIn('depth_pair${rep}_d${trial_depth}', self.benchmark)
        self.assertIn('run_trial "depth_pair${rep}_d${trial_depth}"', self.benchmark)
        self.assertIn('"$trial_seed" "$digest"', self.benchmark)
        result_format = next(line for line in self.benchmark.splitlines() if "printf '%s" in line)
        self.assertEqual(result_format.count("%s"), 14)
        header_format = next(line for line in self.benchmark.splitlines() if "printf 'label" in line)
        self.assertEqual(header_format.count(r"\\t"), 13)
        self.assertEqual(header_format.count(r"\\\\t"), 0)
        self.assertIn(r"\\n'", header_format)
        self.assertIn('run_trial "smoke_t${SELECTED_THREADS}_h${BASE_HASH_MB}"', self.benchmark)
        self.assertIn('run_trial "hash_compare_t${SELECTED_THREADS}_h${COMPARE_HASH_MB}"', self.benchmark)
        self.assertIn('generate_training_data', self.benchmark)
        self.assertIn('NNUE evaluation using', self.benchmark)
        self.assertNotIn('run_stage0_iterative_training.sh', self.benchmark)
        self.assertNotIn('train_stage0_nnue.sh', self.benchmark)
        self.assertIn('[stage0-profile]', self.benchmark)
        self.assertIn('positions_per_second', self.benchmark)
        self.assertIn('max_rss_kb', self.benchmark)
        self.assertIn('/sys/fs/cgroup/cpu.max', self.benchmark)
        self.assertIn('/sys/fs/cgroup/memory.max', self.benchmark)
        self.assertIn('BENCH_NUMA_MODE', self.benchmark)
        self.assertIn('numactl --interleave=all', self.benchmark)
        self.assertIn('%M %P', self.benchmark)

    def test_one_shot_final_benchmark_only_runs_generation_measurements(self):
        self.assertIn("benchmark_stage0_generator.sh resources", FINAL_BENCHMARK.read_text(encoding="utf-8"))
        final_source = FINAL_BENCHMARK.read_text(encoding="utf-8")
        self.assertIn("benchmark_stage0_generator.sh depth", final_source)
        self.assertIn("benchmark_stage0_fixed_depth.py", final_source)
        self.assertIn("analyze_stage0_training_bin.py", final_source)
        self.assertIn("SEARCH_USE_NNUE=true", final_source)
        self.assertIn("SEARCH_USE_NNUE=false", final_source)
        self.assertIn('candidate_net="training_data/stage0/iterative/$BOOK_RUN_ID/gen$candidate_generation-data/augmentchess-stage0.nnue"', final_source)
        self.assertIn("TARGET_EVAL_GENERATION=0", final_source)
        self.assertIn('BOOK_RUN_ID="${BASH_REMATCH[1]}"', final_source)
        self.assertIn('TARGET_EVAL_GENERATION=$((BOOK_GENERATION - 1))', final_source)
        self.assertIn('NNUE_EVALUATOR_GENERATION', final_source)
        self.assertIn('NNUE_EVALUATOR_MATCH="matched_parent_generation"', final_source)
        self.assertIn('NNUE_EVALUATOR_MATCH="latest_global_fallback"', final_source)
        self.assertIn('BOOK="${BOOK#"$ROOT/"}"', final_source)
        self.assertIn('NNUE_FILE="${NNUE_FILE#"$ROOT/"}"', final_source)
        self.assertIn('FIXED_POSITIONS="${STAGE0_FINAL_FIXED_POSITIONS:-64}"', final_source)
        self.assertIn("nnue_training_runs=0", final_source)
        self.assertIn("nnue_evaluator_generation=$NNUE_EVALUATOR_GENERATION", final_source)
        self.assertIn("gen0_to_gen5_training_runs=0", final_source)
        self.assertNotIn("run_stage0_iterative_training.sh", final_source)
        self.assertNotIn("train_stage0_nnue.sh", final_source)

    def test_packed_bin_analyzer_and_fixed_depth_benchmark_contract(self):
        self.assertIn("RECORD_BYTES = 72", self.patcher + BIN_ANALYZER.read_text(encoding="utf-8"))
        analyzer = BIN_ANALYZER.read_text(encoding="utf-8")
        self.assertIn("multipv_pair{pair}_n{count}", analyzer)
        self.assertIn("piece_count_total_variation", analyzer)
        self.assertIn("piece_type_presence_pct", analyzer)
        self.assertIn("result_total_variation_pp", analyzer)
        self.assertIn("common_position_bestmove_agreement_pct", analyzer)
        self.assertIn("common_position_score_mae_cp", analyzer)
        self.assertIn("common_position_result_agreement_pct", analyzer)
        fixed = FIXED_DEPTH_BENCHMARK.read_text(encoding="utf-8")
        self.assertIn("go depth", fixed)
        self.assertIn("setoption name EnableTranspositionTable value true", fixed)
        self.assertIn("setoption name UCI_AnalyseMode value false", fixed)
        self.assertIn("setoption name UCI_LimitStrength value false", fixed)
        self.assertIn("bestmove_agreement_pct", fixed)
        self.assertIn("score_mae_depth8_vs_depth6_cp", fixed)
        self.assertIn("MULTIPV_RE", fixed)
        self.assertIn("if multipv_rank != 1:", fixed)
        self.assertIn("for multipv in (1, 4):", fixed)
        self.assertIn('setoption name MultiPV value {multipv}', fixed)
        self.assertIn("NNUE was requested but engine did not confirm NNUE activation", fixed)
        self.assertIn('self.send("go depth 2")', fixed)
        self.assertIn('if line.startswith("bestmove "):', fixed)
        self.assertIn('Last engine output:', fixed)
        self.assertNotIn('self.send("eval")', fixed)

    def test_legacy_entrypoint(self):
        self.assertIn("run_stage0_iterative_training.sh", self.wrapper)


if __name__ == "__main__":
    unittest.main(verbosity=2)
