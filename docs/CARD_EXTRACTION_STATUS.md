# Official card catalog extraction status

Reviewed: 2026-10-20

## Result from the supplied source

The user-provided `main-LYmsSOQ5(1).js` was mounted locally and analyzed. It is 23,537,302 bytes with SHA-256:

`ab30934de0ae28caa5988dea17f29088f1ddda2cf961458db9b022aee5a8a47d`

The source catalog version is `beta-public-cards-v19`, catalog hash `i6t9UEbZXEOqgN8Tlj1dVKw_NccyKIvHZsGfInK5T_E`. The bundle asserts 275 unique catalog IDs. The V19 authority manifest separately classifies 272 cards as `authoritative` and 3 as `pilot`. Thus the request's 272 may correspond to the authoritative tier, but the complete embedded catalog contains 275 records. No entries were silently discarded.

The full extracted metadata is in [`data/cards.json`](../data/cards.json):

- 275 unique records; 271 enabled and 4 disabled
- 189 ACTIVE and 86 PASSIVE
- 27 RULE, 97 MIDDLE, 43 PIECE, 44 OPENING, 64 END
- 325 module resource keys (146 SVG, 179 WEBP)
- 262 cards mapped to a candidate asset key; 13 lack an ID/art-key match
- All 275 records also contain V19 authority/selection contract metadata

Catalog fields include ID, display name, description, activation, timing, turn policy, target selection contract, draw requirement, effect identifier, enabled flag, authority tier, art key and candidate asset references. Dynamic runtime details such as cooldown/expiry counters, delayed effects, random outcomes, exact movement changes and victory conditions are in handler code and cannot be inferred solely from the display metadata.

## Extraction and V19 contract validation

`scripts/extract_official_catalog.cjs` evaluates only the catalog prefix in a restricted Node VM with filesystem, network, `process` and browser globals unavailable. It checks IDs and card-image module mappings. `scripts/extract_v19_contracts.py` / the related contract tools record state/action schemas, while `scripts/validate_v19_card_selection_contracts.cjs` runs card-specific selection/action-shape checks against source validators.

The latest V19 selection-contract result is 275/275 records found and classified:

- 189 enabled active player-action contracts validated
- 1 disabled active action contract validated
- 82 enabled acquisition-only records (passive acquisition, not a player card action)
- 3 disabled acquisition-only records

This verifies structural selection contracts, not semantic effect execution or card interactions. See [`V19_AUTHORITY_CONTRACT.md`](V19_AUTHORITY_CONTRACT.md) and [`data/v19_selection_contract_validation.json`](../data/v19_selection_contract_validation.json).

## Runtime smoke status and boundaries

The source-backed adapter invokes move/action/search functions exposed from the supplied bundle, with imported hashed chunks and browser/service APIs stubbed. The latest one-transition smoke audit from the standard initial board yielded 248 successful transitions among 271 enabled cards; 13 cards had no candidate under that setup, and 10 cards' candidate actions were rejected. Four records are disabled. A success proves only that one transition worked in that fixture; an unresolved result is not evidence that a card is unimplemented.

Every catalog ID now has a Python handler/dispatch path or explicit source-disabled handling and at least one local test target (**275/275, 100% registry coverage**). Official browser/client card-effect differential tests remain zero. Registry coverage is complete, but exact source parity has not been exhaustively validated for every card and interaction.

## Reproduce

```bash
node scripts/validate_v19_card_selection_contracts.cjs
node scripts/audit_source_runtime_cards.cjs
python scripts/audit_card_handlers.py \
  --source data/official_bundle_snapshot/main-LYmsSOQ5.js \
  --cards data/cards.json --audit data/card_handler_audit.json
python scripts/build_card_prerequisite_validation.py \
  --cards data/cards.json --smoke data/source_runtime_card_smoke_audit.json \
  --output data/card_prerequisite_validation.json \
  --csv data/card_prerequisite_validation.csv
python scripts/sync_current_coverage.py
```

For source-backed search and actions see [`OFFICIAL_BUNDLE_RUNTIME.md`](OFFICIAL_BUNDLE_RUNTIME.md). This route is distinct from the independent Python engine and must not be represented as a complete Python reimplementation.
