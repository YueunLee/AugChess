# Task39 — PASSIVE Batch 02 Native Implementation Report (v0.37)

Date: 2026-11-27  
Base checkpoint: v0.36 / Task38 PASSIVE Batch 01 Native Acquisition  
Pinned source: `src/engine-v19-source.js`  
Source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`  
Pinned catalog hash: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`

## 1. Scope

Completed the next ten enabled PASSIVE cards in the pinned V19 catalog order:

`calling-card`, `chameleon-mutation`, `checker`, `citadel`, `clone`, `conversion`, `corner-kick`, `coronation`, `d4`, `dutch`.

The key architectural requirement is met: Native receives the **pre-acquisition board plus APPLIED inventory** and performs the ON_ACQUIRE effects itself. The implementation does not rely on V19 sending the already-transformed board, selected target, spawned pieces, or resolved random outcomes. Draft selection remains outside the OpenSpiel AI action space.

## 2. Card implementation

| Card | Native implementation |
|---|---|
| Calling Card | Uniform selection among eligible opposing non-Pawn targets; applies the calling-card marker; capture schedules a deferred chance owned by the card owner, even when it is not the side whose normal turn is active. Follow-up targets follow the V19 source eligibility and last-King fallback rules. |
| Chameleon Mutation | Selects up to three distinct allied eligible identities without replacement using sequential uniform chance nodes. A marked piece adopts the captured eligible non-royal victim's type. |
| Checker | Spawns the four source-defined Checker identities, sets the fresh no-capture window, and uses source-ordered nearest placement with exhaustive backtracking for Clone placement. |
| Citadel | Converts the king-side Bishop into a Rook, retaining identity and clearing metadata belonging to the former Bishop ability. |
| Clone | Copies eligible already-APPLIED opponent PASSIVE cards and runs their native acquisition transition through the same queue. Successful grants pair `grantedCardIds` with `sourceCardInstanceIds`; all attempts enter `attemptedCardIds`, and failed acquisitions enter `skippedCardIds`. No fake card inventory entry or draft action is introduced. Direct-acquisition-only source exclusions are preserved. |
| Conversion | Converts all allied Knights to Bishops without incorrectly setting `moved`. If there is no eligible Knight, acquisition resolves as a no-op rather than failing state import. |
| Corner Kick | Allied Knights in the four source-defined 2×2 corner zones keep Knight jumps and gain Bishop-ray movement. |
| Coronation | Registers the owner's color effect. Every allied Pawn promoted to Queen receives capture protection until the owner's next turn starts; the expiry removes the protection. |
| D4 | Installs the color effect and enforces the source-defined forbidden landing cell for opposing pieces and the owner's King. The restriction is wired into ordinary moves, large-piece landing footprints, Portal entry/exit, Castling rook destination, and supported exchange/swap destinations. |
| Dutch | Converts all allied Rooks, Bishops, and Knights into Bishop-mode Windmills. |

## 3. Cross-card and lifecycle work

Clone virtual grants now enter the same Native direct-acquisition queue as ordinary APPLIED inventory cards. This closes the Task38 carry-forward for Clone-mediated acquisition of the first PASSIVE batch and this batch, subject to the exact set of passives implemented by the current Native catalog allowlist. The implementation does not make Clone copies appear as synthetic inventory cards.

Native writes an acquisition-resolution marker to the corresponding APPLIED inventory entry. The marker is accepted by the native state-context validator and prevents a repeated authority-state import from replaying one-shot conversions, summons, or random target selection. Conversion's no-eligible-Knight case is recorded as resolved no-op. Clone failures are recorded separately from successful paired grants.

The pinned PASSIVE catalog classifier was also corrected to include `dutch`, and the native state-context marker validator accepts the per-card resolution markers used by Checker, Conversion, and Dutch.

## 4. Test and build evidence

- Clang C++20 `-O0` shared-library build: **PASS**, zero errors.
- New Task39 acquisition/gameplay suite: **16/16 PASS**.
- Task38 Native acquisition regression: **12/12 PASS**.
- Task38 PASSIVE behavior regression: **13/13 groups PASS**.
- Task38 PASSIVE compatibility regression: **7/7 groups PASS**.
- Task36 ACTIVE transformation regression: **11/11 groups PASS**.
- Task37 ACTIVE batch regression: **12/12 groups PASS**.
- Grouped-piece and Knight-transform regression suites: **PASS**.

Two pre-existing Task27 `dangling-else` compiler warnings remain. No new compiler warning or error was emitted by the Task39 implementation.

Detailed captured output: `TASK39_NATIVE_PASSIVE_BATCH02_BUILD_AND_SMOKE_V0.37.txt`.  
Focused result JSON: `native_passive_acquisition_batch02_results_v0.37.json`.

## 5. Boundaries and interpretation

This is an implementation closeout for the ten listed source-derived paths, including Native-owned direct acquisition and Clone-mediated virtual acquisition. It is **not** a claim of full V19-vs-Native behavioral parity certification. As requested, no differential oracle matrix was run; exact V19 seed/PRNG word-stream reproduction is not required by the project policy. The focused fixtures do not exhaust every topology, every ruleset variant, or every possible environmental/cross-card composition.

The project has 95 enabled PASSIVE cards. The first 20 have now received focused Native implementation batches (Task38 + Task39); **75 remain for work**: the 20 previously hooked cards still need source-path completeness review, and 55 more previously hookless cards remain in the implementation queue. ACTIVE development remains paused until the entire 95-card PASSIVE program is complete.

## 6. Next task

Task40 / PASSIVE Batch 03:

`elephant-escape`, `encouragement`, `exhaustion`, `false-start`, `fianchetto`, `file-surge`, `frontline-response`, `ghost`, `grudge`, `guard`.
