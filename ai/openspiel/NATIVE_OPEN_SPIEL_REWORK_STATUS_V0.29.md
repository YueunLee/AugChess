# AugmentChess Native OpenSpiel — Current Status (v0.29 / Task 33 closeout)

Date: 2026-11-26  
Base: v0.28 Task 32 Dynamic Piece Movement closeout  
Latest implementation task: `NATIVE-CARDS-33` (Recurrence, Recycling and transformed-piece promotion)

## Scope and preserved policy

- Eligible AI catalogue: 266 cards = 171 ACTIVE + 95 PASSIVE.
- ACTIVE Registry: 171/171 registrations; registration coverage is not a claim of complete functionality.
- AI exclusions remain exactly: `cleanup`, `emergency-evacuation`, `hypocrisy`, `pawn-storm`, `portal-gun`, `premove`.
- Death Squad remains eligible; Draft selection remains excluded.
- Pinned V19 source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`.

## Task 31 — Capture / Removal Pipeline

Implementation closed. `NativeRemovalEvent` distinguishes complete identity removal from large-body fracture and connects ordinary capture, En passant, Checker Jump, Portal, multi-target contact metadata, large-piece hits, explosion chains and automatic removals. Evasion uses the capture-contact/chance/relocation/resumed-move contract. See `NATIVE_TASK31_CAPTURE_PIPELINE_REPORT_V0.27.md`.

## Task 32 — Dynamic Piece Movement

Implementation closed. Trickster, Parrot, Don Quixote, Grappler and Parry use the shared movement/transition layer, including special movement and capture-defense chances. Exact seeded V19 RNG parity and broader multi-target cross-card cases remain Task 35 / later cross-card work. See `NATIVE_TASK32_DYNAMIC_MOVEMENT_REPORT_V0.28.md`.

## Task 33 — Resurrection and Promotion: implementation closed

- Recurrence snapshots the removed identity and its metadata/effects, restores the same identity on the first eligible home-rank row, restores supported 2×2 footprints, and persists a `pending-recurrence` snapshot when no placement is currently available.
- Successful Recurrence restoration removes that same identity from the capturing player's Recycling capture-history bucket.
- Recycling records direct capture history before card acquisition, keyed by capturer color and storing `{pieceId,type}`. Promotion reads the opponent's capture bucket, offers supported eligible variants subject to the V19 exclusion list, and consumes the selected entry.
- Base-type mapping is source-aware: Amazon→Queen, Missionary→Bishop, Monster→Pawn; other supported variants use their actual variant as base type. Big Bishop promotion requires a free 2×2 footprint.
- Final Weapon Amazon promotion, Field Promotion's Recycling + second-capture requirement, and Mutation's second-Monster chance are connected.

### Task 33 build and focused smoke

- C++20 `-O0` shared-library build against OpenSpiel 2.0.2 / CPython 3.13.5: PASS.
- Task 33 focused smoke: PASS (Recurrence identity/row fallback/2×2 body; Recycling variants and capture history; Final Weapon; Field Promotion; Mutation twin summon).
- Task 32 focused regression smoke: PASS.
- Task 31 Evasion regression smoke: PASS.
- OpenSpiel initial runtime: 20 legal actions; observation/information tensors 36,309; clone PASS.
- Two pre-existing Task 27 dangling-else compiler warnings remain; no errors.

## Explicit deferred boundaries

- Task 34: 3×3 Omega and Schrödinger/Quantum multi-position identity representation.
- Task 35: exact seeded V19 RNG and chance outcome mapping, including Recurrence target/return-square selection and Mutation twin placement. Current Recurrence return selection uses the first source-ordered cell in the first eligible row pending this chance integration.
- D4/Synchronization and Colossus-core Recurrence landing restrictions are not exhaustive.
- Recycling history update is currently tied to direct capture events; exact ledger parity for all environmental/scripted/simultaneous removal causes remains pending cross-card work.
- Full V19 differential matrices, complete project regression, optimized Release build and Deep CFR remain deferred.

See `NATIVE_TASK33_RESURRECTION_PROMOTION_REPORT_V0.29.md` and `native_cpp/TASK33_BUILD_AND_SMOKE_V0.29.txt`.

## Next task

**Task 34 — Multi-position Piece Representation**: Quantum Mechanics and Schrödinger's Pawns.
