# Native OpenSpiel Card Action Executor v0.6

## Scope

This revision adds a registered native card-action executor and one source-verified active-card vertical slice: **Death Squad**. It does not claim full card-game parity.

Pinned source:

- `src/engine-v19-source.js`
- SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`
- Tested catalog hash: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`

## Shared executor architecture

`NativeCardRegistry()` maps a card ID to two independent functions:

1. A card-specific candidate enumerator.
2. A card-specific effect handler.

`EnumerateNativeCardActions()` validates the AI pool boundary, card status, use count, pending-use state, and registered handler before creating state-local candidate indices.

`ExecuteNativeCardAction()` validates the action envelope (`schemaVersion=1`, `selection.kind=squares`, no `choice`), resolves the owned card instance from the actor's inventory, calls the registered effect handler, and then performs shared card-action settlement:

- consume the card and set uses to zero when requested by the result;
- record `usedAtPly`;
- record `draftNextUseRulesVersion=1` for the supported V19 profile;
- reset movement on transformed pieces;
- apply `freshNoCaptureUntilPly = currentPly + 2`;
- record transformation source card instance and resulting type;
- preserve or advance turn according to the handler result.

The transition pipeline stages all mutations in its temporary State. The shared executor is not allowed to bypass the pipeline's validation or atomic commit.

Only `death-squad` is currently registered. All other non-excluded card IDs fail closed as unregistered handlers.

## Death Squad source contract

The current supported V19 catalog hash uses the `usesOctober27Balance` multi-select contract. The accepted selection is an **ordered sequence** of 1–3 distinct friendly pawns. It is not an unordered combination.

The oracle fixture was generated through V19's `CanonicalEditorSession.listCardTargets()` prefix API and `applyV19GameTransition()` for representative selections. With eight friendly pawns:

\[
8 + 8\cdot7 + 8\cdot7\cdot6 = 400
\]

ordered selections are generated. The initial position exposes 20 ordinary moves, so the complete root has 420 legal actions.

The native ordered candidate sequence matches the source-generated sequence exactly. The implementation uses the eight exact source `usesOctober27Balance` catalog hashes; a targeted test verified that all eight enumerate the same 400 ordered candidates.

### Effect result

For every selected pawn, the handler changes the effective type to `fanatic`. The common supported-profile finalizer then sets:

- `moved=false`;
- `freshNoCaptureUntilPly=currentPly+2`;
- `transformationSourceCardInstanceId=<used card instance>`;
- `transformationSourceType=fanatic`.

The card becomes `CONSUMED`, `usesRemaining=0`, and receives the source-defined use metadata. The card preserves the actor's turn.

The Fanatic movement branch is also exposed to the existing native movement generator: one square forward, optionally two squares when the intermediate square is empty; diagonal pawn captures are not introduced. A freshly transformed Fanatic cannot capture while `currentPly < freshNoCaptureUntilPly`.

## Action index and model input

- Maximum total legal actions: 2,000.
- Action IDs remain local to the current State's ordered legal-action list.
- Ordinary movement actions precede card actions in this supported slice.
- Each candidate feature row is aligned with the same local action index.
- Multiple Death Squad instances are distinguished by their inventory slot in the candidate feature.
- Excluded or unregistered cards are never silently removed from an otherwise playable state; their presence causes a fail-closed error.
- If the full legal-action set exceeds 2,000, State creation/transition fails with `ACTION_SPACE_OVERFLOW`; no candidate is truncated.

The tensor now has:

- board stride: 62;
- board features: 3,968;
- metadata features: 96;
- candidate count: 1;
- candidate rows: 2,000 × 12;
- total information-state tensor size: 28,065 float values.

Piece features include current effective type, moved state, large-piece fields, fresh-transform capture-lock distance, and origin coordinates. Candidate rows distinguish ordinary moves from card actions and encode the card slot and ordered selected squares.

## AI pool policy

These six cards remain excluded from AI availability and action paths:

- `pawn-storm`
- `hypocrisy`
- `emergency-evacuation`
- `cleanup`
- `portal-gun`
- `premove`

`death-squad` remains eligible. This revision does not add draft-selection actions.

## Targeted verification

`test_native_card_actions.py` checks:

- all 400 ordered candidate descriptors against the source-generated oracle;
- 420 total initial legal actions;
- one-, two-, and three-pawn representative action transitions;
- card consumption, Fanatic transformation, provenance, and turn preservation;
- fresh-transform lock and expiry at the source ply boundary;
- clone consistency and local action mapping;
- six AI exclusions are blocked;
- unregistered cards and unsupported catalog hashes fail closed;
- four card instances generate 1,600 card candidates plus 20 moves;
- a 2,020-action state is rejected rather than truncated;
- all eight source-approved multi-select catalog hashes are accepted with identical candidate counts.

The combined `run_native_targeted_suite_v06.sh` also reruns the previous Native C++/Python regression suite for action pipeline, lifecycle, large pieces, selected variants, and base-board behavior.

The original V19 JavaScript full test suite was not run. Only the source methods needed to generate the targeted card-action oracle were invoked.

## Explicit limitations

- Only Death Squad is registered.
- Only the hash-gated multi-select profile above (and the exact source-approved hash set encoded in the implementation) is supported.
- Other active cards, passive cards, draft acquisition, source-specific effects, automatic triggers, response windows, chance-producing card effects, and hidden-information card behavior remain unimplemented.
- This vertical slice does not enable full-game Deep CFR training. Native task `NATIVE-TRAIN-11` remains blocked on full restricted-profile parity and exact information-state/chance implementation.
