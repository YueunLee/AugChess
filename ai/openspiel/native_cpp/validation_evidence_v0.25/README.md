# Validation evidence v0.25

This folder stores the current rework's oracle and runtime evidence. The JSON summaries state the exact scope and caveats.

- `passive_initial_move_comparison_95.json`: 95/95 initial-move paired-oracle result.
- `passive_four_ply_comparison_95.json`: 95/95 deterministic four-ply baseline result; not full trigger coverage.
- `passive_oracles/`: paired V19 fixtures and comparison scripts.
- `active_sampled_oracles/`: tested ACTIVE source/native fixtures; status aggregate is `active_sampled_oracle_summary.json`.
- `replay_oracle.json`: Replay before/after state snapshots.
- `REWORK_AUDIT.json`: machine-readable summary and unfinished checklist.

The Native shared library is deliberately not included: it is linked against the OpenSpiel installation path in the build environment. Rebuild it with `../build_native_large_effects_dev.sh` after installing the matching OpenSpiel headers/runtime.
