# Task 36 — First ACTIVE Transformation Batch Closeout (v0.33)

Date: 2026-11-26  
Status: **Focused implementation batch closed; full-card V19 parity is not certified.**  
Base checkpoint: v0.32 — Uniform Candidate Chance Policy.  
Pinned source: `src/engine-v19-source.js`  
V19 source SHA-256: `a13866def05eba4c46731bb1244535d3bba3acf1a6bcff4a4bf0e4e3f4239b61`  
Catalog hash: `Zjr12qJ7kTDo81saKbKYsBWS1btzS0Jw6NOaTntKunY`

## 1. Scope

This batch closes focused Native behavior work for these ten AI-eligible ACTIVE cards:

`assassin`, `knightmaster`, `paladin`, `local-conscription`, `wizard`, `octopus`, `reformation`, `windmill`, `chancellor`, `archbishop`.

The work targets missing or partial transformation, movement, turn-boundary, and Wizard spell behavior in the existing Native C++ engine. It does not change the six explicit AI card exclusions. It does not attempt to reproduce V19's production RNG seed, internal PRNG state, or random-word stream; those remain outside the user's requested parity contract.

## 2. Implemented behavior

### Shared transformation path

- Removed the blanket candidate rejection for every piece carrying any status. The ten transformations can now select status-bearing identities where the individual card's own restrictions permit them.
- Preserved piece identity/status data through the transformation and retained source-card/source-type metadata used by the Native state representation.
- Cleaned prior card-specific ability attributes during conversion instead of leaving stale former-form abilities attached to the new form.
- Kept royal-role exclusions at the card-specific predicate level rather than using a global status-based rejection.
- Preserved Windmill's V19-specific `moved` semantics instead of treating it as an ordinary transform.

### Assassin

- Expanded royal-target recognition beyond the literal `king` piece type. The target predicate now covers supported royal identities such as `royal-knight`, `shotgun-king`, `dark-wizard`, `vip`, `crownRoyal`, and the active Regency heir identity.
- Extended Assassin's long-range royal attack check to use that identity predicate. A focused runtime case confirms a Rook-line attack can capture a `royal-knight` identity at `b8` from `b1`.

### Octopus

- Completed the pinned-profile minor-piece candidate taxonomy; in particular, added `thief`, which was absent from the Native type list.
- Kept Octopus movement on its local one-square neighborhood geometry.
- Added the end-of-owner-turn submerge lifecycle: if no hostile piece occupies any of the eight adjacent cells, the Octopus receives its submerged status and is hidden from the opponent's information state.
- Added re-emergence when an enemy becomes adjacent. The focused runtime test covers both hide and reveal transitions.

### Wizard

- Added four `piece_move`-style spell actions with distinct spell identifiers and V19 mana costs:

| Spell | Focused action count | Mana cost |
|---|---:|---:|
| Lightning | 59 | 1 |
| Shield | 5 | 2 |
| Meteor | 49 | 3 |
| Time Stop | 1 | 5 |

- Added mana deduction and capture-triggered mana regeneration for the relevant Wizard color.
- Added Shield target filtering, including the V19 `barrier` immunity, and a `countBy`-controlled two-turn protection countdown. It decrements only when the specified side completes a turn and becomes inactive at zero.
- Added Time Stop's deferred turn handling: after the caster's next ordinary move, the opponent's turn is skipped.
- Added delayed Lightning/Meteor hazard state and shared delayed resolution. Lightning runtime checks cover delayed removal after the expected ply boundary.
- Corrected Wizard hazard damage for 2x2 `big-rook`/`big-bishop` identities: only the struck body cells are fractured, and the large identity survives while at least one valid body cell remains. A 2x2 Big Rook fixture verifies one-cell damage preserves the three remaining footprint cells.
- Added the pinned `omega-interactions` immunity: Omega Chesstron identities are excluded from Wizard hazard hits under the active profile. A runtime fixture confirms the full 3x3 identity/footprint survives a Lightning impact.

## 3. Verification evidence

All checks below were run against the pinned V19 source/catalog listed above.

| Check | Result | Coverage |
|---|---|---|
| Clang C++20 `-O0` Native shared-library build | PASS | Build succeeds; two pre-existing Task27 dangling-`else` warnings remain |
| `test_native_knight_transform_cards.py` | PASS | Source-derived Assassin/Knightmaster/Paladin candidate and transition oracle suite |
| `test_native_grouped_piece_cards.py` | PASS | Source-derived Local Conscription/Wizard/Octopus/Reformation/Windmill/Chancellor/Archbishop oracle suite |
| `test_native_active_transformations_completion.py` | PASS, 11 groups | Status-preserving transformations, follow-up moves, Assassin royal identity, Octopus taxonomy/lifecycle, Wizard spell/cost/Shield/mana/hazard/large-body/Omega paths |

The two pre-existing oracle files cover the three Knight-transformation cards and seven grouped-piece cards respectively. Their candidate and source-transition checks pass. The completion suite additionally checks all ten cards with a status-bearing transformed piece and requires post-transform legal movement to exist.

Rebuild and rerun commands (from `AugmentChess_Local`):

```bash
CXX=/usr/local/swift/usr/bin/clang++ \
PYTHON=/opt/pyvenv/bin/python \
AUGCHESS_CXXFLAGS='-O0' \
  bash ai/openspiel/native_cpp/build_native_large_effects_dev.sh

PYTHONPATH=ai/openspiel/native_cpp /opt/pyvenv/bin/python \
  ai/openspiel/native_cpp/test_native_knight_transform_cards.py
PYTHONPATH=ai/openspiel/native_cpp /opt/pyvenv/bin/python \
  ai/openspiel/native_cpp/test_native_grouped_piece_cards.py
PYTHONPATH=ai/openspiel/native_cpp /opt/pyvenv/bin/python \
  ai/openspiel/native_cpp/test_native_active_transformations_completion.py
```

## 4. Explicit limits — do not over-interpret this closeout

- This closes the requested focused implementation batch; it is **not** a full V19 differential certification of these ten cards across every board configuration, cross-card interaction, trigger priority, and exceptional state.
- Wizard Lightning has a direct delayed-damage runtime fixture, including large-body and Omega cases. Meteor action creation, mana cost, and delayed-hazard scheduling are checked, but a separate Meteor-specific end-to-end impact fixture is still outstanding.
- The new tests exercise representative Shield, Time Stop, transformation, and Octopus paths; they are not an exhaustive enumeration of every profile-dependent or nested response path.
- Full JavaScript regression, full catalog differential, optimized Release/performance acceptance, Information-State/Perfect-Recall audit, and project-specific Deep CFR training were not run as part of this task.
- The wider catalog remains as audited in `NATIVE_CARD_IMPLEMENTATION_AUDIT_V0.33.md`: 171 AI-eligible ACTIVE handlers are dispatch registration, not 171 fully certified implementations; 75 enabled PASSIVE cards still lack Native behavior hooks; strict full-card V19 certification remains 0/266.

## 5. Next task

Continue with the next ten ACTIVE cards in the existing catalog/audit order, using the same source-derived implementation-first workflow. Keep the existing six AI exclusions unchanged. Do not treat full differential validation or RNG stream reproduction as a prerequisite for closing the next focused implementation batch.
