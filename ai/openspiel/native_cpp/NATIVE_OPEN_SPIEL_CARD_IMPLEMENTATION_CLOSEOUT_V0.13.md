# Native OpenSpiel Card Implementation Closeout — v0.13

## Decision and scope

This closeout records the implementation status of the two latest 30-card batches. It does not modify the native C++ implementation and does not claim V19 parity. The work here is bookkeeping and task separation: source paths already present are closed as implementation tasks, while explicitly incomplete paths are assigned to the next implementation task.

**No build, Native test, V19 oracle generation, differential comparison, or full regression was run.** This preserves the requested policy to defer verification until one consolidated pass. Historical v0.10 test results apply only to v0.10.

## Closeout counts

| Batch | Source paths closed | Carried forward | Total |
|---|---:|---:|---:|
| v0.11 | 27 | 3 | 30 |
| v0.12 | 27 | 3 | 30 |
| **Total** | **54** | **6** | **60** |

“Closed” means the source-level card selection/effect/movement/lifecycle path recorded for that batch is considered complete enough to stop adding implementation work in the current pass. It does **not** mean legal-action parity, every V19 edge case, interaction correctness, build success, or training readiness has been established.

### v0.11 — source paths closed

`man`, `vip`, `bribe`, `promotion-rush`, `breakthrough-order`, `en-passant-bang`, `disarm`, `last-resistance`, `outpost`, `inertia`, `homecoming`, `chain`, `nullification`, `extinction`, `greek-gift`, `bombardment`, `blockade`, `metal`, `bishop-infiltration`, `snipe`, `overtake`, `canceling`, `symmetry`, `relay`, `switcheroo`, `e4`, `charge`

**Carry forward:** `eagle`, `stake`, `reaper`.

- Eagle: nearest-safe-square placement still selects the first sorted candidate instead of sampling the V19 chance/RNG outcome.
- Stake: the post-duration Evasion destination is not connected to the V19 chance/RNG transition.
- Reaper: death counting is connected to ordinary direct move captures, but explosion and scripted/non-move death sources are not all connected.

### v0.12 — source paths closed

`armistice`, `black-hole`, `collapse`, `conscription`, `constitutional-monarchy`, `cool-guy`, `prophecy`, `desperado`, `dragon`, `eastern-policy`, `exile`, `frenzy`, `grasshopper`, `highway`, `jester`, `judgment`, `lobster`, `log`, `ordination`, `pegasus`, `standard-bearer`, `taunt`, `castling`, `ice-sheet`, `reverse-pawns`, `saturation`, `severance`

**Carry forward:** `baby-bear`, `alekhine-machine-gun`, `feudal-contract`.

- Baby Bear: capture-triggered attacker removal, Bear relocation, retaliation decrement, and owner-turn movement lock are not integrated.
- Alekhine Machine Gun: only the pinned Queen/two-Rook alignment protection pattern is represented; complete source target selection and protection interactions remain to be implemented or source-audited.
- Feudal Contract: ordinary Pawn, Fanatic, and Standard Bearer are supported; eligible Berolina Pawn/Squire cases still cause a state-level fail-closed result.

## Next implementation task

`NATIVE-CARDS-20` is now the next ordered implementation task. It contains the six carry-forward cards above. Its work items are recorded in `ai/openspiel/NATIVE_PORT_TASKS.json`.

The task must implement the missing semantics in the existing native action/state model. It must not silently omit source-eligible actions, replace stochastic V19 behavior with deterministic candidate ordering, or weaken the existing AI card exclusions. The six exclusions remain `pawn-storm`, `hypocrisy`, `emergency-evacuation`, `cleanup`, `portal-gun`, and `premove`; Death Squad remains eligible; draft selection remains outside the AI action space.

## Validation backlog (not an implementation blocker for this closeout)

- `exile` and `judgment`: delayed return and occupied-origin retry states are present, but exact V19 rescheduling/occupancy behavior has not been comprehensively compared. Keep these on the later consolidated semantic-validation backlog.
- All v0.11/v0.12 cross-card interactions, lifecycle boundaries, special-movement edge cases, observation layout/tensor length, chance histories, trigger/response windows, private information and perfect recall remain unverified.
- Source-level information-state dimensions for v0.12 (board stride 113, metadata features 842, candidate row offset 8075, tensor length 32075) are still not runtime-confirmed.

## Project status

- Registered Native ACTIVE-card handler IDs: **73** (13 baseline + 30 v0.11 + 30 v0.12).
- Eligible catalog IDs after the six AI exclusions: **266**.
- Eligible catalog IDs without registered Native handler IDs: **193**.
- Full restricted-profile parity: **BLOCKED**.
- Full-game Deep CFR training: **DISABLED / BLOCKED**.

The structured task ledger is authoritative for the card-by-card closeout and next-task ordering.
