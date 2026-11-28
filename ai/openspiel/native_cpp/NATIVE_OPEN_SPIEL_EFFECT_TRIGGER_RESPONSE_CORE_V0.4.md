# Native OpenSpiel Effect / Trigger / Response Core v0.4

## Scope

This revision adds shared C++ lifecycle primitives for the V19 Card Authority State V2 contract. It does **not** port individual card effects or make effect-bearing states playable. It is a reusable infrastructure layer only.

Source baseline:

- `src/engine-v19-source.js`
- SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`

The source JavaScript test suite was not run. Targeted C++ and Python tests were run instead.

## Implemented

### 1. Effect store

`native_lifecycle_v1.h` provides:

- global, color-scoped, and piece-scoped effect lookup/insertion/removal;
- globally unique `effectId` validation across scopes;
- source-compatible opaque ID and token validation;
- total and per-scope capacity checks;
- `SetColorEffectByKind`, following V19 `setColorProgressEffect`: remove prior effects with the same kind in that color scope, remove their timer bindings, then append a replacement only when an effect ID is supplied;
- timer-binding cleanup whenever the bound effect is removed.

### 2. Timed effect bindings

The schema validates the V19 timer units:

- `HALF_TURN`
- `OWN_TURN`
- `OPPONENT_TURN`
- `MOVE`
- `SERVER_MS`

A timer must reference an existing effect, may occur only once per effect, and must have a positive remaining value. Optional `tickColor` must be `white` or `black`.

**No generic countdown or expiry rule was added.** Inspection of the uploaded V19 source found schema validation and specific cleanup operations, but no single generic timer-decrement routine. Concrete rule handlers must interpret timer units and perform expiry/removal in the same places as their V19 counterparts.

### 3. Pending trigger queue

The implementation validates trigger IDs, kinds, actors, source-card IDs and payload objects; preserves insertion order; supports enqueue/removal/consumption; and selects due triggers by caller-supplied phase priority while retaining FIFO order within a kind.

`DispatchV12TurnStart` encodes the source-observed order and accepts a caller-supplied pre-dispatch hook. This is necessary because V19 performs version/state-specific cleanup and an early-return predicate before it consumes due triggers. The common scheduler does not invent that game-specific predicate; when the hook returns false, its cleanup is committed while all due triggers remain pending.

The source-observed trigger order is:

1. `premove`
2. `rule-ticket`
3. `trolley`

Due selection matches actor and `currentPly >= Number(payload.duePly)` for the source's numeric `duePly` values. The V19 pre-dispatch hook point must be supplied by the eventual Native Game/State turn pipeline to reproduce source-specific guards (including the V19 democracy/king-presence early return). Trigger handlers are registered by kind. Before running handlers, the complete due batch is removed from a transaction-local schema copy. Handler side effects and schema changes commit together only if every handler succeeds. A missing handler or handler exception leaves the original state unchanged.

No handler for `premove`, `rule-ticket`, or `trolley` is registered by this revision. These kinds therefore fail closed when dispatch is attempted.

### 4. Action windows and response envelope

The implementation supports:

- validated action-window creation;
- replacement of an existing window with the same ID followed by append, preserving V19 observable ordering;
- sorted unique eligible actors;
- `OPEN` to `RESOLVING` transition with version checking;
- close/removal;
- response validation in source order: window/kind existence, open status, version, eligible actor, choice token syntax;
- handler registry keyed by window kind;
- transactional resolution: handler effects and window closure commit together only after successful completion.

The registry deliberately does not interpret each window kind's allowed choices or state consequences. Those belong to the corresponding source-derived handler. In particular, no trolley response consequences are implemented in this revision.

## Integration and fail-closed behavior

The Native State importer calls `NativeLifecycleV1::Validate` after loading the effect, timer, trigger and action-window fields. State cloning preserves these fields.

The current movement plugin still rejects gameplay contexts containing unported inventories, effects, pending triggers, action windows, or RNG work. Thus this core does not silently let Deep CFR play a simplified version of a state whose rules have not been ported.

## Targeted verification

Commands executed:

```bash
cd ai/openspiel/native_cpp
./run_native_lifecycle_v1_test.sh
./build_native_large_effects_dev.sh
PYTHONPATH=. python test_native_large_effects.py
PYTHONPATH=. python test_native_variant_pieces.py
PYTHONPATH=. python test_native_v19_base.py
```

Results:

- C++ lifecycle unit test: PASS;
- Python authority-state import/clone and fail-closed test: PASS;
- Native plugin build: PASS;
- large-piece / static-board-effect targeted regression: PASS;
- selected variant-piece targeted regression: PASS;
- base-board legal-action and transition regression: PASS.

These are targeted tests of implemented slices, not full-game parity. The original JavaScript test suite was not run.

## Remaining work

- Implement concrete effect semantics and effect-specific timers.
- Implement concrete trigger handlers and their board/card consequences.
- Implement each supported response-window kind, including choice validation and state changes.
- Implement card-action enumeration and execution separately under the restricted AI card-pool policy.
- Implement chance/RNG transitions and player-specific information states.
- Only after those areas are complete, enable full restricted-profile differential parity and Deep CFR training.

## Status

`PARTIAL_SHARED_LIFECYCLE_CORE_PASS_FULL_GAME_NOT_READY`
