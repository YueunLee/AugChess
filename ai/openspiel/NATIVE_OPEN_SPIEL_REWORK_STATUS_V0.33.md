# AugmentChess Native OpenSpiel — Current Status v0.33

Date: 2026-11-26  
Latest task: **Task36 — first ACTIVE transformation batch focused implementation closeout.**

## Task36 status

Focused implementation is closed for the ten ACTIVE cards `assassin`, `knightmaster`, `paladin`, `local-conscription`, `wizard`, `octopus`, `reformation`, `windmill`, `chancellor`, and `archbishop`.

The batch corrects status-bearing transformation eligibility, preserves identity/status/source metadata, keeps card-specific royal restrictions and Windmill movement semantics, expands Assassin royal-identity targeting, completes Octopus's minor taxonomy and submerge/re-emerge lifecycle, and adds Wizard's four spell paths with mana, Shield duration/immunity, Time Stop, and delayed hazard behavior. Wizard hazard resolution also handles struck-cell damage to 2x2 Big Rooks/Bishops and Omega-interactions immunity.

See `native_cpp/NATIVE_TASK36_ACTIVE_TRANSFORMATION_CARDS_REPORT_V0.33.md` for exact behavior, test commands, evidence and remaining limits.

## Verification

- Clang C++20 `-O0` Native build: PASS.
- `test_native_knight_transform_cards.py`: PASS.
- `test_native_grouped_piece_cards.py`: PASS.
- `test_native_active_transformations_completion.py`: PASS, 11 focused groups.
- Two pre-existing Task27 dangling-`else` compiler warnings remain; no build errors.

The focused suites are not a full V19 differential test. Meteor's action/cost/scheduling paths pass, but a standalone Meteor-specific end-to-end impact fixture remains open. Full JavaScript regression, optimized Release/performance acceptance, exhaustive cross-card/trigger-order parity, Information-State/Perfect-Recall certification, and project-specific Deep CFR training remain unperformed.

## Catalog status (unchanged except for Task36 focused batch evidence)

- Catalog: 281 total; 272 enabled (177 ACTIVE + 95 PASSIVE), 9 disabled.
- Explicit AI ACTIVE exclusions remain: `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`.
- AI-eligible ACTIVE: 171; Native action handler registry: 171/171. This is registry coverage, not full behavior certification.
- Enabled PASSIVE: 95; Native passive hooks: 20; enabled PASSIVE with no behavior hook: 75.
- AI-eligible catalog pool: 266. Strict full-card V19 behavioral parity certification remains **0/266**.
- The current pool must not be described as training-ready while 75 enabled PASSIVE cards have no Native behavior hooks and the full parity/training work is incomplete.

See `NATIVE_CARD_IMPLEMENTATION_AUDIT_V0.33.md` for the full catalog and per-batch boundaries.

## Previous shared-engine tasks

- Task31 capture/removal pipeline: implementation closed with documented environmental/cross-card and differential boundaries.
- Task32 dynamic movement: implementation closed with all-profile/nested response boundaries.
- Task33 resurrection/promotion: implementation closed for pinned-profile focused paths; environmental capture history/Colossus-core restrictions remain.
- Task34 multi-position representation: shared identity/alternate branch and 3x3 Omega physical footprint focused runtime closed; Quantum source-specific candidate support and Omega passive card behavior remain open.
- Task35 uniform candidate chance policy: candidate-choice nodes use uniform `1/n`, without reproducing V19 raw-word modulo/floor-bucket artifacts. Exact Quantum alternate candidate support, complete conditional chance inventory and four dedicated candidate fixtures remain open as documented in v0.32.

## Next work

Continue with the next ten ACTIVE cards in the existing catalog/audit order, preserving all six AI exclusions. Keep source-derived implementation scope separate from strict full-card parity certification. Do not spend effort on matching V19 seed/PRNG streams.
