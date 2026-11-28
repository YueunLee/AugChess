# Native OpenSpiel Card Task 26 — v0.20 (Implementation Only)

## Batch

Base: v0.19 / `NATIVE-CARDS-25`  
Task: `NATIVE-CARDS-26`  
Cards: `rule-bombs, rule-ticket, sacrifice, scarecrow, schrodinger-pawns, socialism, spy, stealth, submerge, substitution`  
Registered Native card handlers: **133**  
Enabled catalog IDs after the six AI exclusions: **266**  
Enabled ACTIVE cards after exclusions: **171**  
Eligible ACTIVE cards without a Native handler: **38**

## Implemented source paths

- Rule Bombs: 14 central candidate squares; sequential OpenSpiel chance picks three distinct bomb squares. A supported ordinary move landing on a bomb square triggers a five-cell cross blast, with the occupant at the selected square ignored as installation-time occupant.
- Rule Ticket: stores one selected rule and applies it at the owner's next turn start. Native currently exposes only four supported rule choices: Portal, Recycling, Revelation and Periodic Collapse.
- Sacrifice: ordered pair of own ordinary pieces; remove the higher Native material-value piece and grant the lower piece protection for two of its next turn starts.
- Scarecrow: sacrifice an eligible own ordinary piece and create a blocking/reserved scarecrow installation on its square; reservation countdown advances after the opponent completes a move and becomes active after three such boundaries.
- Schrodinger's Pawns: sequential uniform OpenSpiel chance selects up to four eligible allied Pawns; each gets a one-square-behind alternate-position marker and the current-turn no-capture status.
- Socialism: activate at the owner's next turn start; map supported ordinary non-royal/non-King-role pieces to Pawn geometry for two complete rounds (four plies).
- Spy: select exactly min(2, eligible visible enemy Pawn identities); on supported standard Pawn promotion, transfer the promoted piece to the spy owner.
- Stealth: mark one allied Bishop hidden from the opponent while it is the opponent's turn; true board identity remains unchanged and information projection hides it.
- Submerge: mark an eligible allied ordinary piece hidden from the opponent until an enemy becomes adjacent; the refresh hook clears the status at adjacency.
- Substitution: for the remainder of the current owner turn, generate same-effective-type ordinary allied/enemy swap actions; executing the swap consumes the move/turn.
- NativeCardToken: unique nonzero action-feature tokens are maintained one-to-one with all 133 registered card handlers.

## Explicit chance transitions

- `rule-bomb-roll`: One OpenSpiel chance choice among remaining central candidate indices per bomb; three distinct selections without replacement.
- `schrodinger-pawn-roll`: One OpenSpiel chance choice among remaining eligible Pawn identities per selected Pawn, at most four selections without replacement.

## Model input dimensions

All values are derived from C++ source constants and offsets. They are **not runtime verified**.

| Quantity | Value |
|---|---:|
| Base piece channels | 12 |
| Variant type channels | 50 |
| Piece attribute channels | 62 |
| Installation channels | 5 |
| Terrain channels | 1 |
| Board stride | 130 |
| Board feature size | 8,320 |
| Metadata features | 1,264 |
| Candidate count feature index | 9,584 |
| Candidate row offset | 9,585 |
| Candidate row features | 12 |
| Action cap | 2,000 |
| Total tensor size | **33,585** |

## Known scope boundaries

