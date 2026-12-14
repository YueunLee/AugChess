#!/usr/bin/env python3
"""Apply reproducible Stage 0 performance/training patches to pinned upstream tools."""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

TOOLS_COMMIT = "f638781c68c532180a791aa61f384721e9f00d19"
TRAINER_COMMIT = "bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6"


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one source anchor, found {count}")
    return source.replace(old, new, 1)


def head(path: Path) -> str:
    return subprocess.check_output(
        ["git", "-C", str(path), "rev-parse", "HEAD"], text=True
    ).strip()


def patch_generator(path: Path) -> None:
    source = path.read_text(encoding="utf-8-sig")
    if "[stage0-profile]" in source:
        print("[stage0-patch] generator already patched")
        return

    source = replace_once(
        source,
        "        Params params;\n\n        std::vector<PRNG> prngs;",
        """        Params params;

        struct ProfileCounters
        {
            std::atomic<uint64_t> eval_probe_ns{0}, eval_probe_calls{0};
            std::atomic<uint64_t> qsearch_ns{0}, qsearch_calls{0};
            std::atomic<uint64_t> root_search_ns{0}, root_search_calls{0};
            std::atomic<uint64_t> root_search_single_ns{0}, root_search_single_calls{0};
            std::atomic<uint64_t> root_search_multipv_ns{0}, root_search_multipv_calls{0};
            std::atomic<uint64_t> extra_multipv_ns{0}, extra_multipv_calls{0};
            std::atomic<uint64_t> output_ns{0}, output_calls{0};
            std::atomic<uint64_t> flush_ns{0};
            std::atomic<uint64_t> filter_positions_checked{0};
            std::atomic<uint64_t> eval_diff_rejected{0};
            std::atomic<uint64_t> multipv_reused_calls{0};
            std::atomic<uint64_t> random_move_trigger_calls{0};
        } profile;

        std::vector<PRNG> prngs;""",
        "generator profiling counters",
    )
    source = replace_once(
        source,
        """        optional<Move> choose_random_move(
            PRNG& prng,
            Position& pos,
            std::vector<uint8_t>& random_move_flag,
            int ply,
            int& random_move_c);""",
        """        bool should_choose_random_move(
            const std::vector<uint8_t>& random_move_flag,
            int ply,
            int random_move_c) const;

        optional<Move> choose_random_move(
            PRNG& prng,
            Position& pos,
            std::vector<uint8_t>& random_move_flag,
            int ply,
            int& random_move_c,
            bool reuse_root_moves);

        void report_profile() const;""",
        "generator method declarations",
    )
    source = replace_once(
        source,
        """        sfen_writer.flush();

        if (limit % REPORT_STATS_EVERY != 0)""",
        """        const auto flush_started = std::chrono::steady_clock::now();
        sfen_writer.flush();
        profile.flush_ns.fetch_add(
            std::chrono::duration_cast<std::chrono::nanoseconds>(
                std::chrono::steady_clock::now() - flush_started).count(),
            std::memory_order_relaxed);
        report_profile();

        if (limit % REPORT_STATS_EVERY != 0)""",
        "generator profile report call",
    )

    old_search_block = """                // Current search depth
                const int depth = params.search_depth_min + (int)prng.rand(params.search_depth_max - params.search_depth_min + 1);

                // Starting search calls init_for_search
                auto [eval_value, eval_pv] = Search::search(pos, pos.checkers() || pos.is_immediate_game_end() ? 0 : -1);
                auto [qsearch_value, qsearch_pv] = Search::search(pos, 0);
                auto [search_value, search_pv] = Search::search(pos, depth, 1, params.nodes);"""
    new_search_block = """                // Current search depth
                const int depth = params.search_depth_min + (int)prng.rand(params.search_depth_max - params.search_depth_min + 1);

                // Keep the eval-probe and qsearch filter semantics, but profile their costs.
                auto profile_started = std::chrono::steady_clock::now();
                auto [eval_value, eval_pv] = Search::search(pos, pos.checkers() || pos.is_immediate_game_end() ? 0 : -1);
                profile.eval_probe_ns.fetch_add(
                    std::chrono::duration_cast<std::chrono::nanoseconds>(
                        std::chrono::steady_clock::now() - profile_started).count(),
                    std::memory_order_relaxed);
                profile.eval_probe_calls.fetch_add(1, std::memory_order_relaxed);

                profile_started = std::chrono::steady_clock::now();
                auto [qsearch_value, qsearch_pv] = Search::search(pos, 0);
                profile.qsearch_ns.fetch_add(
                    std::chrono::duration_cast<std::chrono::nanoseconds>(
                        std::chrono::steady_clock::now() - profile_started).count(),
                    std::memory_order_relaxed);
                profile.qsearch_calls.fetch_add(1, std::memory_order_relaxed);

                // If this ply needs a random MultiPV move and its depth matches the
                // target depth, compute MultiPV once and reuse its rootMoves both
                // for the search target and for random candidate selection.
                const bool random_move_requested =
                    should_choose_random_move(random_move_flag, ply, actual_random_move_count);
                const bool reuse_root_multipv = random_move_requested
                    && params.random_multi_pv > 0
                    && params.random_multi_pv_depth == depth;
                const int root_multipv = reuse_root_multipv ? params.random_multi_pv : 1;
                if (random_move_requested)
                    profile.random_move_trigger_calls.fetch_add(1, std::memory_order_relaxed);

                profile_started = std::chrono::steady_clock::now();
                auto [search_value, search_pv] = Search::search(pos, depth, root_multipv, params.nodes);
                const uint64_t root_elapsed_ns =
                    std::chrono::duration_cast<std::chrono::nanoseconds>(
                        std::chrono::steady_clock::now() - profile_started).count();
                profile.root_search_ns.fetch_add(root_elapsed_ns, std::memory_order_relaxed);
                profile.root_search_calls.fetch_add(1, std::memory_order_relaxed);
                if (reuse_root_multipv)
                {
                    profile.root_search_multipv_ns.fetch_add(root_elapsed_ns, std::memory_order_relaxed);
                    profile.root_search_multipv_calls.fetch_add(1, std::memory_order_relaxed);
                    profile.multipv_reused_calls.fetch_add(1, std::memory_order_relaxed);
                }
                else
                {
                    profile.root_search_single_ns.fetch_add(root_elapsed_ns, std::memory_order_relaxed);
                    profile.root_search_single_calls.fetch_add(1, std::memory_order_relaxed);
                }"""
    source = replace_once(source, old_search_block, new_search_block, "single-pass root/MultiPV search")

    old_filter_block = """                if (ply >= params.write_minply && !was_seen_before(pos)
                    && !pos.checkers() && pos.nnue_applicable()
                    && std::abs(qsearch_value - eval_value) <= params.eval_diff_limit
                    && !(params.filter_captures && pos.capture(search_pv[0]))
                    && !(params.filter_checks && pos.gives_check(search_pv[0]))
                    && !(params.filter_promotions && (type_of(search_pv[0]) == PROMOTION || type_of(search_pv[0]) == PIECE_PROMOTION)))
                {"""
    new_filter_block = """                bool write_position = false;
                if (ply >= params.write_minply
                    && !was_seen_before(pos)
                    && !pos.checkers()
                    && pos.nnue_applicable())
                {
                    profile.filter_positions_checked.fetch_add(1, std::memory_order_relaxed);
                    const int eval_diff = std::abs(qsearch_value - eval_value);
                    if (eval_diff > params.eval_diff_limit)
                        profile.eval_diff_rejected.fetch_add(1, std::memory_order_relaxed);
                    write_position = eval_diff <= params.eval_diff_limit
                        && !(params.filter_captures && pos.capture(search_pv[0]))
                        && !(params.filter_checks && pos.gives_check(search_pv[0]))
                        && !(params.filter_promotions && (type_of(search_pv[0]) == PROMOTION || type_of(search_pv[0]) == PIECE_PROMOTION));
                }

                if (write_position)
                {"""
    source = replace_once(
        source, old_filter_block, new_filter_block, "position-filter profiling"
    )

    source = replace_once(
        source,
        "auto random_move = choose_random_move(prng, pos, random_move_flag, ply, actual_random_move_count);",
        "auto random_move = choose_random_move(prng, pos, random_move_flag, ply, actual_random_move_count, reuse_root_multipv);",
        "reuse root MultiPV candidates",
    )

    method_anchor = """    optional<Move> TrainingDataGenerator::choose_random_move(
        PRNG& prng,
        Position& pos,
        std::vector<uint8_t>& random_move_flag,
        int ply,
        int& random_move_c)
    {"""
    method_replacement = """    bool TrainingDataGenerator::should_choose_random_move(
        const std::vector<uint8_t>& random_move_flag,
        int ply,
        int random_move_c) const
    {
        return (
            (params.random_move_minply != -1
                && ply < (int)random_move_flag.size()
                && random_move_flag[ply])
            || (params.random_move_minply == -1
                && random_move_c < params.random_move_count)
        );
    }

    optional<Move> TrainingDataGenerator::choose_random_move(
        PRNG& prng,
        Position& pos,
        std::vector<uint8_t>& random_move_flag,
        int ply,
        int& random_move_c,
        bool reuse_root_moves)
    {"""
    source = replace_once(source, method_anchor, method_replacement, "random move method signature")

    old_condition = """        if (
            // 1. Random move of random_move_count times from random_move_minply to random_move_maxply
            (params.random_move_minply != -1 && ply < (int)random_move_flag.size() && random_move_flag[ply]) ||
            // 2. A mode to perform random move of random_move_count times after leaving the startpos
            (params.random_move_minply == -1 && random_move_c < params.random_move_count))
        {"""
    source = replace_once(
        source,
        old_condition,
        """        if (should_choose_random_move(random_move_flag, ply, random_move_c))
        {""",
        "random move trigger condition",
    )
    old_multi = """                Search::search(pos, params.random_multi_pv_depth, params.random_multi_pv, params.nodes);

                // Select one from the top N hands of root Moves"""
    new_multi = """                if (!reuse_root_moves)
                {
                    const auto multipv_started = std::chrono::steady_clock::now();
                    Search::search(pos, params.random_multi_pv_depth, params.random_multi_pv, params.nodes);
                    profile.extra_multipv_ns.fetch_add(
                        std::chrono::duration_cast<std::chrono::nanoseconds>(
                            std::chrono::steady_clock::now() - multipv_started).count(),
                        std::memory_order_relaxed);
                    profile.extra_multipv_calls.fetch_add(1, std::memory_order_relaxed);
                }

                // Select one from the top N hands of root Moves"""
    source = replace_once(source, old_multi, new_multi, "fallback MultiPV search")
    source = replace_once(
        source,
        """        for (auto& sfen : sfens)
        {
            // Return true if there is already enough data generated.""",
        """        const auto output_started = std::chrono::steady_clock::now();
        for (auto& sfen : sfens)
        {
            // Return true if there is already enough data generated.""",
        "profile output start",
    )
    source = replace_once(
        source,
        """            sfen_writer.write(th.id(), sfen);
        }

        return false;
    }

    void TrainingDataGenerator::report""",
        """            sfen_writer.write(th.id(), sfen);
        }
        profile.output_ns.fetch_add(
            std::chrono::duration_cast<std::chrono::nanoseconds>(
                std::chrono::steady_clock::now() - output_started).count(),
            std::memory_order_relaxed);
        profile.output_calls.fetch_add(1, std::memory_order_relaxed);

        return false;
    }

    void TrainingDataGenerator::report_profile() const
    {
        const uint64_t eval_probe_ns = profile.eval_probe_ns.load(std::memory_order_relaxed);
        const uint64_t qsearch_ns = profile.qsearch_ns.load(std::memory_order_relaxed);
        const uint64_t root_ns = profile.root_search_ns.load(std::memory_order_relaxed);
        const uint64_t root_single_ns = profile.root_search_single_ns.load(std::memory_order_relaxed);
        const uint64_t root_multi_ns = profile.root_search_multipv_ns.load(std::memory_order_relaxed);
        const uint64_t extra_ns = profile.extra_multipv_ns.load(std::memory_order_relaxed);
        const uint64_t output_ns = profile.output_ns.load(std::memory_order_relaxed);
        const uint64_t flush_ns = profile.flush_ns.load(std::memory_order_relaxed);
        const uint64_t total_ns = eval_probe_ns + qsearch_ns + root_ns + extra_ns + output_ns;

        std::cout << "[stage0-profile] aggregate worker thread time; summed across workers, may exceed wall time\\n";
        auto emit = [total_ns](const char* name, uint64_t calls, uint64_t ns) {
            const double pct = total_ns ? 100.0 * double(ns) / double(total_ns) : 0.0;
            const double ms = double(ns) / 1.0e6;
            const double avg_us = calls ? double(ns) / double(calls) / 1.0e3 : 0.0;
            std::cout << "[stage0-profile] " << name
                      << " calls=" << calls
                      << " total_ms=" << ms
                      << " avg_us=" << avg_us
                      << " share=" << pct << "%\\n";
        };
        emit("eval_probe", profile.eval_probe_calls.load(), eval_probe_ns);
        emit("qsearch", profile.qsearch_calls.load(), qsearch_ns);
        emit("root_search", profile.root_search_calls.load(), root_ns);
        auto emit_detail = [](const char* name, uint64_t calls, uint64_t ns) {
            const double ms = double(ns) / 1.0e6;
            const double avg_us = calls ? double(ns) / double(calls) / 1.0e3 : 0.0;
            std::cout << "[stage0-profile] " << name
                      << " calls=" << calls
                      << " total_ms=" << ms
                      << " avg_us=" << avg_us << "\\n";
        };
        emit_detail("root_search_single_detail", profile.root_search_single_calls.load(), root_single_ns);
        emit_detail("root_search_integrated_multipv_detail", profile.root_search_multipv_calls.load(), root_multi_ns);
        emit("extra_multipv", profile.extra_multipv_calls.load(), extra_ns);
        emit("sfen_output", profile.output_calls.load(), output_ns);
        std::cout << "[stage0-profile] sfen_flush wall_ms=" << double(flush_ns) / 1.0e6 << "\\n";
        const uint64_t filter_checked = profile.filter_positions_checked.load();
        const uint64_t eval_rejected = profile.eval_diff_rejected.load();
        const double rejected_pct = filter_checked
            ? 100.0 * double(eval_rejected) / double(filter_checked) : 0.0;
        std::cout << "[stage0-profile] eval_diff_filter checked=" << filter_checked
                  << " rejected=" << eval_rejected
                  << " rejected_pct=" << rejected_pct << "%\\n";
        std::cout << "[stage0-profile] multipv_reused_calls="
                  << profile.multipv_reused_calls.load() << "\\n";
        std::cout << "[stage0-profile] random_move_trigger_calls="
                  << profile.random_move_trigger_calls.load() << "\\n";
    }

    void TrainingDataGenerator::report""",
        "profile output completion and summary",
    )
    path.write_text(source, encoding="utf-8")
    print("[stage0-patch] patched generator: MultiPV reuse + timing profile")


