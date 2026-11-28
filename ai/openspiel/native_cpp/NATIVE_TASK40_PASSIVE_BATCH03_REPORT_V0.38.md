# Task40 — PASSIVE Batch 03: Native-owned acquisition and gameplay

Revision: **v0.38**  
Base revision: v0.37 (Task39)  
Pinned V19 source: `src/engine-v19-source.js`  
Pinned source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`  
Pinned catalog hash: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`

## Scope and implementation contract

This batch implements the next ten enabled PASSIVE cards from the previously hookless PASSIVE list: `elephant-escape`, `encouragement`, `exhaustion`, `false-start`, `fianchetto`, `file-surge`, `frontline-response`, `ghost`, `grudge`, `guard`.

Native consumes only the **pre-acquisition board plus APPLIED inventory** at the Native game-state boundary. For the ten cards in this batch, Native performs the ON_ACQUIRE state changes and the later passive behavior itself. The implementation does not consume post-acquisition V19 snapshots containing transformed pieces, preselected targets, or resolved random outcomes. Card drafting remains outside the AI action space. Random candidate selection is represented with OpenSpiel chance transitions using uniform probability `1/n`; exact V19 PRNG seed/word-stream reproduction is intentionally out of scope.

The implementation is one-shot and re-import-safe: completed acquisition effects carry Native resolution markers so that serializing and re-importing a state does not replay transformations, summons, or random target selection.

## Per-card implementation

| Card | Native acquisition and subsequent V19 behavior implemented |
|---|---|
| `elephant-escape` | Creates the two Alfil/Elephant pieces at the V19 opening placement squares. Respects Checker-dependent opening displacement, occupied/reserved cells and Clone virtual-grant placement rules. Spawned pieces carry their origin and moved metadata. |
| `encouragement` | Implements the allied King-adjacent protection aura in actual capture legality, including the source-defined immunity and Scarecrow exceptions. |
| `exhaustion` | Tracks consecutive direct moves by piece identity, blocks the fourth consecutive move by the same non-exempt piece, resets the streak when a different identity moves, and handles King moves as V19 does. Royal exemptions are source-derived. |
| `false-start` | Resolves the opening two-rank displacement as connected vertical columns, checks blockers and reserved/forbidden destinations, applies the movement atomically, preserves large-piece anchor/footprint metadata, updates associated origin metadata, and clears en-passant state. |
| `fianchetto` | Applies the Bishop-diagonal entry restriction to the V19 pawn-family target set once the opposing Fianchetto Bishop occupies the relevant diagonal. The check is in common geometric move legality, not merely a card-specific action filter. |
| `file-surge` | Grants the forced follow-up move when a Knight lands on an edge file. The continuation is held across capture-triggered chance chains (including Calling Card's deferred removal) and resumes only after the pending chain resolves. |
| `frontline-response` | Marks the acquiring side's Rooks and enforces the V19 own-half capture protection in common capture legality, including the supported Hook/Brutus and Prime Minister exceptions. |
| `ghost` | Marks all acquiring-side Pawns as Ghosts and makes them transparent to ranged attack rays according to the attacker's *dynamic* V19 ranged classification, including Clockwork adjacency and Trickster's default Queen profile. Princess/Berserker classification reads retained piece metadata as V19 does. |
| `grudge` | Selects an eligible allied canonical non-Pawn target through a Native uniform chance transition, records its lost movement-component mask, and transfers exactly those lost components to the capturer when the marked identity is captured. |
| `guard` | Converts eligible allied Pawn/Fanatic pieces on any allied King-role file into Guards, with V19-compatible identity and obsolete-ability metadata cleanup. King-role detection uses the pinned catalog's role semantics. |

## Common-engine changes

- Added source-derived dynamic ranged-type classification for Ghost transparency, rather than classifying only the attacker's base piece type.
- Added/connected the shared capture-protection predicate for Encouragement.
- Connected Exhaustion, Fianchetto, Frontline Response and Grudge to common move/capture legality and transition bookkeeping.
- Preserved large-piece atomic movement and footprint metadata for False Start.
- Preserved nested chance-chain continuation for File Surge.
- Added/used acquisition-resolution markers for idempotent state import.
- Kept Clone virtual-acquisition support on the existing Native queue; Elephant Escape's virtual grant uses Native placement resolution, not an externally generated board result.

## Focused implementation tests

`test_native_passive_acquisition_batch03.py`: **19/19 PASS**.

- `test_elephant_escape_native_acquisition_spawns_two_moved_alfils`
- `test_elephant_escape_checker_opening_priority_displaces_alfils`
- `test_elephant_escape_clone_relocates_blocked_summons_without_snapshot`
- `test_false_start_moves_allied_columns_atomically_two_ranks`
- `test_false_start_preserves_large_body_anchor_and_footprint_metadata`
- `test_ghost_native_acquisition_marks_allied_pawns_and_allows_ray_transparency`
- `test_guard_transforms_pawn_in_any_allied_king_role_file`
- `test_frontline_response_blocks_orthogonal_capture_of_rook_in_own_half`
- `test_encouragement_protects_allies_manhattan_one_from_king`
- `test_fianchetto_prevents_pawn_family_from_entering_bishop_diagonal`
- `test_exhaustion_blocks_fourth_consecutive_direct_move_by_same_piece`
- `test_file_surge_forces_second_move_by_edge_landing_knight`
- `test_file_surge_resumes_after_capture_chance_chain`
- `test_grudge_randomly_marks_one_eligible_piece_and_transfers_loss_on_capture`
- `test_task40_acquisition_effects_are_idempotent_on_state_reimport`
- `test_ghost_transparency_uses_clockwork_neighbor_condition`
- `test_exhaustion_king_move_resets_the_consecutive_piece_streak`
- `test_grudge_queen_capture_removes_only_orthogonal_and_diagonal_components`
- `test_ghost_transparency_uses_trickster_queen_default_profile`

The Task38–40 combined acquisition suites pass **47/47**. Additional direct regressions pass: Task38 PASSIVE compatibility (13 groups), Knight-transform regression, grouped-piece regression, Task36 transformation regression, and Task37 ACTIVE batch regression.

## Build evidence

Clang C++20 `-O0` Native shared-library build: **PASS**, zero errors. Two pre-existing Task27 `-Wdangling-else` warnings remain at lines 2756–2757 in `augment_chess_v19_native_pieces.cc`; Task40 introduced no compiler warnings.

## Acceptance boundary and remaining work

This closes the Task40 source-path implementation batch at the declared Native subgame boundary. It does **not** certify full V19 behavioral parity: the user has deferred V19-vs-Native differential validation. Exact V19 PRNG word-stream replay is also intentionally excluded. Focused tests are targeted regression evidence, not an exhaustive enumeration of every topology, optional ruleset, card combination, or environmental event ordering.

PASSIVE progress after Task40:

- Enabled PASSIVE catalog: 95.
- Task38–Task40 new implementation batches: 30 cards.
- Previously existing 20 PASSIVE hooks still require full source-path completeness review; hook/allowlist presence alone is not completion.
- Formerly hookless set remaining: 45.
- Total PASSIVE work still open: **65** (20 completeness reviews + 45 implementations).
- ACTIVE implementation remains paused until all 95 enabled PASSIVE cards have source-path implementations completed.

## Next task

Task41 / PASSIVE Batch 04: `hedgehog`, `herald`, `holdout`, `hook`, `horde`, `imperial-studies`, `infiltration`, `initiative`, `injury`, `iqp`.
