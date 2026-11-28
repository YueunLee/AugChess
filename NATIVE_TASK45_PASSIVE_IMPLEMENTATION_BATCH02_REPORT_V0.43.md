# Task45 — PASSIVE Implementation Batch 02 (v0.43)

**Base checkpoint:** v0.42 / Task44  
**Pinned V19 engine:** `src/engine-v19-source.js`  
**Pinned catalog:** `src/data/card-catalog-v19.json`

## Outcome

Task45 delivered Native-owned source-path behavior for **9 of the 10 targeted cards**. `White Box` is deliberately **not marked complete**: its V19 candidate universe contains 90 enabled PASSIVE non-RULE cards (excluding White Box itself, Big Rook, Big Bishop, Summon Colossus and Omega Chesstron), while the current Native implementation covers only 76 of those candidates. Selecting from only the 76 supported cards would change V19's outcome support and probability distribution. The implementation therefore fails closed with an explicit unsupported-candidate error instead of silently renormalizing the pool.

### Cards implemented

| Card | Native behavior connected |
|---|---|
| Queen Cavalry | On acquisition, the eligible Pawn on the owner's Queen file is transformed to a Knight and receives the source-defined moved state. |
| Queen's Gambit | Selects an eligible Queen, derives the source-defined file candidate support, conditionally creates a uniform chance node when multiple files are possible, applies permanent protection to the fixed/random-file Pawn set, and sacrifices the selected Queen. |
| Radical Charge | Adds the source-defined jump-path capture targets to eligible Knight-like moves and resolves intermediate captures through the common capture/contact pipeline, including protected-target handling. |
| Rook Lift | Corner landings create an optional same-piece continuation, track prior corners, prevent corner revisits, and cap the continuation chain at the source-defined limit. |
| Underpromotion | A qualifying non-Queen promotion (tested with Rook) grants a forced same-actor follow-up move; Queen promotion does not. |
| King of the Hill | Applies the source-defined center-square movement capability to the King and removes that capability outside the eligible center region. |
| Siren | On acquisition, exposes a uniform chance over eligible allied Rooks and transforms the selected identity; the existing Siren exposure/turn-start path remains connected. |
| Undead | On acquisition, exposes a uniform chance over eligible allied Queens and transforms the selected identity; the existing Undead resurrection lifecycle remains connected. |
| Killer King | Adds an orthogonal ray action that targets only the first opposing royal identity; a non-royal blocker terminates the ray. |

### White Box — explicitly deferred

The fixed V19 support list has 90 eligible candidate IDs. The Native `IsNativeImplementedPassive` source-path set currently covers 76 of them. The 14 unsupported candidates are:

- `princess`
- `resolve`
- `vanguard`
- `thief`
- `proficiency`
- `long-en-passant`
- `wanted`
- `synchronization`
- `vigilance`
- `offering`
- `wanderer`
- `pawn-chain`
- `penta-check`
- `killer`

`White Box` acquisition currently stops with `TASK45_WHITE_BOX_CANDIDATE_UNSUPPORTED:<card-id>` when it reaches an unsupported candidate. This is an intentional fail-closed guard. No unsupported candidates are removed from the pool, and no probabilities are recomputed over a smaller subset. Therefore White Box is not a completed card and is not included in the completion count.

## Verification

- Clang 17, C++20, `-O0` shared-library build: **PASS**, zero errors.
- Existing compiler warnings: two Task27 `-Wdangling-else` warnings; no new warnings were observed in this build.
- Task45 focused suite: **18/18 PASS**. It includes a regression asserting that White Box fails closed instead of changing the V19 candidate support.
- Task38–Task45 passive acquisition suite (batches 01–06): **98/98 PASS**.
- Existing PASSIVE 95 compatibility: **13/13 groups PASS**.
- Knight-transform, grouped-piece, Task36 transformation, Task37 ACTIVE, and Task31–34 transition smoke regressions: **PASS**.

The build and tests were re-run against the v0.43 working tree and the just-built Native shared library. Source/catalog SHA-256 values remain pinned and unchanged:

- Engine: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`
- Catalog: `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f`

## PASSIVE progress

- Enabled V19 PASSIVE catalog: 95.
- Fully implemented cards before Task45: 70.
- Task45 newly completed cards: 9.
- **Fully implemented after Task45: 79/95 (83.2%).**
- Remaining: 16, comprising the 14 unsupported White Box candidates, `omega-chesstron`, and `white-box` itself (which remains fail-closed).
- Existing legacy-hook completeness reviews remain closed: 20/20.
- ACTIVE implementation remains paused until all 95 enabled PASSIVE cards are implemented.

## Next task

Task46 will implement the next ten outstanding PASSIVE cards from the fixed catalog:

`princess`, `resolve`, `vanguard`, `thief`, `proficiency`, `long-en-passant`, `wanted`, `synchronization`, `vigilance`, `offering`.

After those, Task47 will address `wanderer`, `pawn-chain`, `penta-check`, `killer`, and `omega-chesstron`, then complete and enable White Box only after all 90 of its source-defined candidates have Native implementations.

## Boundaries

This closeout is source-path implementation plus focused regression evidence. It is not an exhaustive V19-vs-Native differential certification across all profiles, board topologies, card combinations, or event orderings. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope.
