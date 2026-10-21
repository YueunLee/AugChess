# Augment Chess Single-State Analysis Engine

A standalone Python engine and local visual position editor that accept **one resolved Augment Chess state**—board, side to move, both sides' card holdings and statuses—and returns its available actions, a searched best action, top candidates, and evaluation. The project does not implement game modes, card drafts, game creation flows, or client synchronization.

> **Verification status:** the supplied `main-LYmsSOQ5(1).js` asserts **275 unique catalog IDs**: 272 are in the V19 `authoritative` tier and 3 in the `pilot` tier; 271 are enabled and 4 disabled. Every canonical catalog ID has a local Python handler/dispatch path or explicit source-disabled handling and a local test target: **275/275 (100%)**. The V19 selection/action-shape contract has been checked for 275/275 records. A source-runtime one-transition smoke passed for 248/271 enabled cards; 23 need prerequisite-specific fixtures or further investigation. These are not exhaustive per-card semantic tests. External browser/runtime imports are stubbed and official-client card-effect differential tests remain at **0**. See [development progress](docs/DEV_PROGRESS_2026-10-20.md).

## Engine scope

Included:

- Single resolved-position input through extended JSON or ordinary FEN (FEN represents only the base board state).
- Custom move/action generation and state transition for all catalog IDs at the handler/test-target registry level; exact semantic parity is not established.
- King capture as an immediate win; no checkmate rule; no-action loss; 50-move and threefold-repetition draw checks.
- Supported passive effects, card activations, transformed pieces, timed states, and card-triggered terminal conditions.
- Iterative-deepening alpha-beta with root/inner principal variation search, transposition table, mate-distance normalization, move ordering, bounded quiescence, time limit, and node limit. Top-K candidates are re-searched as needed so their returned scores are exact for the completed horizon, rather than unverified fail-low bounds.
- State-in/best-move-out API and JSON CLI with all root actions, best action, top-K candidates, searched score, root-state evaluation, PV, node counts, and timing.

Explicitly excluded:

- Standard/Chaos/Grand/Ultra mode handling and all draft/card-selection stages.
- Front-end work, online client synchronization, record synchronization, and game-session orchestration.
- Any claim of complete deck coverage, official-client equivalence, or globally optimal play under finite search budgets.

## Install and test

Requires Python 3.10+ and has no third-party runtime dependencies.

```bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e .
python -m unittest discover -s tests -v
```

## Local visual GUI

Launch a local browser-based position editor and simulation UI:

```bash
augment-chess-gui
# Optional: python -m augment_chess.gui --host 127.0.0.1 --port 8765 --no-browser
```

The UI lets you place/erase pieces, choose side to move, edit card holdings and activation availability, edit piece statuses and timers, inspect legal actions, run search, play any supported legal action, undo, and import/export extended JSON. It lists all 275 catalog entries and reflects their handler/test-target registry status; source-disabled cards remain unavailable and unknown card IDs are rejected. See [GUI usage](docs/GUI_USAGE.md). This is not an official-client clone.

## CLI

Create a blank starting state:

```bash
augment-chess new-state --output initial.json
```

Analyze a standard FEN. It has no card or variant-state information:

```bash
augment-chess analyze \
  --fen 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1' \
  --depth 4 --time-limit 2 --top-k 5
```

Analyze an extended board-and-cards state:

```bash
augment-chess analyze \
  --state tests/positions/rocket_start.json \
  --depth 4 --time-limit 2 --nodes 100000 --top-k 5 \
  --output analysis.json
```

List all currently generated actions or validate card coverage for the state:

```bash
augment-chess moves --state tests/positions/rocket_start.json
augment-chess validate --state tests/positions/rocket_start.json
augment-chess card-coverage
```

`analyze` returns (among other diagnostic fields):

