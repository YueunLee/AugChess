# Updating this replica from augmentchess.org

This guide is the handoff for future maintenance. Give the complete project ZIP and this file to an AI coding agent, and ask it to update the replica to match the current deployed site. No prior chat, task ledger, version history, or archived site bundle should be required.

## Authority and operating principles

1. Treat the currently deployed `https://augmentchess.org/` implementation as the source of truth for game rules, card metadata, rarity, assets, piece geometry, interaction behavior, and UI. User-provided change notes are useful search hints, not a substitute for verifying the site.
2. Inspect the current deployment on every update. Do not rely on JavaScript bundles, asset hashes, or conclusions captured during a previous update; Vite filenames and internal symbols can change.
3. Do not infer an effect from a card name or description alone. Follow the deployed catalog entry into the actual game-state transition, move-generation, lifecycle, and rendering code. If source evidence is unavailable, report the exact missing evidence rather than claiming parity.
4. Preserve the local/offline scope: no account system, matchmaking, remote game server, telemetry, or AI opponent. Keep site assets local in this project; the running game must not depend on remote asset URLs.
5. Do not introduce package versions, release-numbered ZIPs, task ledgers, active-batch files, milestone reports, or historical source-bundle copies. The final deliverable should be one clean ZIP of the current project.

## 1. Retrieve the current site implementation

Open `https://augmentchess.org/` and inspect the current HTML. Identify the current module script and its imported JavaScript/CSS chunks. Follow the import graph rather than assuming old chunk names still exist.

The deployed bundle may separate responsibilities across files with names similar to:

- the application entry module (`main-*.js`),
- the chess/game engine (`zugzwang-*.js`),
- card catalog and historical snapshot module (`card-catalogs-*.js`),
- rating/rarity presentation module,
- release metadata and asset modules.

These names are examples only. Use the names and imports present in the current response from the live site. Download the relevant same-origin JavaScript and CSS files into a temporary working directory. Do not copy temporary source captures into the final ZIP.

If direct retrieval is blocked, ask the user for the current deployed JavaScript and CSS files. At minimum request the application entry bundle, its engine bundle, the latest card catalog module, and any chunks containing the changed card/piece implementation. Do not fall back to a stale local bundle while presenting the result as current-site parity.

Useful searches inside the current bundles include:

- catalog exports and current catalog constants (`CARD_CATALOG`, `PUBLIC_CARD_CATALOG`, or similarly named exports),
- current catalog/schema version and card ID,
- card rarity resolver (`cardRarity` or equivalent),
- card transition/effect switch or registered effect handlers,
- move generation and attack-map helpers,
- piece sprite maps for both colors (`PIECE_FILES` or equivalent),
- piece footprint/anchor helpers (`largeFootprint`, `largeAnchor`, `omegaBodyAnchor` or equivalent),
- editor palette construction, editor placement, and board square event handlers.

Use the latest active catalog and runtime, not a historical snapshot export that represents the state before a later update.

## 2. Update the game catalog and rules

The application uses these local files as its active card data and rule engine:

- `src/data/card-catalog-v19.json` and `src/data/card-catalog-v19-meta.json`: card names, descriptions, categories, activation/timing, rarity-related data, availability, and catalog metadata.
- `src/engine-v19-source.js`: the local game engine and source-derived transition/rule implementation.
- `src/catalog.js`, `src/v19-session.js`, and `src/engine.js`: catalog access, session construction, and local engine integration.

Update the catalog from the live site's current data. Then trace every changed/new card into the actual engine implementation. Include changes to move legality, turn consumption, cooldowns, pending activation, target selection, captures, status durations, win conditions, and piece creation/removal where relevant. A description-only change is insufficient when the runtime behavior changed.

Keep inactive cards in the catalog if the site exposes them, but preserve their current `enabled` state. Do not make inactive cards selectable merely because their artwork or code exists.

### Rarity is not a rating

The site may store a rating or half-star value separately from rarity. Reproduce the live site's rarity resolver, including explicit per-card overrides, special cases, and categories for which rarity is not applicable. Do not display `ratingHalfStars` as a star rating in place of rarity. Keep the resolver behavior and UI display/filtering in sync.

## 3. Update original assets correctly

The relevant mapping is in `src/asset-manifest.json`; local files are in `assets/`.

