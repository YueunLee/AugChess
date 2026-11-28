# Task 37 — ACTIVE Card Batch Implementation Closeout (v0.34)

Date: 2026-11-26  
Status: **Focused implementation batch closed; full-card V19 parity is not certified.**  
Base checkpoint: v0.33 — Task36 first ACTIVE transformation batch.  
Pinned source: `src/engine-v19-source.js`  
V19 source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`  
Catalog hash: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`

## 1. Scope

This batch closes focused Native implementation work for these ten enabled, AI-eligible ACTIVE cards: `death-squad`, `amazon`, `basic-training`, `man`, `reaper`, `eagle`, `vip`, `bribe`, `promotion-rush`, and `breakthrough-order`. The work continues from the pinned V19 source and the v0.33 Native checkpoint. It preserves all six explicit AI card exclusions.

The chance policy is unchanged: when the rule selects uniformly from a source-derived candidate set of size \(n\), Native exposes those candidates as direct chance outcomes with probability \(1/n\). Reproducing production RNG seeds, PRNG state, random-word consumption, modulo bias, or seed-to-identical-outcome mapping is not required.

## 2. Implemented behavior

### Death Squad

- Candidate eligibility no longer rejects a Pawn merely because it carries an unrelated status. The card's own eligibility rules remain the deciding filter.
- The conversion preserves the selected piece identity and unrelated status metadata. A focused fixture verifies that a submerged converted identity remains hidden in the opponent's information-state projection.

### Amazon

- The Queen identity remains the transformed Amazon identity; the selected Knight is removed as the sacrifice.
- Unrelated status metadata on both selected pieces no longer causes blanket candidate rejection. The transformed identity retains the Queen's relevant metadata.
- A pinned source-oracle fixture checks all four source-ordered candidates and representative source transitions.

### Basic Training

- Added Missionary to the supported eligible movement taxonomy. Missionary receives the Basic Training forward quiet step but not the Pawn-only forward-capture extension.
- Unrelated status metadata is retained through training.
- Source-oracle move-set comparison covers 27 source/native move comparisons for the tested fixtures and directions. This is focused coverage, not a full variant/cross-card proof.

### Man

- Corrected candidate handling so a piece with `nullification` is not rejected solely for that attribute when the pinned source predicate permits conversion.
- Conversion preserves the piece identity, unrelated status and large-footprint representation where supported. Prior ability-specific attributes are cleared when they no longer apply; the focused Wizard-to-Man fixture verifies that Wizard mana fields are removed.

### Reaper

- A converted Reaper starts with `reaperCaptures = 0`; nullification alone does not remove a source-eligible target from the selection set.
- The direct-capture death pipeline now carries the moving Reaper's pre-move origin. For the Reaper's own capture event, the adjacency witness is evaluated from that origin rather than the post-move square.
- The focused execution fixture verifies the threshold/terminal result for a direct `d1d2` capture. It does not prove parity for every environmental, scripted, simultaneous, or nested removal source.

### Eagle

- The source Knights are converted and spawn resolution proceeds as explicit sequential chance nodes. Each candidate in a node receives the configured uniform `1/n` probability.
- The placement candidate helper now follows the pinned V19 placement exclusions for physical occupancy, collapsed cells, Crown ground, supported blocking installations, large-body/alias occupancy, Quantum alternate-square reservations, D4 destination restrictions, and supported pending installation reservations.
- A source-specific fixture verifies that a `black-hole` installation does **not** block Eagle placement, matching the V19 blocking-installation predicate. This differs from the generic Native movement-empty helper and is intentionally handled by the Eagle-specific placement predicate.

### VIP

- Pawn candidate selection allows existing VIP metadata and unrelated status; the new due-ply metadata replaces the prior VIP scheduling fields as required by the handler.
- The scheduling rule uses `ply + 6` when the target belongs to the acting side and `ply + 7` for an opposing target. At the due owner-turn-start boundary, the piece is converted to VIP and `vipDuePly`/`vipBy` are removed. The focused test verifies candidate inclusion and due-ply assignment; it does not exhaustively test every turn-order profile or nested trigger.

### Bribe

- A source-eligible Knight is not excluded solely because it has nullification.
- The temporary Amazon override retains the original Knight type and a two-tick restoration record. The smoke advances the relevant opposing-color turn boundaries and verifies restoration to Knight.

### Promotion Rush

- The selected eligible piece receives the current-ply Queen-ray quiet-movement extension. The effect does not permit the extension to capture an occupied target.
- The focused fixture verifies an empty ray destination and confirms that a capture destination remains unavailable. The marker is represented as a one-turn/current-ply effect and expires through the existing turn-boundary cleanup.

