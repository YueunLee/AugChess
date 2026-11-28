# Native OpenSpiel Card Task 29 — v0.23

## Scope

Ten sequential enabled ACTIVE cards from the pinned Catalog were added to the Native OpenSpiel source. This is an implementation-only snapshot. No C++ build, Native runtime test, V19 oracle, differential validation, full regression, or Deep CFR training was run.

## Cards

1. **`replay`** — Replay is registered but deliberately exposes no selection because the current Position schema does not retain a reversible full-move/action-history snapshot; Apply fails closed with an explicit error.
2. **`slime`** — Slime transforms an allied Rook into a three-square orthogonal jumping piece.
3. **`trickster`** — Trickster transforms an allied Rook into a piece using a Knight-move proxy stored in tricksterMoveType.
4. **`recurrence`** — Recurrence chance-selects one eligible allied non-Pawn identity and stores its original type and owner marker for a future recurrence lifecycle; automatic resurrection is not implemented yet.
5. **`reversal`** — Reversal sacrifices an allied Knight or Bishop and swaps Rook/Bishop geometry for the current turn through a timed global rule.
6. **`miracle`** — Miracle sacrifices an allied Bishop and converts currently geometrically reachable enemy non-Royal/non-King pieces to the acting side.
7. **`parrot`** — Parrot transforms an allied Rook into a piece using a fixed Knight-move proxy; dynamic imitation of a chosen/last-seen type is not implemented.
8. **`solidarity`** — Solidarity enables one-time same-side Knight/Bishop exchange actions during the current turn and consumes the rule when used.
9. **`grappler`** — Grappler transforms an allied Queen into a Queen-geometry Grappler after sacrificing an allied minor piece; pull/drag effects are not connected.
10. **`revolving-door`** — Revolving Door transforms an allied Rook into a Rook-geometry piece and rotates the eight surrounding cells clockwise at the owner's turn boundary, preserving the moved identities.

## Static inventory

- Registered Native card handlers: **163**
- Unique action-feature tokens: **164**
- ACTIVE enabled cards after the six exclusions: **171**
- ACTIVE cards without a registered handler: **8**
- Next batch: `don-quixote, taboo, medium, roller, file-conveyor, ice-king, seal, transmission-tower`

## Model input layout (source-derived; not runtime verified)

| Field | Value |
|---|---:|
| Base piece channels | 12 |
| Variant type channels | 57 |
| Piece attribute channels | 75 |
| Installation channels | 5 |
| Terrain channels | 1 |
| Board stride | 150 |
| Board feature size | 9600 |
| Metadata features | 1284 |
| Candidate-count feature index | 10884 |
| Candidate-row offset | 10885 |
| Candidate-row features | 12 |
| Action cap | 2000 |
| Total tensor size | **34885** |

## Known limitations

- Replay is not operational: move-history snapshots are absent from Position, so the handler is fail-closed and produces no legal card action.
- Recurrence stores a selected identity/type marker but the later capture/death hook that should restore or recur that identity is not implemented.
- Trickster and Parrot use a fixed Knight movement proxy rather than V19's full movement-type memory/selection and stateful imitation behavior.
- Grappler currently has Queen geometry but no capture/pull/drag response that relocates an opposing piece.
- Miracle uses currently legal geometric attack reach and converts the supported enemy pieces immediately; V19's exact target filtering, trigger timing, and special-piece interactions have not been differentially verified.
- Reversal is represented by a one-turn Rook/Bishop geometry swap; unsupported variants, large bodies and non-geometric effects are outside this handler.
- Revolving Door rotates only when all eight surrounding cells lie on the board, and moves the current eight cells as a single identity-preserving permutation; overlapping doors and special installations have not been fully reconciled with V19.
- Slime uses an orthogonal three-square jump; collision/occupancy and special terrain interactions require runtime differential validation.
- Solidarity is limited to same-side Knight/Bishop exchanges and does not model every V19 solidarity-eligible pair.
- No C++ build, Native runtime execution, V19 oracle, differential comparison, full regression, or Deep CFR training was run; this is source-only implementation plus static packaging verification.

## Preserved policies

AI exclusions remain `pawn-storm, hypocrisy, emergency-evacuation, cleanup, portal-gun, premove`. Death Squad remains eligible. Draft selection remains outside the AI action space. The implementation batch size is ten, and task order follows Catalog order.

## Validation

Static source inspection, JSON parsing, lexical delimiter scanning, registry/token checks, and ZIP integrity checks were performed. These checks do not establish C++ buildability or V19 behavioral equivalence. Consolidated runtime validation remains deferred.
