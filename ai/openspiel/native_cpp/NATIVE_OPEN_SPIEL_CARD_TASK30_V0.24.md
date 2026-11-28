# Native OpenSpiel Card Task 30 — v0.24

## Summary

Task `NATIVE-CARDS-30` registers the final eight enabled ACTIVE card IDs in the pinned V19 Catalog sequence. Native Registry coverage is now **171/171 enabled ACTIVE card IDs after the six AI exclusions**. This is handler-registration coverage, not a claim of complete V19 behavioral parity or runtime readiness.

## Cards and implemented source paths

| Card | Native source path |
|---|---|
| Don Quixote | Transform an allied Rook into Don Quixote with Knight geometry. |
| Taboo | Select an allied Queen and a destination; at the owner turn boundary sacrifice the surviving Queen and spawn Native monster installations at its square and the selected square, subject to blocker/open-cell checks. |
| Medium | Transform an eligible Native minor; update a stored movement-type proxy from supported directly captured identities. |
| Roller | Record ordinary orthogonal Rook travel during the activation turn; install persistent highway-trail cells and permit continuous orthogonal highway rays for supported non-large pieces. |
| File Conveyor | Select a file; under the pinned October-27 source contract it is active immediately and moves a contiguous single-cell chain at the current owner turn boundary. |
| Ice King | Freeze both King-role identities through the common three-own-turn freeze lifecycle. |
| Seal | Select an enemy non-King identity; apply `grapplerBound` at the caster's next turn start and release it on another allied ordinary move. |
| Transmission Tower | Transform an eligible allied Native minor; allow supported allied non-large, non-Pawn-family pieces to relocate to empty cells adjacent to the Tower. |

## Static audit

- Native card Registry entries: **171**.
- Enabled ACTIVE Catalog IDs after exclusions: **171**.
- Missing ACTIVE handler registrations: **0**.
- Unique action feature tokens: **172** (171 handlers plus synthetic `trolley-response`).
- Variant type channels: **60**; Task30 adds `don-quixote`, `medium`, and `transmission-tower`.
- Model input tensor: **35,157** features, derived from source constants only; not runtime verified.
- Task30 turn-boundary, Roller movement-record, Medium capture-memory, Task30 state-validation and highway-trail validation paths are present.
- Exclusion policy unchanged: `pawn-storm`, `hypocrisy`, `emergency-evacuation`, `cleanup`, `portal-gun`, `premove` remain excluded; Death Squad remains eligible; Draft selection remains excluded.

## Explicit scope boundaries

1. **Don Quixote:** Knight geometry is implemented, but V19's automatic Windmill-seeking/random-priority rampage is not.
2. **Taboo:** Native monster installations approximate V19 crush/spawn behavior; overlapping installations, all protection combinations and special terrain interactions are not established.
3. **Medium:** The implementation stores a movement-type string, not V19's full movement-memory metadata. The update hook covers supported direct captures that remove a piece identity; en-passant, large-body fractures, scripted removals and unsupported movement identities are not certified.
4. **Roller:** Only ordinary orthogonal Rook moves are recorded. Castling, multi-segment portal/teleport travel, large pieces and every special movement path are not covered.
5. **File Conveyor:** A single-cell column-chain model is used. If a large identity is present in the selected file, the conveyor skips movement rather than corrupting the footprint. Full V19 large-piece, installation, terrain and capture interactions remain open.
6. **Ice King:** The handler expects exactly two King-role identities and uses the shared Native freeze contract; unusual positions with additional/missing King-role identities fail closed.
7. **Seal:** Shared `grapplerBound` is used. Timing and release behavior for every special/non-move action is not differentially validated.
8. **Transmission Tower:** Large pieces and Pawn-family users are excluded because the current single-square move executor cannot safely reproduce their full V19 footprint/eligibility rules. Special terrain and multiple-tower interactions remain open.
9. All OpenSpiel chance behavior in the larger port is not seeded-V19 RNG parity. The current Task30 handlers do not claim seeded RNG replay.

## Consolidated next step

There are no remaining enabled ACTIVE card IDs missing a Native Registry entry after the six exclusions. The next task should therefore be a **consolidated closeout/readiness audit**, not another card batch: action-generation completeness, fail-closed active handlers (notably Replay), state/observation consistency, special move/capture hook coverage, chance semantics and the existing known gaps across Tasks 1–30. C++ build, Native runtime tests, V19 Oracle comparison, Differential Validation, full regression and Deep CFR remain deferred. Full-game training readiness is **not established**.
