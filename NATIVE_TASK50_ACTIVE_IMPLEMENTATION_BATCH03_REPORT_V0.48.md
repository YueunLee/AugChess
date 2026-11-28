# Task50 — ACTIVE implementation batch 03 (v0.48)

**Base checkpoint:** v0.47 / Task49  
**Pinned V19 engine SHA-256:** `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`  
**Pinned V19 catalog SHA-256:** `2d8ce1ee87a9e2ff45e2f79d4625da41da6d8ec164855f37377e426a80a8322f`  
**Catalog hash:** `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`

## Outcome

Task50 closes the third 10-card ACTIVE implementation batch. Each card has a Native legal-action/state-transition path and a focused runtime regression. The V19 source and catalog are unchanged.

| Card | Native behavior covered |
|---|---|
| En Passant Bang | Pawn's adjacent-file en-passant capture lands on the empty diagonal square and removes the adjacent Pawn through the capture path. |
| Bombardment | Selected file counts down through the card owner's turns, removes its occupants, installs collapsed cells, and dispatches automatic-removal observers. |
| Blockade | Uses the V19 King-Augment-role requirement and installs walls on every V19-open neighboring square; its placement filter distinguishes blocking installations from a Black Hole and respects D4/Quantum/large-body/collapsed/pending-spawn/Portal reservations. |
| Metal | Source-eligible allied ranged non-King targets can be selected even when they carry `nullification`; metalized movement is range-limited and its owner-turn cooldown is tracked. |
| Bishop Infiltration | Bishop may traverse occupied intermediate diagonal cells without turning those jumped cells into capture destinations. |
| Snipe | Bishop may capture a distant target when exactly one intermediate Pawn lies on the diagonal. |
| Overtake | Rook line may pass a friendly intermediate piece and capture a target beyond it; an enemy intermediate blocker still stops the line. |
| Symmetry | Special mirror relocation is legal and preserves the moving piece identity. |
| Relay | Allied Relay exchange remains a special non-capture relocation and preserves both piece identities. |
| Switcheroo | For the pinned catalog hash, the King relocates to the allied Pawn's square and the Pawn is consumed; the older King/Pawn identity exchange is retained only for the four V19 catalog hashes selected by the source predicate. |

## Important source-alignment fixes

1. **Switcheroo is catalog-profile dependent.** The pinned catalog hash is not in V19's four-hash swap allowlist. Native now uses the source-consumption contract for this profile, including a non-direct removal event for the consumed Pawn. The four legacy swap hashes retain the swap behavior.
2. **Bombardment now uses the common removal-event dispatcher.** The previous direct removal bypassed automatic-removal observers. The updated path emits non-direct automatic-removal events, so Recurrence can queue and expose its source-defined return-cell chance node after the collapse. It also retains effect IDs before mutation and re-finds effects by ID because removal reactions can append `necromancy-pool` / `pending-recurrence` global effects and reallocate the vector.
3. **Metal's candidate support now matches `internalThreeTargets`.** The native selector no longer excludes a target merely because it has a `nullification` attribute, and the selector/application guard both use the King-Augment-role predicate.
4. **Blockade's placement predicate is source-specific.** It no longer reuses the more restrictive Conscription placement helper. It mirrors `v19PiecePlacementSquareOpen`, including the distinction that a Black Hole installation itself does not block placement while pending Portal endpoint cells do.

## Verification

- Environment preflight: **PASS** — CPython 3.13, `pyspiel` 2.0.2, NumPy, `dm-tree`, `ml_collections`, pytest, OpenSpiel headers and Clang 17 detected.
- Wheelhouse integrity: **3/3 SHA-256 entries PASS**.
- Clang 17 / C++20 / `-O0` shared-library build: **PASS**, zero errors. Two pre-existing Task27 `-Wdangling-else` warnings remain.
- Task50 focused runtime tests: **12/12 PASS**.
- Combined Native pytest regression set (16 modules, including Tasks48–50): **210/210 PASS**, with 32 legacy `PytestReturnNotNoneWarning` warnings.
- Eight legacy aggregate runners (Knight-transform, grouped-piece, ACTIVE transformations, and Task31–Task35 smoke/chance runners): **8/8 PASS when invoked individually**.
- `tools/run_native_tests.sh` includes `test_native_active_cards_task50.py`. In a separate full-wrapper run, preflight/build/pytest passed and the direct-runner phase reached the Task31 runner before the execution wrapper time limit; the eight runners were then verified individually. A single uninterrupted full-wrapper completion is not claimed.

## ACTIVE / PASSIVE status

- Enabled V19 PASSIVE: **95/95 implemented**.
- White Box source-defined candidate support: **90/90**; uniform `1/90` when all candidates are eligible.
- ACTIVE batches closed in this implementation series: Task48 **10/10**, Task49 **10/10**, Task50 **10/10**.
- Other enabled ACTIVE cards are not claimed complete by this report. The six established AI exclusions remain unchanged: Pawn Storm, Hypocrisy, Emergency Evacuation, Cleanup, Portal Gun and Premove. Death Squad remains eligible.

## Reproduction

From the project root on Linux x86_64 with CPython 3.13, NumPy, pytest and Clang 17 available:

```bash
TEST_PYTHON=/path/to/python3.13-with-numpy-and-pytest \
PYTHON_BASE=/path/to/python3.13-with-numpy-and-pytest \
tools/run_native_tests.sh
```

The supplied three-wheel offline wheelhouse is unchanged and SHA-256 verified. NumPy, pytest and a C++20 compiler remain external prerequisites and are checked by preflight rather than silently skipped.

## Validation boundaries

Focused Native transition tests are not exhaustive V19-vs-Native differential certification across every board topology, ruleset, event ordering or cross-card combination. Exact V19 PRNG seed/state/word-stream parity remains intentionally out of scope.