- `legal_actions`, `legal_action_count`: every action generated for the input state, including supported non-turn-consuming active-card actions.
- `best_action`: selected root action or `null` for terminal positions.
- `top_candidates`: ranked candidate root actions and score/PV.
- `evaluation_cp`: static evaluation of the input state from the side-to-move perspective.
- `score_cp`: search score of the selected action from the root side-to-move perspective. This is not the same as `evaluation_cp`.
- `depth`: completed iterative-deepening depth. The depth counts turn changes; a non-turn-consuming card activation does not itself consume a nominal ply.
- `status`: `complete`, `limited_or_partial`, or a terminal/fallback status.

## Source-backed 275-card runtime (Node.js)

For states using cards outside the independent Python subset, run the source-backed adapter. It calls the pinned bundle's own `normalizeState`, `generateActions`, `applyAction`, `evaluateState`, and `searchBestAction` functions rather than silently treating unknown effects as ordinary chess. Requires Node.js 20+ and the exact supplied source snapshot:

```bash
# Create a full native state template you can edit.
printf '{}' | node scripts/official_bundle_engine.cjs initial > official-state.json

# Analyze the standard position with example card holdings.
printf '{"ownedCards":{"white":["barricade"],"black":["rocket"]},"depth":3,"time_limit_ms":1500,"top_k":5,"top_k_time_limit_ms":5000}' \
  | node scripts/official_bundle_engine.cjs analyze > official-analysis.json

# Or list every action in an existing native state.
cat official-state.json | node scripts/official_bundle_engine.cjs moves
```

The native board is an 8x8 row array with the source bundle's piece schema. The `ownedCards` convenience field maps IDs to authoritative card definitions; set `initialize_passives: true` only when you explicitly want the source passive effect function applied in side/slot order. A real native state snapshot is preferable where effect acquisition order matters. See [source-bundle runtime documentation](docs/OFFICIAL_BUNDLE_RUNTIME.md) for `apply`, `catalog`, output fields, and limitations.

**This is a source-backed adapter, not an independent reimplementation or a claim of verified 100% correctness.** The source contains the full 275-card catalog and the adapter can call its bundled move/transition functions, but external JS chunks are stubbed and only representative card smoke tests have been run. Do not equate catalog coverage with exhaustive behavioral validation.

## Official card catalog extraction status

The attached `main-LYmsSOQ5(1).js` was evaluated in a restricted Node VM, and all 275 unique records from its `beta-public-cards-v19` catalog were extracted into `data/cards.json`. This differs from the requested 272 count; the source itself throws unless the catalog has 275 unique IDs. Per-card source references and Python-port status are recorded separately in `data/card_handler_audit.json` and `data/card_implementation_status.csv`. Metadata extraction is complete for this source; effect implementation is not. See [catalog extraction status](docs/CARD_EXTRACTION_STATUS.md) and [handler audit](docs/CARD_HANDLER_AUDIT.md).

Regenerate the catalog and audit from the attached bundle (or another matching `main.js`):

```bash
node scripts/extract_official_catalog.cjs \
  --source data/official_bundle_snapshot/main-LYmsSOQ5.js \
  --output data/cards.json \
  --report data/official_catalog_extraction_report.json
python scripts/audit_card_handlers.py \
  --source data/official_bundle_snapshot/main-LYmsSOQ5.js \
  --cards data/cards.json \
  --audit data/card_handler_audit.json
cp data/cards.json augment_chess/cards_catalog.json
```

The full app dependency graph and image bytes are not all included; the bundle manifest retains `complete: false` for that reason. Source card paths are module keys, not verified deployed URLs. Run `python scripts/compare_bundle_baseline.py` to reproduce the one-position, no-card source-worker smoke comparison. The probe mocks external imports and is not an official-client differential test. Run `node scripts/test_official_bundle_runtime.cjs` to reproduce the source-runtime integration smoke tests.

## Python API

```python
from augment_chess import analyze_state

result = analyze_state(
    {
        "board": {
            "e1": {"kind": "K", "color": "white"},
            "e8": {"kind": "K", "color": "black"},
            "a1": {"kind": "R", "color": "white"},
        },
        "turn": "white",
        "castling": "",
        "cards": {
            "white": [{"id": "rocket", "used": False, "acquired_turn_count": 0}],
            "black": [],
        },
    },
    depth=4,
    time_limit=2.0,
    top_k=5,
)
print(result["best_action"])
print(result["top_candidates"])
```

