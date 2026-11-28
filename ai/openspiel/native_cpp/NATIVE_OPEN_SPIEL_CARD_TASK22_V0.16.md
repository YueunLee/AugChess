# NATIVE-CARDS-22 — v0.16 implementation report

## Scope
Implemented the next ten eligible ACTIVE cards in the fixed catalog order:

- `ascension`
- `black-magic`
- `brainwash`
- `campfire`
- `capture-the-flag`
- `clockwork`
- `counterattack`
- `diagonal-chess`
- `dice`
- `disassembly`

## Implementation summary

- Ascension: delayed off-board Queen lifecycle and timed return path.
- Black Magic: king-role-adjacent monster placement and periodic allied-monster movement as explicit OpenSpiel chance transitions. The movement chance preserves the source's eight equiprobable raw outcomes followed by modulo reduction, rather than incorrectly making destinations equiprobable.
- Brainwash: combat-value-based target selection and supported conversion/sacrifice paths.
- Campfire: supported placement, rook-like movement and adjacent-allied protection path.
- Capture the Flag: 64-outcome chance state for independent White/Black flag-file selection, with occupancy/capture lifecycle state.
- Clockwork: Native state, movement and lifecycle hooks for the supported clockwork piece profile.
- Counterattack: armed defender state and capture-response transition.
- Diagonal Chess: fixed 30-piece initial layout and diagonal movement mode.
- Dice: six-outcome chance transition and timed opponent piece-type lock.
- Disassembly: diagonal/orthogonal split-piece behavior; V19 destination/origin assignment corrected.

## Static checks

- All ten card IDs are present in the Native card registry and point to the Task 22 selection/application handlers.
- Task Ledger parses as JSON.
- Chance-state branches for Dice, Capture the Flag and allied Black Magic monster movement are present.
- Model-input dimensions are derived from source constants: board stride 122, board features 7,808, metadata 1,200, candidate row offset 9,009, action cap 2,000, tensor size 33,009.

These are source-level structural checks only. No C++ build, Native tests, V19 oracle generation, differential comparison, full regression suite or Deep CFR training was run, per the standing instruction to defer consolidated validation.

## Known limitations

- Black Magic monster candidate generation and attack/protection interactions are implemented only over Native-supported installations, piece types and status predicates; full V19 installation/effect matrix is not certified.
- Black Magic monster periodic trigger timing, multiple-monster sequencing and every special capture/trigger interaction require consolidated V19 differential validation.
- Brainwash conversion of piece families not represented by Native movement identities is rejected or excluded; full V19 combat-value catalogue and transformation side effects are not certified.
- Campfire support excludes large-piece footprint cases not safely represented by the Native move executor.
- Capture the Flag handling covers the implemented ordinary occupancy/capture lifecycle; unusual large-piece, portal, promotion and simultaneous flag-resolution interactions remain unverified.
- Clockwork special move and turn-boundary parity across all transformed pieces and installations remains unverified.
- Counterattack response ordering against every response window, trigger, large-piece capture and multi-effect protection combination remains unverified.
- Diagonal Chess uses the pinned 30-piece layout and current diagonal movement hook; all castling, en-passant, promotion and variant-piece interactions are not certified.
- Dice lock currently models the supported six orthodox piece types; V19 extended piece taxonomy and lock interaction precedence remain unverified.
- Disassembly is limited to supported ordinary split-piece movement and does not certify all special-move/large-piece/installation interactions.

## Next task

`NATIVE-CARDS-23`, next ten IDs: `evasion`, `fanatical-ritual`, `football`, `freeze`, `gale`, `hallucination`, `high-ground`, `horse-riding`, `icbm`, `idol`.
