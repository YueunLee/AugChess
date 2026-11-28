# NATIVE-CARDS-23 — v0.17 implementation report

## Scope

Implemented the next ten enabled ACTIVE cards in pinned catalog order:

- `evasion`
- `fanatical-ritual`
- `football`
- `freeze`
- `gale`
- `hallucination`
- `high-ground`
- `horse-riding`
- `icbm`
- `idol`

This is a source-implementation batch. The current implementation remains a restricted Native development slice, not a claim of complete V19 parity.

## Implemented source paths

- **Evasion** — explicit OpenSpiel chance selection of one eligible allied single-square piece. A marked piece may escape one supported direct capture through a second chance transition over adjacent empty squares. The marker is consumed on escape.
- **Fanatical Ritual** — explicit chance selection among enemy non-royal, non-wall piece anchors, followed by conversion to Fanatic. Supported large-body targets are reduced to a single-square body before conversion, with known attribute cleanup limits below.
- **Football** — explicit chance placement. The preferred candidate set is the open central 2×2; when unavailable, candidates are restricted to the nearest open squares under the implemented center-distance metric. The outcome installs an unowned Football installation.
- **Freeze** — checks the opposing army threshold (`>4` under the currently encoded profile), then chooses up to three distinct eligible non-royal enemy piece anchors sequentially without replacement through explicit chance transitions. A frozen piece cannot move or be captured through the Native protection predicate. The three-turn counter ticks when the frozen side completes a turn.
- **Gale** — stores a three-count pending rule and resolves at the owner's next-turn boundary. At resolution, pieces with no adjacent other piece are removed; adjacency is evaluated across both colors and supported large-piece footprints.
- **Hallucination** — adds a five-turn viewer-scoped effect. The affected viewer receives a Queen-like projection for pieces of the shown color in the observation/information-state projection; underlying piece identities and movement types are not rewritten.
- **High Ground** — marks the central 2×4 region (eight cells). The normal capture legality and attack-destination paths block captures into that region from outside it, with the Merchant attacker and Merchant target exceptions applied consistently in both paths.
- **Horse Riding** — adds Knight offsets to Native-recognized King-role pieces for the card owner's current turn. The one-turn color effect is removed by the shared turn-boundary cleanup.
- **ICBM** — selects an own Queen and records the first enemy Queen found in Native board order as the target. At the owner's due turn (`currentPly + 2`), the launcher is sacrificed and the target-centered 3×3 footprint is removed, with terminal royal-removal handling.
- **Idol** — transforms a selected own non-royal Queen identity into an Idol while retaining its piece identity. Idol uses the Queen movement branch. A non-Idol allied piece that began its move adjacent to an allied Idol may receive one Encore if a legal continuation exists; an owner-scoped marker prevents a second Encore in that turn and is cleared when the turn ends.

## Stochastic modelling

The four random selection effects introduced in this batch (`evasion`, `fanatical-ritual`, `football`, and `freeze`) are represented by explicit OpenSpiel chance states. Freeze is sequential and without replacement. As in earlier batches, these chance states model the declared Native outcome sets; they do not replay the original JavaScript engine's seeded RNG stream.

## Source-derived model-input dimensions

| Quantity | v0.17 value |
|---|---:|
| Base piece channels | 12 |
| Variant type channels | 49 |
| Piece attribute channels | 58 |
| Installation channels | 5 |
| Terrain channels | 1 |
| Board stride | 125 |
| Board features (`64 × 125`) | 8,000 |
| Metadata features | 1,200 |
| Candidate-count feature index | 9,200 |
| Candidate row offset | 9,201 |
| Candidate row width | 12 |
| Action cap | 2,000 |
| Tensor size (`9,201 + 2,000 × 12`) | 33,201 |

These dimensions are derived from the C++ source constants and tensor layout. They are not runtime-confirmed.

## Static checks completed

