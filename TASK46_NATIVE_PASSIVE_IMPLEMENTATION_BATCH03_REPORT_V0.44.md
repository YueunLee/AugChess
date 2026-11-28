# Task46 — Native PASSIVE Implementation Batch 03 (v0.44)

**Base checkpoint:** v0.43 / Task45  
**Pinned V19 engine:** `src/engine-v19-source.js`  
**Pinned V19 catalog:** `src/data/card-catalog-v19.json`  
**Scope:** `princess`, `resolve`, `vanguard`, `thief`, `proficiency`, `long-en-passant`, `wanted`, `synchronization`, `vigilance`, `offering`

## Implementation outcome

Task46 connects all ten target cards to Native-owned acquisition, movement, removal-event, chance, or turn-boundary logic. The implementation reads the pinned V19 source/catalog only as development references; the live transition behavior is derived from the Native `Position`, inventory, piece metadata, color effects, and global-effect records. No external V19 state snapshot is required to execute these effects.

| Card | Native behavior implemented |
|---|---|
| Princess | On acquisition, uniformly selects an eligible allied non-royal Rook identity and transforms that identity into Princess. Its movement switches between the source-defined Queen-like ray and one-step diagonal leap according to retained allied Queen identity metadata, including captured-but-retained identities. |
| Resolve | An enemy-attributed removal of an allied Pawn sets the Resolve-ready window. The first allied Pawn move in the owner's next turn consumes it and retains the actor's turn once. The ready/spent state is cleared at the owner's turn boundary. |
| Vanguard | The unique frontmost allied Pawn may make the source-defined one-step diagonal move to an empty square. The uniqueness check is recomputed from the live board. |
| Thief | Uniformly selects an eligible allied non-royal Queen identity and transforms it. The transform applies the submerged/Wanted marks and card-instance provenance. Native movement includes the source-defined orthogonal range and pinned-profile jump/revisit/reversal restrictions; surfaced marked identities are arrested at the end of their own turn. |
| Proficiency | Adds the source-defined forward Pawn capture in the final two pre-promotion ranks. The diagonal capture exception is limited to the pinned Berolina-pawn profile. |
| Long En Passant | Extends the current en-passant target to a Pawn on a different file while preserving the source-defined rank/forward-step and victim-Pawn checks. This non-adjacent-file en-passant capture is also included in capture accounting and Field Promotion eligibility. |
| Wanted | Uniformly selects an eligible opposing ranged identity, sets its hidden/submerged and Wanted state, then removes it at the end of its own turn only after it has surfaced. The turn-boundary path excludes identities with a pending Undead return. |
| Synchronization | When all of the owner's live identity/footprint cells share one checkerboard parity, opposing moves may land only on that parity. The predicate is integrated into the common landing gate used by ordinary, large-piece, portal, castling, and special relocation paths. |
| Vigilance | When an allied identity is removed, every surviving allied royal/King-role identity receives the source-defined temporary protection. Protection is consumed on the protector's turn clock, with the one- versus two-turn duration derived from whose turn the removal occurred in. |
| Offering | Uniformly selects an eligible allied non-royal Rook and transforms it. On an enemy-attributed removal, it records the source deadline, uniformly removes one highest-combat-value opposing non-royal/King-role identity, then summons an Amazon on an eligible home-rank square when due. The selected victim removal now enters the common Native removal-event dispatcher (as an automatic, non-direct removal), so other removal reactions are not bypassed. |

Random source pools are represented as Native explicit chance outcomes without a reduced candidate set or manually altered weights; OpenSpiel's explicit chance semantics therefore remain uniform over the listed outcomes. Random support is recomputed and checked again when the chance action is applied, rejecting stale outcomes.

## PASSIVE progress and White Box support

- Enabled V19 PASSIVE cards: **95**.
- Fully implemented cards before Task46: **79/95**.
- Task46 newly completed: **10**.
- **Fully implemented after Task46: 89/95 (93.7%).**
- Remaining six: `white-box`, `omega-chesstron`, `wanderer`, `pawn-chain`, `penta-check`, `killer`.

The Native registry contains the White Box resolver shell so the source-defined chance/transition code can be reached, but White Box is **not counted as fully implemented**: its complete random candidate support is not yet available. The fixed V19 candidate universe remains **90** cards. Native supports **86/90** after Task46; the four unsupported candidates are `wanderer`, `pawn-chain`, `penta-check`, and `killer`. The resolver still throws `TASK45_WHITE_BOX_CANDIDATE_UNSUPPORTED:<id>` as soon as an eligible unsupported candidate is encountered. It does not silently remove candidates, shrink the support, or renormalize probabilities.

## Verification

- Task46 source-contract tests: **8/8 PASS**. These check pinned source/catalog hashes, the ten catalog entries, acquisition registration, rule/event hook connectivity, White Box support cardinality, and completion accounting. They are static source checks, not game-transition tests.
- Native C++ build: **BLOCKED before compilation**. `build_native_large_effects_dev.sh` stopped because the available Python interpreter cannot import `pyspiel` (`ModuleNotFoundError: No module named 'pyspiel'`). A filesystem search also found neither `pyspiel.so` nor `open_spiel/spiel.h` in the current container.
- Native runtime/focused transition tests: **NOT RUN**. The pre-existing v0.43 shared library was not used to claim verification of the changed C++ source.
- V19 source and catalog SHA-256 values remain pinned and unchanged:
  - Engine: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`
  - Catalog: `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f`

## Next task

Task47 should implement the remaining non-White-Box passives `wanderer`, `pawn-chain`, `penta-check`, `killer`, and `omega-chesstron`, then enable White Box only after the full 90-card candidate support is natively implemented. ACTIVE implementation remains paused until all 95 enabled PASSIVE cards are complete.

## Scope boundary

Task46 delivers the source-path implementation changes and static source-contract evidence. It is **not** an exhaustive V19-versus-Native differential certification across all profiles, board topologies, event orderings, or cross-card combinations. A C++ build and actual OpenSpiel transition tests remain outstanding in an environment with the required OpenSpiel development/runtime files.
