# Native OpenSpiel Card Task 27 — v0.21

## Scope

This batch adds source-level Native handler and transition paths for the next ten enabled ACTIVE cards in pinned Catalog order. The project remains implementation-only: no C++ build, Native runtime test, V19 oracle, differential test, full regression, or Deep CFR training was run.

## Cards implemented

1. **`suicide-bomber`** — Suicide Bomber: select one eligible allied Pawn-family identity and mark it explosive; a supported direct capture triggers a chain-resolved 3x3 blast, with protected pieces skipped and Royal/King-role destruction terminating the game.
2. **`traitor`** — Traitor: create a chance node over moved enemy ordinary identities; prioritize effective Pawn targets when any exist, otherwise uniformly choose among the lowest Native material-value ties, then transfer ownership.
3. **`transcendence`** — Transcendence: while active, a supported direct non-promotion capture creates an upgrade chance for the moving identity (Pawn to Knight/Bishop, Knight/Bishop to Rook, Rook to Queen).
4. **`trojan-horse`** — Trojan Horse: select an allied Knight and allied Pawn, remove the Pawn and attach its identity to the Knight; on a supported direct capture of that Knight, remove a non-royal attacker and restore the stored Pawn identity on the capture square.
5. **`trolley`** — Trolley: deterministically select the first available supported low-value enemy bundle and high-value enemy-plus-friendly bundle, then force the opponent to choose one of two synthetic response actions that remove the corresponding bundle.
6. **`twins`** — Twins: bond two eligible allied identities; after a supported ordinary geometry move by either identity, swap their board locations while preserving identity metadata.
7. **`ultimatum`** — Ultimatum: after six half-turns, remove supported ordinary non-Pawn-family identities that did not move during the active window.
8. **`vanish`** — Vanish: at each next-side turn boundary, create a uniform chance node over unique piece identities of that side, excluding Wall, Football, Black Hole and Coffin; removing a Royal/King-role identity ends the game.
9. **`vortex`** — Vortex: sequentially sample enemy non-Pawn ordinary identities without replacement and uniformly permute them over their original target squares.
10. **`winter-kingdom`** — Winter Kingdom: every third completed full move, sequentially chance-select up to three eligible ordinary pieces on each side and mark them frozen for three shared freeze-countdown turns.

## Static inventory

- Registered Native card handlers: **143**
- Handler IDs with unique action-feature tokens: **143**
- Additional synthetic action token: `trolley-response` (total unique tokens: **144**)
- Eligible enabled catalog IDs after the six AI exclusions: **266**
- Eligible enabled ACTIVE cards after exclusions: **171**
- ACTIVE cards still without handlers: **28**
- Next ten ACTIVE cards in Catalog order: `witch-trial, zugzwang, loyalist, parry, fleeting-dream, empty-lunchbox, platform, siege-ram, suspicious-potion, magic-girl`

## Model input layout (source-derived; not runtime verified)

| Field | Value |
|---|---:|
| Base piece channels | 12 |
| Variant type channels | 50 |
| Piece attribute channels | 65 |
| Installation channels | 5 |
| Terrain channels | 1 |
| Board stride | 133 |
| Board feature size | 8512 |
| Metadata features | 1264 |
| Candidate-count feature index | 9776 |
| Candidate-row offset | 9777 |
| Candidate-row features | 12 |
| Action cap | 2000 |
| Total tensor size | **33777** |

## Known scope boundaries

- All Task27 stochastic transitions are explicit OpenSpiel chance outcomes; they do not reproduce V19's seeded random-number stream or its exact random-purpose schedule.
- Traitor uses the Native material-value table rather than the full V19 traitorValue catalogue. The V19 royal-only conversion fallback is not implemented; Black Magic Monster identities are excluded from ordinary targets.
- Trolley uses the first deterministic supported bundle pair, at most three ordinary identities per enumerated bundle, and does not reproduce V19's seeded bundle generation or score-gap optimization. Variant, large-body and installation pieces are outside the bundle model.
- Trojan Horse is connected to the direct ordinary geometry capture path only. The returned Pawn reuses the consumed Pawn identity, whereas V19 creates a new Pawn identity; special/large/swept capture routes are not comprehensively intercepted.
- Suicide Bomber and Transcendence reactions are connected to the ordinary ApplyGeometry capture path. Special movement, scripted removal, automatic movement and large-body swept capture routes are not proven to trigger identical effects.
- Twins swaps are resolved after supported ordinary geometry moves. Special/automatic relocations and V19's full piece eligibility predicates (including all Slime locks and variant exceptions) are not comprehensively represented.
- Ultimatum uses the Native ordinary-piece classifier and identity moved-set; large/variant families and every scripted movement path are not fully covered.
- Vanish samples unique piece identities and can include large pieces, but special installations and source-specific exceptions beyond the four explicit excluded types are not modeled. The chance distribution is not seeded-V19 parity.
- Vortex is restricted to Native ordinary non-Pawn-family enemy pieces; large pieces, King-role identities, board objects and special-body relocation restrictions are not comprehensively mirrored.
- Winter Kingdom is restricted to eligible Native ordinary non-royal/non-King-role identities. V19's full Winter Army candidate set, preview timing, large-piece handling and seeded candidate ordering are not reproduced; freezing reuses the existing Task23 freeze lifecycle.
- No Task27 card has been C++-compiled or executed in Native runtime, so source-level paths and delimiter checks do not establish buildability or semantic equivalence.

## Policies preserved

The AI exclusions remain `pawn-storm`, `hypocrisy`, `emergency-evacuation`, `cleanup`, `portal-gun` and `premove`. Death Squad remains eligible. Draft selection remains outside the AI action space. Batch size remains ten cards.

## Verification status

Source-level static checks and archive integrity checks are performed. They do not establish C++ buildability or V19 behavioral equivalence. Consolidated validation remains deferred under the existing project policy.
