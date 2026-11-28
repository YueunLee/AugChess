# Native Task57 — ACTIVE implementation batch 10 (v0.55)

## Scope

Task57 completes the next ten-card focused ACTIVE batch in the Native OpenSpiel implementation queue, based on v0.54 / Task56.

| # | V19 card ID | Card |
|---:|---|---|
| 1 | `rule-bombs` | Rule Bombs |
| 2 | `rule-ticket` | Rule Ticket |
| 3 | `sacrifice` | Sacrifice |
| 4 | `scarecrow` | Scarecrow |
| 5 | `schrodinger-pawns` | Schrödinger Pawns |
| 6 | `socialism` | Socialism |
| 7 | `spy` | Spy |
| 8 | `stealth` | Stealth |
| 9 | `submerge` | Submerge |
| 10 | `substitution` | Substitution |


The source contract is pinned to `src/engine-v19-source.js` SHA-256 `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61` and `src/data/card-catalog-v19.json` SHA-256 `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f` (catalog hash `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`). All ten catalog entries are verified as enabled ACTIVE cards and none belongs to the six AI exclusions (Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove). Death Squad remains eligible.

## Implementation coverage

- **Rule Bombs:** selects three distinct candidate squares through sequential chance requests without replacement, records bomb placements as board installations, and resolves detonation on movement landing through the shared piece-removal/capture pipeline.
- **Rule Ticket:** consumes the acquisition-supplied `ruleTicketCandidateIds` metadata, filters candidates against the pinned V19 RULE contract and available Native handlers, records the selected rule as a delayed effect, and invokes the selected rule's actual Native handler at the ticket owner's next applicable turn boundary. Candidate acquisition/draft generation remains outside the Native game action space.
- **Sacrifice:** validates the ordered allied-piece selection using the pinned combat-value semantics, removes the sacrifice piece through the common removal path, and transfers a temporary protection effect to the selected lower-value ally while preserving prior shield metadata.
- **Scarecrow:** creates a real piece identity with the `scarecrow` type override instead of representing it only as an installation; reserved-turn and permanent-protection state participate in movement, occupancy and lifecycle handling.
- **Schrödinger Pawns:** selects eligible allied Pawns through sequential without-replacement chance requests, installs the alternate Quantum position on the original identity, and carries the no-capture/first-observation semantics into the shared Quantum path.
- **Socialism:** applies Pawn movement geometry after its activation delay, including large-piece footprint-aware forward movement under the corresponding V19 profile.
- **Spy:** records the original owner on the selected enemy Pawn and restores ownership when the opposing Pawn promotion transition resolves.
- **Stealth:** accepts the V19-eligible Bishop/Protestant target types and hides the affected piece from the opposing player's information projection.
- **Submerge:** validates the complete footprint of large pieces for adjacency and target eligibility, then removes the submerged identity from the opponent's observation until the re-emergence condition is met.
- **Substitution:** swaps eligible same-effective-type opposing piece identities while active, with target restrictions including Grappler binding.

The implementation uses Native-owned state, legal-action generation, chance transitions, board metadata and turn-boundary processing. The focused tests exercise the paths summarized above; they do not establish exhaustive equivalence over every board topology or card-interaction sequence.

## Tests and verification

| Check | Result |
|---|---:|
| Task57 focused pytest | **13/13 PASS** |
| PASSIVE acquisition | **98/98 PASS** |
| PASSIVE source/completeness | **62/62 PASS** |
| ACTIVE cards (batch37 and Task48–Task57) | **136/136 PASS** |
| **Full pytest regression** | **296/296 PASS** across 23 modules, in 3 isolated groups (98 + 62 + 136) |
| Dedicated direct Native runners | **8/8 PASS** individually |
| Clang 17 / C++20 Native build | **PASS** |
| Environment preflight | **PASS** |
| Offline wheelhouse SHA-256 | **3/3 PASS** |

The build retains two pre-existing Task27 dangling-else compiler warnings. The PASSIVE source/completeness and ACTIVE groups also retain 20 and 12 legacy `PytestReturnNotNoneWarning` warnings respectively (32 total); there are no failed tests in the three completed pytest groups.

The all-in-one `tools/run_native_tests.sh` invocation did not finish within the available combined command limit while entering the ACTIVE group. Each complete pytest group was therefore executed independently to completion, followed by all eight independent Native runners. The wrapper is not claimed as an end-to-end PASS.

## Queue status

- Enabled PASSIVE implementation: **95/95**.
- White Box source-defined candidate support: **90/90**.
- Concentrated ACTIVE implementation batches Task48–Task57: **100/100**.
- Remaining ACTIVE cards on the same focused implementation queue: **32**.

## Boundaries

This checkpoint closes the ten-card Task57 focused implementation batch and its associated runtime regressions. It is not exhaustive V19-vs-Native differential certification, does not validate Perfect Recall, and does not require exact V19 PRNG seed/state/word-stream parity. Stochastic alignment is assessed through candidate support, conditional chance-request order, outcome mapping/distribution and resulting state semantics.
