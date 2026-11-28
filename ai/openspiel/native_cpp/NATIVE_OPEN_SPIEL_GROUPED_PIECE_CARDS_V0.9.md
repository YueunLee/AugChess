# Native OpenSpiel Grouped Piece Cards — v0.9

## Revision scope

This revision starts from v0.8 and adds seven ACTIVE card-action handlers:

- `local-conscription`
- `wizard`
- `octopus`
- `reformation`
- `windmill`
- `chancellor`
- `archbishop`

They are grouped by their action/transition structure rather than by card name: three single-piece transforms, one no-selection mass transform, one ordered Bishop/Rook pair transform, and two ordered Knight-plus-target transforms.

Pinned source:

- `src/engine-v19-source.js`
- SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`
- `src/data/card-catalog-v19.json`
- Supported catalog hash: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`

This is a source-targeted Native card-handler revision, not a claim of full-game V19 parity or training readiness.

## Card contracts implemented in the Native source

| Card | Selection | Immediate effect |
|---|---|---|
| Local Conscription | One friendly Queen | Transform the same piece identity to `recruiter`; initialize `capturesMade=0` |
| Wizard | One friendly Queen | Transform the same identity to `wizard`; initialize `mana=0`, `maxMana=5` |
| Octopus | One eligible friendly minor piece | Transform the same identity to `octopus`; record `octopusSourceCardInstanceId`; clear Wizard mana fields when applicable |
| Reformation | No square selection | Transform every friendly Bishop to `protestant` |
| Windmill | Two ordered friendly squares: one Bishop and one Rook | Transform both identities to `windmill`, with `windmillMode=bishop` |
| Chancellor | Knight first, then friendly Rook | Remove the Knight identity and transform the Rook identity to `chancellor` |
| Archbishop | Knight first, then friendly Bishop | Remove the Knight identity and transform the Bishop identity to `archbishop` |

All seven handlers are registered in the common Native card registry and gated by the exact catalog hash above. Candidate enumeration preserves source board/selection order for the supplied oracle fixture. Unsupported contexts are intended to fail closed. For example, the current Octopus port explicitly rejects a large-Bishop target because its conversion would cross the implemented large-body/ordinary-variant boundary.

The Native common card finalizer is used for card consumption, use metadata, transformation provenance, the fresh-transform capture lock, and preserve-turn behavior. The source-level Native implementation also extends the observation tensor to expose the new per-card inventory summaries and target-piece attributes.

## Model input changes

- Board stride: `65` float features per square.
- Metadata block: `212` values.
- Candidate count: `1` value.
- Candidate row: `12` values.
- Action cap: `2,000`; overflow raises and is never truncated.
- Information-state tensor: `28,373` float32 values.
- New card tokens: Local Conscription `6`, Wizard `7`, Octopus `8`, Reformation `9`, Windmill `10`, Chancellor `11`, Archbishop `12`.
- Per-player inventory summaries add five values per new card.
- Deep CFR memory capacity remains `10,000` per buffer.
- Draft selection remains outside the AI action space.

The six AI card-pool exclusions remain unchanged: `pawn-storm`, `hypocrisy`, `emergency-evacuation`, `cleanup`, `portal-gun`, and `premove`. Death Squad remains eligible.

## V19 source oracle

`generate_v19_grouped_piece_card_oracles.mjs` creates the fixture from the pinned V19 source. The clean editor fixture contains a Black King on e8, White King on e1, White Queen on d4, White Knight on b1, White Bishop on c1, and White Rook on h1.

V19 supplied **9 canonical legal candidate transitions** across the seven cards:

- Local Conscription: `[d4]`
- Wizard: `[d4]`
- Octopus: `[b1]`, `[c1]`
- Reformation: `[]` (no-selection action)
- Windmill: `[c1,h1]`, `[h1,c1]`
- Chancellor: `[b1,h1]` (Knight first)
- Archbishop: `[b1,c1]` (Knight first)

The environment-independent oracle verifier passed all 9 source transitions. It verifies V19's successful transition result, ordered selections, resulting FEN, preserved White turn, consumed card state, use metadata, and the expected sacrificed-piece identity for Chancellor/Archbishop. For these exact source fixtures, the V19 RNG word cursor stayed at `3` before and after each of the 9 card actions; no unused medium-random-word reservation was reported. This observation is limited to these seven deterministic card fixtures and must not be generalized to other cards.

## Native verification status — superseded by v0.9.1

At the initial v0.9 packaging point, the runtime did not have `pyspiel` or the OpenSpiel C++ headers, so the Native suite was marked `BLOCKED_ENV`. That environment issue was subsequently resolved using the three wheels supplied by the user. The full Native targeted suite was then built and executed successfully; see `NATIVE_OPEN_SPIEL_V0.9.1_RUNTIME_REVALIDATION.md` and `native_open_spiel_environment_v0.9.1.json`.

The grouped-piece Native test now reports `overall: PASS`, and the complete `run_native_targeted_suite_v09.sh` ends with `NATIVE_OPEN_SPIEL_V0.9_TARGETED_SUITE: PASS`. The initial test expectation of 11 ordinary moves was corrected to 52 after comparing with the actual V19 fixture. This corrected a test assertion only; the Native C++ card implementation was not changed during runtime revalidation.

## Explicit remaining limitations

The seven handlers cover immediate card actions only. They do not complete later card-specific abilities or every cross-interaction. Examples include Recruiter capture/spawn behavior, Wizard mana growth and spell actions, Octopus submerge/lifecycle interactions, and Windmill mode-switch lifecycle. The selected clean editor fixtures do not test all possible source-piece types, royal-role overlays, statuses, passive interactions, pending triggers, response windows, or long-horizon transitions. Octopus's full V19 minor-piece target set is broader than the subset of source types currently supported by this Native movement slice; unsupported cases must remain fail-closed rather than silently approximate the source.

Other eligible ACTIVE/PASSIVE cards, full chance/trigger/response coverage, exact player-specific perfect recall, broad differential parity, and performance acceptance remain incomplete. **Full-game Deep CFR training remains disabled.**

## Reproduction

```bash
cd ai/openspiel/native_cpp
python verify_grouped_piece_card_oracles.py
./run_native_targeted_suite_v09.sh
```

The first command is environment-independent and verifies only the V19 source fixture. The second command requires the Native OpenSpiel build/runtime dependencies and will stop at the first missing dependency.

## Status

See the v0.9.1 runtime revalidation for the current compile/test outcome.

`PARTIAL_SEVEN_ACTIVE_CARD_HANDLERS_SOURCE_AND_NATIVE_TARGETED_PASS_FULL_GAME_NOT_READY`
