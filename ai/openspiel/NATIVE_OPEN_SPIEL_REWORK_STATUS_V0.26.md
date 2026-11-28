# AugmentChess Native OpenSpiel — Current Status (v0.26 / Task 31)

Date: 2026-11-25  
Base: v0.25 current rework snapshot  
Latest implementation task: `NATIVE-CARDS-31`

## Scope and policy

- Fixed eligible AI catalog: 266 cards = 171 ACTIVE + 95 PASSIVE.
- ACTIVE Registry: 171/171 registrations. This is registration coverage, not a complete-functionality claim.
- AI exclusions remain: `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`.
- Death Squad remains eligible; Draft selection remains excluded.
- Pinned V19 source SHA-256 remains `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`.

## Task 31 implementation

Task 31 adds a common event-based capture/removal model. A removal event snapshots identity and contact data before mutation, distinguishes complete identity removal from large-body fracture, and dispatches post-removal effects only after the state mutation.

Integrated paths include ordinary capture, En passant, Checker Jump, Portal entry/exit targets, final-HP health removal, large-piece contact damage, explosion chains, Gale, Periodic Collapse, and Black Hole automatic occupant removal. Ten assigned cards are connected: Mistake, Poisoned Pawn, Suicide Bomber, Transcendence, Trojan Horse, High Ground, Evasion, Counterattack, Gale, and Periodic Collapse.

Periodic Collapse was corrected to process exact cell hits. A single hit to a large footprint fractures the body instead of deleting the identity; full removal occurs only when the large-body damage rule removes the identity. Installations and cell-bound pending triggers are cleared on collapsed cells.

## Task 31 is not fully V19-equivalent yet

- Evasion does not yet intercept every V19 capture contract: some En passant, Portal-entry, Checker Jump, multi-target and large-body combinations remain.
- Mistake, Evasion and Transcendence seeded chance/RNG parity is deferred to Task 35.
- Generic V19 capture reactions such as Vigilance, Wizard mana, Magic Girl surge/refresh and Pawn-capture notes are not all reproduced. Recurrence/Undead resurrection belong to Task 33.
- Quantum branch resolution before collapse belongs to Task 34.
- Environmental terminal/Reaper/Democracy consequences are not yet differentially proven for every automatic removal cause.
- Individual card oracles and complete regression were intentionally not run.

See `NATIVE_TASK31_CAPTURE_PIPELINE_REPORT_V0.26.md` and `native_cpp/NATIVE_OPEN_SPIEL_CARD_TASK31_V0.26.md` for the precise code paths and boundaries.

## Basic build/runtime check

- Clang C++20 `-O0` shared-library build: PASS.
- OpenSpiel 2.0.2 game registration and basic runtime smoke: PASS.
- Initial actions 20; observation/information tensor 36,309 each; clone PASS.
- Full behavior parity, per-card suites, full regression and Deep CFR were not run.

## Next task

Continue Task 31 closeout before Task 32. Do not treat this checkpoint as completion of all ten cards' V19 behavior.