- Rebuild mappings from the live deployment's current image/module maps. Copy only the actual required assets into `assets/` and update local manifest records and SHA-256 hashes.
- Keep white and black piece maps independent. Never assume a black sprite can be generated by tinting the white one or that both colors use the same file. Verify every special piece explicitly; for example, Omega Chesstron has a distinct black source image.
- Keep special variants distinct from their base pieces. Some pieces use badges or additional marks layered over a rook, bishop, or king silhouette. A base-piece image alone is not equivalent when the site adds a transform badge.
- Verify the card-image map for every catalog card. A card with no source image should be reported as unresolved, not silently mapped to a different card's art.
- Keep URLs local at runtime. Do not leave live-site HTTP URLs in the asset resolver or CSS.

After asset changes, run the asset and catalog tests and verify every manifest path exists and every recorded byte count/hash matches.

## 4. Large pieces and board geometry

The live site's behavior for multi-square pieces must be traced at both the engine and UI layers. Do not implement a large piece as a normal piece that merely has a larger decorative image.

- Preserve the canonical anchor and the complete footprint for each piece. Every physical square in the footprint must resolve to the same logical piece for selection, movement, capture, target highlighting, drag/drop, and board-editor operations.
- Use the source anchor transform. In particular, if the site maps a click on a displayed Omega Chesstron body cell to a different stored anchor, reproduce that transform exactly.
- For damaged Big Rook / Big Bishop bodies, reproduce the source `largeBodyClipPath` polygons and the source index reversal when the board is flipped; update both editor and gameplay rendering. A missing body cell must be absent from footprint hit-testing and placement collision checks as well as clipped from the artwork.
- When a legal move has a multi-cell destination footprint, highlight all destination cells and distinguish the exact capturable cell(s) according to the source move result.
- Clicking any displayed cell of a large piece must select the same piece. Clicking any eligible destination body cell must commit the corresponding legal move rather than requiring the user to click only the anchor square.
- In the board editor, placing a large piece must clear all existing pieces touched by its footprint. If the footprint intersects another large piece, remove that entire logical piece rather than leaving orphaned occupied cells or metadata.
- The editor palette must reproduce the source ordering, deduplication, and special tail ordering. Do not sort solely by local piece names or arbitrary numeric IDs.
- Reproduce source palette marks for transformed large pieces and merchants. Do not replace them with generic text or omit them.
- A decorative large-piece overlay must not intercept pointer events intended for the physical squares underneath. Do not add visible footprint/area labels unless the live site shows them.

## 5. Update the editor and gameplay UI

Compare the live site's DOM/rendering/CSS behavior with `src/board-editor.js`, `src/board-editor.css`, `src/simple-editor-reference.css`, `src/simple-editor-local.css`, `src/board-renderer.js`, and `src/original-piece-visuals.css`.

When the live implementation uses a CSS class, badge, SVG overlay, count, or position rule, reproduce that behavior from the source rather than approximating it. Preserve the local application's offline layout and controls unless the user explicitly requests otherwise.

## 6. Regression tests and verification

Add a regression test for every changed card rule or piece behavior. Prefer tests against the actual local engine/session API and deterministic editor fixtures over text-only assertions. For large pieces, verify all footprint cells, anchor lookup, target highlights, exact capture cells, movement selection, and overlap cleanup.

Run:

```sh
node --check src/app.js
node --check src/board-editor.js
node --check src/board-renderer.js
node --check src/move-targets.js
npm test
npm run serve
```

Open `http://localhost:8000` and manually verify the changed interactions in a browser when browser execution is available. Verify both colors, normal and large pieces, editor placement over occupied squares, and local asset loading. If the environment blocks browser startup, state that limitation and report which engine/headless checks did pass; do not claim visual verification.

## 7. Final cleanup and delivery

Before packaging:

- remove temporary downloaded site bundles, scratch scripts, debug logs, and generated screenshots;
- keep the runtime source, required local assets, card catalog, manifest, README, this guide, and meaningful regression tests;
- do not add or restore task ledgers, batch state, package version numbers, checkpoint receipts, changelog histories, or versioned ZIPs;
- run the tests after cleanup;
- create one archive named `AugmentChess_Local.zip` containing the project root and verify that it extracts and that all local asset references remain present.

In the completion message, list the concrete source-derived changes, test outcomes, and any browser/manual verification that could not be completed. Never describe a test as passed unless it was run successfully in the current update.
