# AugmentChess Native OpenSpiel — Current Status v0.34

Date: 2026-11-26  
Latest task: **Task37 — second ACTIVE focused implementation batch.**

## Task37 status

Focused implementation is closed for the ten ACTIVE cards `death-squad`, `amazon`, `basic-training`, `man`, `reaper`, `eagle`, `vip`, `bribe`, `promotion-rush`, and `breakthrough-order`.

The batch corrects status-bearing candidate handling and identity/metadata preservation for transformation cards; adds Basic Training's Missionary forward quiet step; clears obsolete prior-ability fields for Man; uses the Reaper's pre-move origin for its own direct-capture adjacency event; aligns Eagle's placement support more closely with the pinned V19 placement predicate and keeps its candidate chance uniform; connects VIP due-ply conversion, Bribe's temporary Amazon restoration, Promotion Rush's non-capturing Queen-ray movement, and Breakthrough Order's Pawn forward capture. The Pawn early-return defect was also corrected for En Passant Bang, but that card did not receive a dedicated standalone fixture in Task37.

See `native_cpp/NATIVE_TASK37_ACTIVE_CARDS_REPORT_V0.34.md` for the per-card scope, test evidence and boundaries.

## Verification

- Clang C++20 `-O0` Native build: PASS.
- Task37 `test_native_active_cards_batch37.py`: PASS, 12 focused groups.
- Existing Death Squad action, Amazon oracle, Basic Training oracle/movement, Task36 Knight-transform, Task36 grouped-piece, and Task36 transformation-completion suites: all PASS after the final build.
- Two pre-existing Task27 dangling-`else` compiler warnings remain; no compiler errors.

The Eagle placement candidate predicate is not certified against every V19 non-orthodox attack overlay because Native `SquareAttacked` is still narrower than a complete V19 `v6Attacks` differential. The direct Reaper fixture covers its own capture-origin path, not every environmental/scripted/simultaneous removal. VIP scheduling, En Passant Bang's associated Pawn-branch correction, and nested cross-card timing have documented focused-test boundaries.

## Catalog status

- Catalog: 281 total; 272 enabled (177 ACTIVE + 95 PASSIVE), 9 disabled.
- Explicit AI ACTIVE exclusions remain: `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`.
- AI-eligible ACTIVE: 171; Native action handler registry: 171/171. This is registry coverage, not full behavior certification.
- Enabled PASSIVE: 95; Native passive hooks: 20; enabled PASSIVE with no behavior hook: 75.
- AI-eligible catalog pool: 266. Strict full-card V19 behavioral parity certification remains **0/266**.
- The current pool must not be described as training-ready while 75 enabled PASSIVE cards have no Native behavior hooks and the full parity/training work is incomplete.

See `NATIVE_CARD_IMPLEMENTATION_AUDIT_V0.34.md` for catalog-wide and batch-by-batch boundaries.

## Previous shared-engine tasks

- Task31 capture/removal pipeline: implementation closed with environmental/cross-card and differential boundaries.
- Task32 dynamic movement: implementation closed with all-profile/nested response boundaries.
- Task33 resurrection/promotion: implementation closed for pinned-profile focused paths; environmental capture history/Colossus-core restrictions remain.
- Task34 multi-position representation: shared identity/alternate branch and 3x3 Omega physical footprint focused runtime closed; Quantum source-specific candidate support and Omega passive card behavior remain open.
- Task35 uniform candidate chance policy: candidate-choice nodes use uniform `1/n`, without reproducing V19 raw-word modulo/floor-bucket artifacts. Exact Quantum alternate candidate support, complete conditional chance inventory and remaining dedicated chance fixtures remain open as documented.
- Task36 first ACTIVE transformation batch: ten-card focused implementation closeout, with Wizard Meteor end-to-end impact fixture still open.
- Task37 second ACTIVE batch: ten-card focused implementation closeout documented in the Task37 report.

## Next work

Continue with the next ten ACTIVE cards in the current catalog/audit order: `disarm`, `last-resistance`, `outpost`, `inertia`, `stake`, `homecoming`, `chain`, `nullification`, `extinction`, and `greek-gift`. Keep the six explicit AI exclusions unchanged. Keep source-derived focused implementation separate from strict full-card V19 parity certification. Do not spend effort on matching V19 seed/PRNG streams.
