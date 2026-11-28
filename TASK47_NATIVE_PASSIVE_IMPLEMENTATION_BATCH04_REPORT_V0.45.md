# Task47 — PASSIVE implementation batch 04 (v0.45)

**Base checkpoint:** v0.44 / Task46  
**Pinned V19 engine:** `src/engine-v19-source.js`  
**Pinned V19 catalog:** `src/data/card-catalog-v19.json`

## Outcome

Task47 implements the final five cards that were preventing completion of the enabled V19 PASSIVE set:

- `wanderer`
- `pawn-chain`
- `penta-check`
- `killer`
- `omega-chesstron`

The changes are connected to Native-owned acquisition, piece state, movement, capture/removal, check progress, and turn-start resolution. No post-acquisition V19 snapshot is used to perform these behaviors.

### Implemented behavior

| Card | Native implementation connected |
|---|---|
| Wanderer | Uniformly selects an eligible allied Rook, transforms the same identity to Wanderer, adds its one-square orthogonal movement, and records a per-piece `wandererUsedPly` guard so that identity moves at most once during its owner's turn. The actor can still continue with a different allied piece when legal actions remain. |
| Pawn Chain | Builds links between eligible allied Pawn identities using the source-defined board geometry, stores identity-based link effects, enforces the maximum link separation in movement legality, and removes broken links when the linked identities move out of range or are removed. Horde's row-ordered formation path is handled separately. |
| Penta-Check | Initializes the owner-scoped counter and tracks newly introduced royal-attacker signatures through the Native movement pipeline. The signature records the royal identity, attacker identity, origin square and effective attacking type; repeat observation of the same signature does not increment the counter again for that action. |
| Killer | Uniformly selects an eligible allied Bishop and transforms that identity to Killer. At the end of the actor's turn, a Killer with a legal diagonal execution path automatically executes against an opposing royal identity using the shared move/capture consequence pipeline. |
| Omega Chesstron | Preserves allied royal identities during acquisition, removes the other allied identities required by the source effect, records a delayed summon due after six owner turns, and resolves the pending event from the Native turn-start path. The summon creates a 3×3 Omega Chesstron identity and processes occupied footprint cells through Native removal/terminal semantics. |

## White Box support

The fixed V19 White Box candidate universe contains **90** enabled PASSIVE non-RULE cards after excluding White Box itself, Big Rook, Big Bishop, Summon Colossus and Omega Chesstron.

- Native source-path registry: **95/95** enabled PASSIVE cards.
- White Box candidate support: **90/90**.
- When all candidates are available, the chance node exposes exactly 90 outcomes with probability **1/90** each.
- No candidate is silently removed and no reduced pool is renormalized.

The `white-box` card is now connected to the full candidate resolver rather than being left fail-closed. A source/catalog test compares the full Native passive registry against the enabled PASSIVE catalog and requires exact set equality.

## Environment bundle added to the project

The three user-supplied wheels are included under `wheelhouse/cp313-linux-x86_64/`:

- OpenSpiel 2.0.2 (`pyspiel` plus matching C++ headers/shared object)
- `dm-tree` 0.1.10
- `ml_collections` 1.1.0

`wheelhouse/WHEELHOUSE_SHA256SUMS` pins all three files. `tools/bootstrap_native_env.sh` verifies the hashes and installs the supplied wheels offline. `tools/check_native_environment.py` preflights the Python ABI, imports, OpenSpiel headers, C++20 compiler and pytest. `tools/run_native_tests.sh` performs preflight, builds the native shared library, and invokes the maintained regression groups and the aggregate smoke runners. See `ENVIRONMENT_BUNDLE.md` for exact commands and limitations.

The three supplied wheels do not contain NumPy, pytest, a C++ compiler or every optional Python training-stack dependency. NumPy must be present in the base CPython environment; the project preflight checks and reports missing prerequisites rather than silently skipping build/tests. The selected CPython 3.13 base/test interpreter must provide both NumPy and pytest; a C++20 compiler is also needed for the full test command.

## Verification

- Wheelhouse SHA-256 checks: **3/3 PASS**.
- Environment preflight: **PASS** with CPython 3.13.5, pytest 9.0.2, OpenSpiel headers and Clang 17.
- Clang 17 / C++20 / `-O0` Native shared-library build: **PASS**, zero errors. Two pre-existing Task27 `-Wdangling-else` warnings remain; no new compiler warnings were observed.
- Passive/acquisition/completeness suites including Task46 and Task47: **160/160 PASS**.
- Task37 ACTIVE regression: **12/12 PASS**.
- Combined pytest run: **172/172 PASS** (32 existing `PytestReturnNotNoneWarning` warnings from legacy test functions returning result dictionaries).
- Knight-transform, grouped-piece, and ACTIVE transformation aggregate runners: **PASS**.
- Task31–Task35 transition/chance smoke runners: **PASS**.
- Native enabled-PASSIVE registry versus V19 enabled-PASSIVE catalog: **95 == 95**, exact set equality.
- White Box candidate support/probabilities: **90 outcomes, each 1/90** in the all-available fixture.

Build command used:

```bash
cd ai/openspiel/native_cpp
PYTHON="$PWD/../../../.venv-native/bin/python" CXX=clang++ AUGCHESS_CXXFLAGS='-O0' bash ./build_native_large_effects_dev.sh
```

The repeatable project-level entry point is:

```bash
TEST_PYTHON=/path/to/python3.13-with-pytest-and-numpy \
PYTHON_BASE=/path/to/python3.13-with-pytest-and-numpy \
tools/run_native_tests.sh
```

## PASSIVE progress

- Enabled V19 PASSIVE catalog: 95.
- Fully implemented before Task47: 89.
- Newly completed in Task47: 5.
- **Fully implemented after Task47: 95/95 (100%).**
- White Box: all 90 candidates supported and the full resolver connected.
- ACTIVE work can resume; the previous PASSIVE-completion blocker is closed.

## Validation boundaries

This closeout establishes Native source-path implementation and the focused/runtime regression evidence listed above. It is not an exhaustive V19-vs-Native differential certification across every topology, ruleset profile, card combination, and event ordering. Exact V19 PRNG seed/state/word-stream parity remains intentionally out of scope; the implementation preserves source-derived candidate support and the tested probability distributions rather than exact RNG-word replay.