### Breakthrough Order

- Fixed the Pawn movement branch's early return: the source card's forward-capture extension is now checked before the Pawn branch fails closed. The focused test verifies a forward capture, target removal, and capture-history retention.
- The same unreachable-branch structural issue was corrected for En Passant Bang while modifying the shared Pawn branch. En Passant Bang did not receive a separate dedicated runtime fixture in this task.

## 3. Build and focused verification

The final source was rebuilt using Clang C++20 with `-O0` against the existing CPython 3.13 / OpenSpiel 2.0.2 environment. The focused Task37 suite contains 12 groups; all pass. The six prior card regression suites listed below were also rerun after the final build.

| Test | Result | Evidence
|---|---|
| `test_native_active_cards_batch37.py` | PASS, 12 groups | Status/identity preservation, Missionary movement, Man attribute cleanup, Reaper pre-move origin, Eagle candidate distribution/black-hole placement, VIP scheduling, Bribe restoration, Promotion Rush capture restriction, Breakthrough Order forward capture |
| `test_native_card_actions.py` | PASS | Death Squad candidate enumeration and representative transformations |
| `test_native_amazon_card.py` | PASS | Four source-ordered candidates and source transitions |
| `test_native_basic_training.py` | PASS | Source/native move-set comparisons including Missionary handling |
| `test_native_knight_transform_cards.py` | PASS | Task36 Knight transformation regression |
| `test_native_grouped_piece_cards.py` | PASS | Task36 grouped-piece regression |
| `test_native_active_transformations_completion.py` | PASS, 11 groups | Task36 ten-card transformation completion regression |

Rebuild and rerun commands (from `AugmentChess_Local`):

```bash
CXX=/usr/local/swift/usr/bin/clang++ \
PYTHON=/opt/pyvenv/bin/python \
AUGCHESS_CXXFLAGS='-O0' \
  bash ai/openspiel/native_cpp/build_native_large_effects_dev.sh

for test in \
  test_native_active_cards_batch37.py \
  test_native_card_actions.py \
  test_native_amazon_card.py \
  test_native_basic_training.py \
  test_native_knight_transform_cards.py \
  test_native_grouped_piece_cards.py \
  test_native_active_transformations_completion.py; do
  PYTHONPATH=ai/openspiel/native_cpp /opt/pyvenv/bin/python \
    "ai/openspiel/native_cpp/$test" || exit 1
done
```

The build emits two pre-existing Task27 `dangling-else` warnings (Reversal and Solidarity); it has zero compiler errors. The full captured command output is in `TASK37_BUILD_AND_SMOKE_V0.34.txt`; machine-readable Task37 results are in `native_active_cards_batch37_results.json`.

## 4. Explicit limits

- This is a focused implementation closeout, not a full V19 differential certification of all ten cards across every board state, variant, profile, cross-card combination, and trigger ordering.
- Eagle's candidate placement rules are closer to the pinned V19 contract and the `black-hole` discrepancy is explicitly tested. However, attack detection still uses the Native `SquareAttacked` predicate, which does not establish equality with V19's complete `v6Attacks` behavior for every non-orthodox movement/attack overlay. Pending Portal/spawn reservation branches that the Native authority importer rejects remain fail-closed and are not runtime-certified by this batch.
- Reaper's own direct-capture pre-move-origin behavior is tested; scripted/environmental/simultaneous removals and complete Reaper/Democracy/terminal priority remain shared-engine follow-up work.
- VIP's due-ply assignment is tested; exhaustive delayed-conversion behavior under all turn-order and nested-trigger combinations is not.
- En Passant Bang received a structural Pawn-branch correction but no dedicated standalone fixture in this task.
- Full JavaScript regression, all-card V19 differential, optimized Release/performance acceptance, Information-State/Perfect-Recall certification, and project-specific Deep CFR training were not run.
- Catalog-wide strict full-card V19 parity certification remains `0 / 266`. The 171/171 ACTIVE handler count is dispatch registration, not complete behavior certification; 75 enabled PASSIVE cards still have no Native behavior hook. The present AI pool must not be described as training-ready.

## 5. Next batch

Continue in catalog/audit order with the next ten ACTIVE cards: `disarm`, `last-resistance`, `outpost`, `inertia`, `stake`, `homecoming`, `chain`, `nullification`, `extinction`, and `greek-gift`. Preserve the six explicit AI exclusions and the uniform `1/n` candidate chance policy.
