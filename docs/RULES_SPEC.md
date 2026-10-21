# State-in / best-move-out rule specification

## Project boundary

The engine accepts an already resolved playable state. Game modes, draft stages, card-selection pools, card-selection randomization, UI/client state synchronization, and match orchestration are intentionally outside the engine. A board position plus both players' card/effect states is the complete analysis input. Draft snapshots are rejected.

## Verified public rules incorporated in the prototype

1. Capturing the opposing king wins immediately; there is no checkmate condition.
2. The currently documented base rules permit moving a king to an attacked square. Conventional chess king-safety filtering is not applied.
3. A player with no generated playable action loses. This engine counts supported active-card activations as actions, including activations that do not consume the player's movement turn; this interpretation requires official-client differential verification.
4. A draw is adjudicated at 100 half-moves without pawn movement/capture or at the third occurrence of a state. State identity includes cards, current effect durations, side to move, castling/en-passant state and relevant counters. The transposition key additionally includes the half-move clock and repetition-history counts.
5. Card effects can create additional terminal conditions. Locally implemented examples include Hope and Beacon.
6. Standard movement, en-passant, promotions and castling are modeled as baseline rules. Exact interactions between cards and all ordinary special moves remain incompletely verified.

## State representation

The `State` schema retains only fields needed to analyze a single position:

- board and per-piece state (`kind`, `color`, `has_moved`, `statuses`, `uid`, expiration and extension fields);
- side to move, castling rights, en-passant target, half-move/full-move counters and absolute ply;
- both players' card instances and card cooldown/usage metadata;
- position history for threefold repetition;
- check counters, pending delayed effects, and current outcome.

No `mode`, `phase`, or `draft` state is modeled. Legacy `mode` metadata is ignored when loading a resolved state. A `phase: "draft"` or non-empty `draft` input is rejected to prevent card choices from being mistaken for move actions.

## Action semantics

`generate_actions(state)` returns every supported action the side to move may select. That includes normal piece movement and supported active-card usage. The engine does not rely on Stockfish or python-chess for move generation.

`apply_action(state, action)` returns a cloned resulting state. For public API calls it resolves a compact requested action to a canonical generated action, rejecting actions that do not match the current generated action set. Search nodes avoid redundant validation because their actions come directly from the generator.

For a board move, the current prototype uses this provisional event order:

1. Validate and apply the canonical movement/capture/promotion/en-passant/castling action.
2. Update piece, ply, half-move, full-move and side-to-move counters.
3. Process the mover's end-of-turn triggers.
4. Expire time-limited pieces/statuses.
5. Process automatic piece effects.
6. Process the incoming player's start-of-turn triggers.
7. Record a direct check event, append the canonical position key, and adjudicate termination.

For a supported non-turn-consuming card activation:

1. Validate the card, availability and target.
2. Apply its effect and mark that card instance used.
3. Process automatic piece effects, append the resulting key and check terminal conditions without switching the side to move.

These orders are explicit and testable, but they are **provisional implementation semantics**, not proof of equivalence with the official client. Multi-card interactions and exact duration boundaries need differential fixtures.

## Search semantics

Evaluation scores are from the side-to-move perspective. Negamax changes sign when an action changes the side to move; it does not change sign after an active-card action that leaves the same player to move. Nominal depth is decremented only when control passes to the opponent; single-use active card actions can be chained at a fixed nominal depth. Their used flags make those action chains finite.

Search uses iterative deepening, root-level and internal alpha-beta/PVS, a transposition table, mate-distance normalization, action ordering, tactical quiescence, and time/node limits. PVS fail-low scores are treated as upper bounds; the engine re-searches unresolved candidates until it can certify that the returned Top-K are the best exact-scored candidates at the completed horizon. A completed depth is a search horizon, not a proof of optimal play over the entire state graph.

## Exactness blockers

- Complete current card inventory and all card descriptions are not yet verified.
- Six entries in the most recent indexed 19-card update are unsupported.
- Exact trigger ordering, random-effect outcomes, status expiration, and conflicting card effects are not verified against client behavior.
- No official-client state import/export or differential test fixtures exist.
- Evaluation has not been tuned against game outcomes or self-play data.