def patch_trainer(path: Path) -> None:
    source = path.read_text(encoding="utf-8")

    validation_marker = "NNUE_VALIDATE_EVERY_N_EPOCHS"
    if validation_marker not in source:
        source = replace_once(
            source,
            "  trainer = pl.Trainer.from_argparse_args(args, callbacks=[checkpoint_callback], logger=tb_logger)",
            """  validation_interval = int(os.environ.get("NNUE_VALIDATE_EVERY_N_EPOCHS", "1"))
  if validation_interval < 0:
    raise ValueError("NNUE_VALIDATE_EVERY_N_EPOCHS must be nonnegative")
  trainer_options = {}
  if validation_interval == 0:
    # Stage 0 uses the final epoch checkpoint and runs one held-out validation
    # pass after training; skip Lightning's per-epoch validation loop entirely.
    trainer_options["limit_val_batches"] = 0
  else:
    trainer_options["check_val_every_n_epoch"] = validation_interval
  trainer = pl.Trainer.from_argparse_args(
    args,
    callbacks=[checkpoint_callback],
    logger=tb_logger,
    **trainer_options
  )""",
            "trainer validation interval",
        )
        source = replace_once(
            source,
            "  trainer.fit(nnue, train, val)",
            """  trainer.fit(nnue, train, val)
  # Always persist the actual final-epoch weights, even when validation is disabled.
  trainer.save_checkpoint(os.path.join(logdir, "final_epoch.ckpt"))""",
            "final-epoch checkpoint save",
        )
        print("[stage0-patch] patched trainer: final-only validation control + final checkpoint save")
    else:
        print("[stage0-patch] trainer validation patch already applied")

    precision_marker = "NNUE_FLOAT32_MATMUL_PRECISION"
    if precision_marker not in source:
        source = replace_once(
            source,
            "  args = parser.parse_args()\n",
            """  args = parser.parse_args()

  matmul_precision = os.environ.get("NNUE_FLOAT32_MATMUL_PRECISION", "high")
  if matmul_precision not in ("highest", "high", "medium"):
    raise ValueError(
      "NNUE_FLOAT32_MATMUL_PRECISION must be one of: highest, high, medium"
    )
  torch.set_float32_matmul_precision(matmul_precision)
  print("Float32 matmul precision: {}".format(matmul_precision), flush=True)
""",
            "FP32 matmul precision",
        )
        print("[stage0-patch] patched trainer: FP32 matmul precision")
    else:
        print("[stage0-patch] trainer FP32 matmul precision patch already applied")

    path.write_text(source, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tools-dir", type=Path, required=True)
    parser.add_argument("--trainer-dir", type=Path, required=True)
    parser.add_argument("--allow-unpinned", action="store_true")
    args = parser.parse_args()

    tools_dir = args.tools_dir.resolve()
    trainer_dir = args.trainer_dir.resolve()
    if not args.allow_unpinned:
        if head(tools_dir) != TOOLS_COMMIT:
            raise RuntimeError(f"Unexpected NNUE tools commit: {head(tools_dir)}")
        if head(trainer_dir) != TRAINER_COMMIT:
            raise RuntimeError(f"Unexpected NNUE trainer commit: {head(trainer_dir)}")

    patch_generator(tools_dir / "src/tools/training_data_generator.cpp")
    patch_trainer(trainer_dir / "train.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
