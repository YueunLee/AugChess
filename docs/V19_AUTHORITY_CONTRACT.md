# V19 Authoritative Rule Engine Contract

Source: `main-LYmsSOQ5.js`; bytes: 23,537,302; SHA-256: `ab30934de0ae28caa5988dea17f29088f1ddda2cf961458db9b022aee5a8a47d`.

## 1. Root state

The exact root keys are `schemaVersion, rulesetVersion, position, pieceIdentity, cardState`. The schema version is `2`, and V19 ruleset identifier is `augment-authoritative-cards-v19`.

`position` is an Augment-base position, `pieceIdentity` preserves persistent instance identities and moved flags, and `cardState` stores the live card profile/inventories/pieces/effects/pending events/RNG state. The three representations must agree on piece occupancy and instance identities.

## 2. Structural contracts

| Object | Exact keys / constraints evidenced by source |
|---|---|
| `position` | `schemaVersion, variant, board, turn, castlingRights, enPassantTarget, halfmoveClock, fullmoveNumber, status, winner, termination`; variant `augment-base-no-cards-v2`; 8×8 board of encoded base pieces or null |
| `pieceIdentity` | `schemaVersion, gameId, nextOrdinal, board`; cell `instanceId, moved` |
| `cardState` | `schemaVersion, gameId, profile, board, pieces, inventories, draft, effects, pending, rng, salts` |
| `cardState.profile` | `engineVersion, catalogVersion, rulesetVersion, catalogHash` |
| `cardState.board` | `schemaVersion, pieceIds, installations, terrain` |
| `cardState.pieces[instanceId]` | `color, baseType, typeOverride, statuses, attributes` |
| owned card instance | `cardId, cardInstanceId, status, usesRemaining, acquiredPhase, attributes` |

Unknown extra keys are rejected by these exact-key validators. The current position status, king-survivor exceptions, position/piece identity consistency, card profile binding, inventory and RNG values are validated beyond simple JSON shape checks.

## 3. Player action contract

### Piece move
```json
{
  "schemaVersion": 1,
  "kind": "piece_move",
  "payload": {
    "from": "e2",
    "to": "e4",
    "promotion": null
  }
}
```
The payload keys are exact: `from`, `to`, `promotion`. The actor must be `white` or `black`, match `position.turn`, and the game must be active. Ruleset-specific movement, promotion and terminal-state validation happens in the transition pipeline.

### Card action
```json
{
  "schemaVersion": 1,
  "kind": "card_action",
  "payload": {
    "cardInstanceId": "ci1_<43 URL-safe characters>",
    "selection": {
      "schemaVersion": 1,
      "kind": "squares",
      "squares": [
        "e2"
      ],
      "choice": null
    }
  }
}
```
`cardInstanceId` identifies a particular inventory item, not just the card ID. Selection requires exact keys `schemaVersion`, `kind`, `squares`, `choice`; allowed kinds are `none`, `squares`, `choice`, and `squares_and_choice`. Each square must match `^[a-h][1-8]$`, at most 64 squares are allowed, and choice tokens match `^[a-z][a-z0-9_]{0,63}$`. The per-card `cardSelectionContractV19` must also match required square counts/step and choices.

### Card response
Pending effect windows may accept `card_response` with exact payload keys `windowId`, `windowVersion`, `choice`. It is not a normal board move and should not be generated unless the position has a matching pending action window.

## 4. Transition and resolution pipeline

The source path validates the incoming state; dispatches `piece_move` or `card_action` (and the response path where supported); runs card effects and card-aware base rules; finalizes pending/recurrence/turn lifecycle effects; normalizes special pieces and victory priorities; then validates the resulting authoritative state. Actions with random effects additionally depend on supplied/verified random reservations.

## 5. Static source entrypoints

- `assertCardSelection`: line(s) 186270
- `assertCardAction`: line(s) 186286
- `assertCardResponseAction`: line(s) 186300
- `assertAugmentBaseState`: line(s) 186668
- `assertPieceIdentityState`: line(s) 188114
- `assertAuthoritativeCardRuleStateV2`: line(s) 194663
- `createAuthoritativeCardRuleStateV2`: line(s) 194760
- `applyAuthoritativeCardRuleActionV2`: line(s) 219566
- `applyBaseAuthoritativeCardRuleActionV2`: line(s) 219211
- `applyFinalizedAuthoritativeCardRuleActionV2`: line(s) 219653
- `applyV19CardAction`: line(s) 203182
- `applyAuthoritativeCardGameActionV19`: line(s) 254650
- `cardSelectionContractV19`: line(s) 272177
- `selectionMatchesCardSelectionContractV19`: line(s) 272201

## 6. Important boundaries

- This is the V19 authoritative state/action API. It is distinct from the legacy worker API (`board` as piece-object matrix, `deckSlots`, `type: move/card`). Do not mix these formats.
- The game-level `applyAuthoritativeCardGameActionV19(game, actor, action, ...)` adds game configuration, RNG authority and replay options. Draft/room/client workflows are outside this engine's requested scope.
- The supplied bundle imports hashed chunks. This pinned VM adapter stubs imported chunks and web services. Source paths located in the main file do not guarantee semantics that depend on imported code have been reproduced.
- Contract extraction is not implementation parity. Current independent Python card handlers still cover only a limited subset.