- Rule Ticket is deliberately partial: source V19 exposes a larger dynamically filtered Rule-card pool and, for current balance profiles, a seeded four-candidate offer. Native currently exposes a fixed subset of four implemented rules and does not reproduce the source candidate-pool filtering or seeded offer.
- Rule Bombs detonate only when a supported ordinary move ends on a selected bomb square. Special movement, scripted movement, automatic movement, large-body swept captures and all installation-interaction paths are not comprehensively intercepted. Chance uses OpenSpiel outcomes and not the V19 seeded RNG stream.
- Sacrifice material ranking uses the Native orthodox value table and a fallback value for recognized variants, not the complete V19 pieceCombatValue catalogue. The protection path is counted at the protected side's next turn starts; other removal/stacking effects need differential validation.
- Scarecrow is represented as a BoardInstallation blocker with reserved/active statuses rather than a complete V19 board piece identity. Its standard installation movement/capture interactions and decisive-capture interactions are not fully mirrored.
- Schrodinger's Pawns stores one alternate-square marker per Pawn. It does not implement true simultaneous two-square occupancy, alternate attack geometry or full uncertainty branches; no-capture applies to the supported current-turn movement path.
- Socialism changes only supported ordinary single-cell movement geometry. Royal/King-role pieces, large pieces, special movement, automatic movement, castling and all extended type-specific V19 rules are not comprehensively included.
- Spy ownership conversion is attached to standard Native Pawn promotion only; special promotions and scripted type changes are not covered. The selected Pawns are stored as state metadata, not a separate hidden identity store.
- Stealth/Submerge use viewer-scoped FEN/information-state projection and ordinary target filtering. Special capture, threat-map, installation, auto-trigger and all alternate observation pathways are not proven noninterfering.
- Submerge excludes royal/King-role, large and board-object targets. Its release condition currently checks Native square adjacency; source large-body adjacency and nonstandard neighbor semantics are not fully replicated.
- Substitution is limited to supported same-effective-type, non-royal, non-King-role, non-large ordinary pieces. Special movement, castling, installation movement and variant-specific swap restrictions are not comprehensively covered.
- All newly added random paths are explicit OpenSpiel chance distributions. They do not replay source V19 seeded random-number streams.

## Static verification status

- `registry_and_effect_paths`: `SOURCE_STATIC_CHECKS_ONLY`
- `task26_registry`: `PASS_10_OF_10_REGISTERED_TO_ENUMERATETASK26_AND_APPLYTASK26`
- `card_action_tokens`: `PASS_133_UNIQUE_NONZERO_TOKENS_EXACTLY_MATCH_133_REGISTRY_IDS`
- `chance_transitions`: `PASS_RULE_BOMB_AND_SCHRODINGER_PAWN_CHANCE_BRANCHES_PRESENT`
- `schema_allowlist_and_statuses`: `PASS_TASK26_ATTRIBUTES_STATUSES_AND_STRING_ENUMS_CHECKED`
- `turn_boundary_source_alignment`: `PASS_SACRIFICE_SCARECROW_SOCIALISM_AND_SUBSTITUTION_BOUNDARIES_STATICALLY_INSPECTED`
- `catalog_order_and_exclusions`: `PASS_266_ENABLED_171_ACTIVE_AND_SIX_EXCLUSIONS_CHECKED`
- `cpp_lexical_structure`: `PASS_PYGMENTS_DELIMITER_SCAN_ONLY_NOT_COMPILATION`
- `task_ledger_json`: `CHECKED_IN_PACKAGING_PASS`
- `catalog_json`: `CHECKED_IN_PACKAGING_PASS`
- `zip_integrity`: `CHECKED_IN_PACKAGING_PASS`
- `cpp_build`: `NOT_RUN_BY_USER_REQUEST`
- `native_tests`: `NOT_RUN_BY_USER_REQUEST`
- `v19_oracle_generation`: `NOT_RUN_BY_USER_REQUEST`
- `differential_comparison`: `NOT_RUN_BY_USER_REQUEST`
- `full_regression_suite`: `DEFERRED_BY_USER_REQUEST`
- `deep_cfr_training`: `BLOCKED_PENDING_FULL_GAME_READINESS_AND_CONSOLIDATED_VALIDATION`

Source-level checks only. No C++ compilation, Native runtime tests, V19 Oracle generation, differential comparison, full regression suite or Deep CFR training was performed. Do not interpret the source implementation or static checks as proof of V19 behavioral parity. Consolidated validation remains deferred.

## AI policy preserved

Excluded from all AI card pools: `pawn-storm`, `hypocrisy`, `emergency-evacuation`, `cleanup`, `portal-gun`, `premove`. Death Squad remains eligible. Draft selection remains outside the AI action space.

## Next batch

`NATIVE-CARDS-27` (10 IDs, Catalog order): `suicide-bomber, traitor, transcendence, trojan-horse, trolley, twins, ultimatum, vanish, vortex, winter-kingdom`.
