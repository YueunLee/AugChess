# Native OpenSpiel Grouped Knight-Transformation Cards — v0.8

## Scope and source pin

This revision is based on v0.7 and adds three ACTIVE card handlers as one coherent transformation family:

- `assassin`
- `knightmaster`
- `paladin`

Pinned original source:

- `src/engine-v19-source.js`
- SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`
- `src/data/card-catalog-v19.json`
- Supported catalog hash: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`

This is a targeted card-family vertical slice. It does not claim full Augment Chess parity or full-game training readiness.

## Why these cards were grouped

All three cards use the same V19 action shape: select exactly one owned friendly Knight, then transform that piece into a card-specific variant while retaining the same piece identity and base type. Their resulting movement geometry was already represented in the Native variant-piece movement implementation, so the card family can share one candidate enumerator and one effect handler rather than duplicating card-specific transition code.

## Implemented behavior

### Shared candidate enumeration

- Scans the source board squares in V19 prefix order.
- Finds actor-owned pieces whose effective type is `knight`.
- Emits one ordered single-square selection per eligible Knight.
- Preserves inventory-slot identity in candidate features.
- Requires the exact supported catalog hash; other contracts fail closed.
- `Paladin` excludes royal-role targets (`editorRoyal` / `regencyHeir`) in this supported slice.

### Shared card effect handler

For the selected piece:

- retains its stable piece identity;
- retains `baseType=knight`;
- sets `typeOverride` to the card ID (`assassin`, `knightmaster`, or `paladin`);
- delegates shared settlement to the existing card finalizer;
- consumes the card and sets `usesRemaining=0`;
- records `usedAtPly` and `draftNextUseRulesVersion`;
- sets `moved=false`;
- sets `freshNoCaptureUntilPly=currentPly+2`;
- records `transformationSourceCardInstanceId` and `transformationSourceType`;
- preserves the acting player's turn.

The existing Native movement implementation supplies the resulting variant movement:

- Assassin: Knight movement plus the already-ported special enemy-King line-capture rule;
- Knightmaster: one-square diagonal movement;
- Paladin: quiet Knight movement.

The card handler itself does not invent additional movement rules.

## Action and model-input contract

- Maximum total legal actions: 2,000, including ordinary moves and card actions.
- Overflow raises; no truncation.
- State-local action indices remain in source candidate order.
- Candidate tokens: Assassin `3`, Knightmaster `4`, Paladin `5`.
- Inventory summaries are player-relative and included in the fixed tensor.
- Information-state tensor size: 28,111 float32 values.
- Deep CFR memory capacity remains 10,000 for each of the two player advantage memories and the strategy memory.

## AI pool policy preserved

Draft/card selection remains outside the AI action space. These six cards remain excluded from AI acquisition, inventory, observation, and action paths:

- `pawn-storm`
- `hypocrisy`
- `emergency-evacuation`
- `cleanup`
- `portal-gun`
- `premove`

Death Squad remains eligible. Existing Death Squad and Amazon handlers are retained. The complete set of registered Native card handlers in this revision is:

`death-squad`, `amazon`, `assassin`, `knightmaster`, `paladin`.

## Source-oracle fixture and verification

The source oracle is generated from a clean V19 editor fixture containing:

- Black King on e8;
- White King on e1;
- White Knights on b1 and g1;
- White to move;
- one developer-granted instance of the card under test;
- no unrelated passive effects, ghost/holdout statuses, pending triggers, or response windows.

For each card, V19 returns exactly two ordered candidates:

1. `[b1]`
2. `[g1]`

The Native candidate order matches exactly. All six source transitions (two targets for each of the three cards) were applied and compared. The tested outputs match on:

- board FEN;
- stable selected piece identity;
- `baseType=knight` and card-specific type override;
- card `CONSUMED` status and zero remaining uses;
- `usedAtPly=0` and `draftNextUseRulesVersion=1`;
- preserved White turn;
- `moved=false`;
- `freshNoCaptureUntilPly=2`;
- transformation card provenance.

A mixed-inventory test with four instances (Assassin, Knightmaster, Paladin, and a second Assassin) emits eight card actions. Candidate tokens, inventory slots, local action mapping, clone behavior, and feature rows are checked.

Fail-closed tests verify that:

- the six excluded cards are blocked;
- an unsupported catalog hash is blocked;
- an unregistered card is blocked.

Existing targeted regression groups also pass: C++ action transition pipeline, State child integration, shared lifecycle core, large pieces/board effects, variant piece and authority schema, base board, Death Squad, and Amazon.

The original JavaScript full test suite was **not run**, per user instruction. The targeted source-oracle fixtures cover the clean editor subgame only; they do not prove all interactions with unported effects, statuses, royal-role effects, cards, chance, or private information.

## Remaining limitations

- Only the exact catalog hash above is enabled for this family.
- The transition parity fixture is a clean editor position with two Kings and two friendly Knights.
- Cross-interactions with unported effects/status overlays, royal-regency contexts, other cards, chance, and response windows remain blocked.
- Exact chance/RNG transitions are not implemented.
- Exact player-specific perfect-recall information states and hidden-information noninterference remain unfinished.
- Full restricted-profile differential parity and Native-vs-bridge performance acceptance remain blocked.
- Full-game Deep CFR training remains disabled.

## Reproduction

From `ai/openspiel/native_cpp`:

```bash
./run_native_targeted_suite_v08.sh
```

The script rebuilds the Native plugin and runs the targeted Native regression suite. It does not run the original JavaScript full test suite.

## Status

`PARTIAL_THREE_ACTIVE_CARD_VERTICAL_SLICES_SOURCE_TARGETED_PASS_FULL_GAME_NOT_READY`
