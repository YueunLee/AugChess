# Native OpenSpiel — 30 ACTIVE Cards Implementation Batch (v0.12)

## Status

**Implementation source update only. Validation is intentionally deferred at the user's request.**

No C++ build, Native test, V19 oracle generation, differential comparison, or full regression suite was run for v0.12. The previous v0.10 test result does not validate v0.11 or v0.12. The archive and manifest are delivery-integrity checks only.

## Added card IDs

1. `alekhine-machine-gun`
2. `armistice`
3. `baby-bear`
4. `black-hole`
5. `collapse`
6. `conscription`
7. `constitutional-monarchy`
8. `cool-guy`
9. `prophecy`
10. `desperado`
11. `dragon`
12. `eastern-policy`
13. `exile`
14. `feudal-contract`
15. `frenzy`
16. `grasshopper`
17. `highway`
18. `jester`
19. `judgment`
20. `lobster`
21. `log`
22. `ordination`
23. `pegasus`
24. `standard-bearer`
25. `taunt`
26. `castling`
27. `ice-sheet`
28. `reverse-pawns`
29. `saturation`
30. `severance`

All 30 IDs were read from the pinned `card-catalog-v19.json` and confirmed as enabled `ACTIVE` cards. None is one of the six AI exclusions: `pawn-storm`, `hypocrisy`, `emergency-evacuation`, `cleanup`, `portal-gun`, or `premove`. Draft selection remains outside the AI action space. `horse-riding` was not selected because it is `PASSIVE / ON_ACQUIRE`; `crown` was not selected because its V19 card resolution requires a chance-selected square.

## Source implementation added

The C++ source now contains the following implementation paths:

- **Action registration and identity:** 30 new IDs in `NativeCardRegistry`, `NativeCardToken`, and the pinned-catalog eligibility guard. The source registry count is 73 IDs (13 previous + 30 v0.11 + 30 v0.12).
- **Card actions:** per-card target enumeration and effect application, including no-target cards, one-square cards, and ordered two-square Feudal Contract selection.
- **Piece changes:** Baby Bear, Prime Minister, Dragon, Cannon, Grasshopper, Jester, Cardinal, Lobster, Log, Pegasus/Unicorn and Standard Bearer variants/state.
- **Movement/capture hooks:** Cannon screen capture; Grasshopper jump-over-first-occupant; Cardinal diagonal edge reflection; Lobster one-step forward/diagonal geometry; Standard Bearer pawn-like movement; Dragon special geometry; ice-sheet one-step restriction; Highway/Saturation/Cool Guy scoped effects; Desperado/Frenzy forced continuation; and Feudal Contract counterstrike path.
- **Board and global effects:** Black Hole installations and landing resolution; Armistice lifecycle; Collapse scheduling/progression; Conscription pawn placement; Prophecy countdown/terminal state; Taunt, Reverse Pawns, Highway and Saturation effect state; delayed Exile/Judgment state; Log turn-start rolling; Ice Sheet/Severance expiry; and turn-boundary updates for the new effects.
- **Observation state:** two additional piece-attribute channels and global metadata features for selected v0.12 effects.

These are source-level implementation paths, not claims that every V19 edge case or interaction is already exact.

## Source-level observation layout

| Quantity | Source value |
|---|---:|
| Base piece channels | 12 |
| Variant type channels | 44 |
| Piece attribute channels | 51 |
| Installation channels | 5 |
| Terrain channels | 1 |
| Board stride | 113 |
| Board feature size | 7,232 |
| Metadata feature size | 842 |
| Candidate-count feature index | 8,074 |
| Candidate-row offset | 8,075 |
| Candidate row width | 12 |
| Action cap | 2,000 |
| Information-state tensor size | 32,075 |

These values are read from the edited constants and feature layout. They have **not** been confirmed by constructing a runtime tensor in this revision.

## Explicitly incomplete / requires consolidated verification

1. **Baby Bear retaliation:** growth to Bear and a two-retaliation counter are represented, but capture-triggered attacker removal, Bear relocation, retaliation decrement and the owner-turn movement lock are not integrated.
2. **Alekhine Machine Gun:** the Queen/two-Rook alignment protection case is represented; all V19 selection, role and protection-interaction edge cases remain unverified.
3. **Feudal Contract:** current candidates cover ordinary Pawn, Fanatic and Standard Bearer as the contracted Pawn subset. The action path supports ordinary Pawn, Fanatic and Standard Bearer. If an available Feudal Contract coexists with an own V19 Pawn-family `berolina-pawn` or `squire`, the Native state guard rejects the whole state rather than silently omitting those candidates.
4. **Exile and Judgment:** delayed return and occupied-origin retry state are represented, but all source rescheduling, occupancy and interaction cases remain unverified.
5. **Special movements and effects:** Dragon, Grasshopper, Lobster, Cardinal, Cannon, Log, Standard Bearer, Desperado and Frenzy are implemented at source level, but exact legal-action sets and cross-effect interactions are not established.
6. Previous v0.11 gaps remain: Eagle chance-selected placement, Stake's chance-selected Evasion destination, and Reaper death events not caused by ordinary direct move captures.
7. Trigger/response windows, private information, chance histories, perfect recall and complete restricted-profile interactions remain outside the current executable subgame.

## Current counts and training status

- Eligible catalog IDs after the six exclusions: 266.
- Registered Native handler IDs: 73.
- Eligible IDs without a registered handler: 193.
- These counts describe registry coverage only; they do not describe verified or complete card semantics.
- Full restricted-profile parity: **BLOCKED**.
- Full-game Deep CFR training: **DISABLED / BLOCKED**.

## Deferred verification

The following were intentionally not run:

- C++ compilation / Native plugin build;
- Native targeted tests;
- V19 source oracle generation;
- source-vs-Native differential comparisons;
- full regression suite.

These will be performed together in the later consolidated verification pass, as requested.

## Files

- `ai/openspiel/native_cpp/augment_chess_v19_native_pieces.cc`
- `ai/openspiel/native_cpp/NATIVE_OPEN_SPIEL_THIRTY_ACTIVE_CARDS_V0.12.md`
- `ai/openspiel/NATIVE_PORT_TASKS.json`
- `ai/openspiel/native_cpp/NATIVE_OPEN_SPIEL_THIRTY_ACTIVE_CARDS_V0.12.sha256`