## Extended state JSON

The input describes a *resolved playable position*. It does not have `mode`, `phase`, or draft fields. A payload explicitly marked `phase: "draft"` or containing a draft object is rejected, rather than interpreted as a board position. Public move listing returns an empty action list for an already-terminal position, including a 50-move or threefold-repetition draw.

```json
{
  "schema_version": 1,
  "board": {
    "e1": {"kind": "K", "color": "white", "has_moved": false},
    "e8": {"kind": "K", "color": "black", "has_moved": false},
    "a1": {"kind": "R", "color": "white", "has_moved": false}
  },
  "turn": "white",
  "castling": "",
  "ep_square": null,
  "halfmove_clock": 0,
  "ply_count": 0,
  "turns_taken": {"white": 0, "black": 0},
  "cards": {
    "white": [{"id": "rocket", "used": false, "acquired_turn_count": 0}],
    "black": []
  },
  "history": [],
  "pending": [],
  "check_count": {"white": 0, "black": 0}
}
```

Piece kinds: standard `P N B R Q K`; implemented variants `A` (Amazon), `L` (Archbishop), `C` (Chancellor), `M` (Man), `G` (Killer), `X` (Barrier), `T` (Transport Tower), `O` (Beacon), and neutral `COVER`. Per-piece `statuses`, `uid`, `expires_at_ply`, and `extra` fields are available where needed. Card instances may include `used`, `available_from_turn`, and `acquired_turn_count`.

The input state's `history` should contain canonical position keys if repetition state must be reconstructed exactly. An empty/missing history is initialized from the current state, which is suitable for analysis snapshots but cannot recover repetition history that was not supplied.

## Search architecture

- `engine.py`: state schema, validation, movement/action generation, transitions, event ordering, terminal checks, and serialization.
- `cards.py`: explicit registry, handler coverage guard, and coverage report.
- `search.py`: side-to-move evaluation, iterative-deepening alpha-beta/PVS at root and internal nodes, TT, certified exact Top-K ranking, mate-distance normalization, tactical ordering, and quiescence.
- `cli.py`: state-in/best-move-out CLI.

The transposition key is based on normalized board/card/effect state plus half-move-clock and historical repetition counts. This is safer for draw adjudication than using the board alone. It is a canonical BLAKE2 key rather than an incrementally updated Zobrist table; performance may be improved further by adding incremental hashing and make/unmake operations.

## Known limitations

- The custom Python engine has handler/test-target coverage for 275/275 canonical card IDs (100%). The separate source-bundle adapter uses the bundled game's code path for move generation and transitions, but its per-card behavior has not been exhaustively validated; see `docs/OFFICIAL_BUNDLE_RUNTIME.md`.
- The 275-record catalog is verified against the supplied main bundle's own catalog assertion. The requested 272 count does not match the attached source. This does not establish that additional imported runtime chunks/resources are present in the package.
- Implemented handlers are locally tested but not verified against the official client's exact event ordering. Official-client card-effect differential tests remain at zero; exact event-order and stochastic parity are unverified.
- Random/hidden effects are not guaranteed to match the official RNG or hidden-state semantics. Unknown IDs are rejected; source-disabled cards remain unavailable to activate.
- Evaluation is a baseline material/position/card heuristic and is not tuned. Search results are budget-limited, not proven globally optimal.
- The current tests check internal invariants, full catalog extraction schema, and representative supported-card cases; they do not establish correctness for every card interaction or arbitrary state.

See `docs/RULES_SPEC.md`, `docs/CARD_TRACEABILITY.md`, `docs/CARD_HANDLER_AUDIT.md`, `docs/COMPLETION_STATUS.md`, `docs/TEST_REPORT.md`, and `docs/BENCHMARK.md`.
