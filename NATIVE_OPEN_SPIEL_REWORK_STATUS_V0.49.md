# Native OpenSpiel Rework Status — v0.49

**Current checkpoint:** Task51 / v0.49, based on v0.48 / Task50.

## PASSIVE

- Enabled V19 PASSIVE catalog: **95**.
- Fully implemented: **95/95**.
- White Box source-defined candidate support: **90/90**.

## ACTIVE — closed implementation batches

- Task48 / v0.46: **10/10**.
- Task49 / v0.47: **10/10**.
- Task50 / v0.48: **10/10**.
- Task51 / v0.49: Alekhine Machine Gun, Baby Bear, Black Hole, Cool Guy, Prophecy, Exile, Feudal Contract, Frenzy, Grasshopper and Highway — **10/10**.

Other enabled ACTIVE cards are not claimed complete. AI exclusions remain Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove; Death Squad remains eligible.

## Task51 source-alignment details

- Alekhine Machine Gun uses the pinned V19 one-hit `shielded` status. First eligible attack consumes the shield without capturing the defender; movement cleanup and Ultimatum tracking follow the source path.
- Baby Bear replacement is non-capture identity replacement and invokes the Vigilance grant path; growth resolves after seven owner turns.
- Black Hole processes central occupants in board scan order through shared automatic-removal events; Recurrence and Prophecy event observers are preserved.
- Prophecy selection requires a King-Augment-role identity and no already active owner effect; removal events cancel Prophecy as required.
- Exile excludes King-Augment-role targets and Slime, and checks large-body, Quantum, Portal and pending-spawn reservations on return.
- Feudal Contract replaces any prior contract sharing either selected identity.
- Grasshopper retains all eligible V19 minor types regardless of nullification metadata.
- Cool Guy, Frenzy and Highway received source-path review and focused transition tests for their stateful capture/movement behavior.

## Environment and verification

- Wheelhouse hashes: **3/3 PASS**.
- Environment preflight: **PASS**.
- Clang 17 / C++20 / `-O0` build: **PASS**, zero errors, two pre-existing Task27 dangling-else warnings.
- Task51 focused pytest: **11/11 PASS**.
- 17-module pytest regression: **221/221 PASS**, run in three groups because a single shell invocation hit the 120-second command limit. Existing legacy return-value warnings: **32**.
- Dedicated direct runners: **8/8 PASS individually**.

## Boundaries

The Task51 batch has Native action/state paths and targeted transition regression coverage. It is not exhaustive V19-vs-Native differential certification across every board topology, ruleset, card combination or event ordering. Exact V19 PRNG seed/state/word-stream replay remains intentionally out of scope.
