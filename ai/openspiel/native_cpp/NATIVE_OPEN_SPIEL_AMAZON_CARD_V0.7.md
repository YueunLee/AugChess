# Native OpenSpiel v0.7 — Amazon Active-Card Vertical Slice

## Status

`PARTIAL_AMAZON_ACTIVE_CARD_VERTICAL_SLICE_PASS`

This revision adds the V19 `amazon` ACTIVE card to the registered native card-action executor introduced in v0.6. Death Squad remains supported. This is a targeted card vertical slice, **not** full restricted-profile parity and not a full-game training release.

## Pinned source

- Engine: `src/engine-v19-source.js`
- SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`
- Catalog: `src/data/card-catalog-v19.json`
- Supported Amazon catalog hash: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`

The native Amazon handler deliberately accepts only this exact source catalog hash. Other Amazon catalog hashes are rejected until separately verified.

## Source contract ported

The V19 card catalog describes Amazon as:

- `id`: `amazon`
- `effect`: `amazon`
- `activation`: `ACTIVE`
- `playTiming`: `OWN_TURN`
- `turnPolicy`: `PRESERVE_TURN`
- selection kind: `squares`
- minimum/maximum selected squares: exactly 2
- no additional choice

The V19 target generator uses the actor's Queen identities and Knights. A Queen identity must be the player's own Queen and must not be a `regencyHeir`. The selected Knight must also belong to the acting player.

The action sacrifices the selected Knight and transforms the selected Queen to Amazon. The Queen's piece identity and base type are retained; the effective type becomes `amazon`. The shared card finalizer consumes the card, sets its remaining uses to zero, records `usedAtPly` and `draftNextUseRulesVersion`, resets `moved` to false, sets `freshNoCaptureUntilPly = currentPly + 2`, records transformation provenance, and preserves the acting player's turn.

## Oracle fixture and candidate parity

Generated from the uploaded V19 engine using `generate_v19_amazon_action_oracle.mjs` and stored in `v19_amazon_action_oracle.json`.

At the pinned normal opening fixture, V19 returns four ordered selections:

1. `[b1, d1]`
2. `[d1, b1]`
3. `[d1, g1]`
4. `[g1, d1]`

The native candidate list matches this sequence exactly. There are 20 ordinary piece moves, four Amazon actions, and 24 total legal actions at this fixture.

All four source transitions are compared. The selected Knight is removed, the Queen identity at `d1` becomes Amazon, the resulting board FEN matches V19, the card becomes `CONSUMED` with zero uses, the actor retains the turn, and the transformation lock/provenance attributes match.

Two Amazon instances are also tested: candidate sets remain distinct by inventory slot and yield eight card actions. Unverified catalog hashes, excluded cards, and unregistered handlers fail closed.

## Implementation changes

- `augment_chess_v19_native_pieces.cc`
  - registers `Amazon` in the shared `NativeCardActionRegistry`;
  - enumerates ordered Queen/Knight selections;
  - validates card owner, availability, exact catalog hash, selection length, distinct squares, Queen identity, and Knight identity;
  - removes the sacrificed Knight by piece identity;
  - transforms the Queen without replacing its identity;
  - uses the shared card-action finalizer for card consumption, turn policy, fresh-capture lock, and provenance;
  - adds Amazon-specific candidate token and inventory metadata features;
  - extends `InformationStateTensor` from 28,065 to 28,081 float values.
- `load_native_pieces_dev.py`
  - routes legacy variant tests to the consolidated native plugin loader.
- `test_native_variant_pieces.py`
  - replaces synthetic non-source-shaped opaque IDs and an unsupported catalog hash with source-contract-valid values, so the authority-state import/clone test exercises the intended schema path and then verifies that unsupported gameplay context remains blocked.
- `test_native_amazon_card.py`, `generate_v19_amazon_action_oracle.mjs`, and `v19_amazon_action_oracle.json`
  - provide source-backed target/transition checks.
- `run_native_targeted_suite_v07.sh`
  - reproducible targeted suite.

## Runtime policy preserved

- Node/V19 is used only for offline targeted oracle generation/comparison, never by native training-time transitions.
- Maximum total legal actions, including piece and card actions: 2,000.
- Overflow raises; actions are never truncated.
- Deep CFR memory capacity remains 10,000 for each of the three memories.
- Draft/card-selection actions remain outside the AI action space.
- AI-excluded cards remain blocked: `pawn-storm`, `hypocrisy`, `emergency-evacuation`, `cleanup`, `portal-gun`, `premove`.
- Death Squad and Amazon are the only registered native card action handlers in this revision.

## Verification

Executed `run_native_targeted_suite_v07.sh` successfully after rebuilding the native plugin. All entries below passed:

- Native plugin build
- C++ transition pipeline test
- OpenSpiel State transition integration
- Effect/trigger/response lifecycle core tests
- Large-piece and board-effect targeted tests
- Variant-piece and Card Authority State V2 import/clone tests
- Base-board V19 oracle tests
- Death Squad source-oracle card tests
- Amazon source-oracle card tests

The Amazon test covers four ordered candidates, all four source transition fixtures, two-instance inventory-slot separation, exact supported catalog gating, the six AI exclusions, and unregistered-card rejection.

The original JavaScript full test suite was **not run**, per user instruction. The targeted tests are evidence for the covered slices only; they do not establish whole-game parity.

## Remaining limitations

- Other eligible ACTIVE and PASSIVE card handlers remain unported and fail closed.
- Amazon is enabled only for the exact catalog hash listed above.
- Card-related trigger and response consequences remain incomplete.
- Chance outcomes and exact V19 RNG transitions remain unported.
- Exact player-specific perfect-recall information states and hidden-information noninterference remain unfinished.
- Full restricted-profile differential parity, native performance acceptance, and full-game Deep CFR training remain blocked.