- All ten Task 23 IDs have exactly one Native registry entry and resolve to the Task 23 selection/application handlers.
- The Task 23 effect code contains the selection/application branches for all ten IDs.
- State validation and chance-outcome handling contain Task 23 state kinds.
- Turn-boundary handling contains Freeze, Gale, Hallucination, ICBM and Idol lifecycle updates.
- The observation/information-state feature projection contains Task 23 feature writes.
- The six AI card exclusions and Death Squad eligibility were preserved; draft selection remains outside the AI action space.
- Ledger JSON, catalog JSON, ZIP integrity and checksum are checked in the accompanying packaging pass.

No C++ compilation, Native runtime test, V19 oracle generation, differential comparison, full regression suite or Deep CFR training was run. Verification remains deferred to the consolidated validation stage.

## Known scope boundaries and limitations

- **Evasion:** large pieces are excluded from the random selection and supported escape path. The Native implementation covers the ordinary direct-capture path; en-passant, portal, multi-cell, and other special capture windows are not established as equivalent to V19.
- **Fanatical Ritual:** the candidate pool is limited to Native-recognized enemy piece anchors and excludes royal pieces and Walls. Large-body normalization and ability-attribute cleanup cover only the explicit Native-supported taxonomy; every V19 piece-family conversion side effect is not represented or verified.
- **Football:** placement candidates account for ordinary occupancy, supported blocking installations, collapsed cells, large-body occupancy, portals and Crown-ground reservations. Hidden/concealed occupancy, every reservation overlay, and all installation interactions are not represented.
- **Freeze:** the current target pool and threshold follow the pinned profile encoded in source. Cross-effects involving Vigilance, automatic captures, multi-cell targets, unusual removal paths and exact V19 duration ordering remain unverified.
- **Gale:** isolated-piece detection and the delayed boundary are implemented, but removals are not certified against every source-specific death hook (including all Reaper accounting, automatic effects, and simultaneous terminal conditions).
- **Hallucination:** the effect is a viewer-specific observation projection only. It does not mutate actual piece identity or movement. Full information-set noninterference, FEN/UI presentation parity, history/reveal interactions and every private-observation path remain unverified.
- **High Ground:** the central 2×4 rule and Merchant exceptions are connected to the ordinary capture-legality and attack-destination paths. Portal traversal, large-body landing/capture, jumps, en-passant, and other special capture channels are not fully integrated.
- **Horse Riding:** Knight offsets are added to King-role identities recognized by the current Native taxonomy. Other V19 King-role or state-derived movement classes not represented in Native remain unsupported; cross-effects with castling and special movement are unverified.
- **ICBM:** Queen selection uses Native `EffectiveType` and board-order target selection. Queen-identity overlays, target changes before resolution, all large-body footprint combinations, Reaper/Vigilance death accounting, and special explosion/capture interactions are not certified.
- **Idol:** Encore is integrated into the ordinary completed-move path and uses a single owner-turn marker. Forced moves, nested response windows, automatic movements, multiple simultaneous action windows and every multi-effect timing combination are not fully integrated.
- **All ten cards:** stochastic outcome semantics, timers, interaction ordering, exact source RNG behavior and information-state parity remain subject to consolidated V19 differential validation.

## AI pool and readiness

The following exclusions remain unchanged: `pawn-storm`, `hypocrisy`, `emergency-evacuation`, `cleanup`, `portal-gun`, and `premove`. Death Squad remains eligible. Draft selection remains excluded. The Native registry now contains 103 card handlers; 163 enabled catalog IDs after exclusions remain without a registered handler, including 68 enabled ACTIVE cards.

Full-game Deep CFR remains blocked pending completion of the remaining eligible action/effect paths and consolidated runtime validation.

## Next task

`NATIVE-CARDS-24`, next ten enabled ACTIVE IDs in catalog order: `insight`, `joker`, `macho-chess`, `missionary`, `mistake`, `mistake-card`, `monster`, `necromancy`, `othello`, `palace`.
