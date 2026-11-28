# Native OpenSpiel port status — v0.24

- Latest task: `NATIVE-CARDS-30` (final 8 enabled ACTIVE card IDs).
- Registered Native card handlers: **171**.
- Enabled ACTIVE Catalog IDs after the six AI exclusions: **171**.
- ACTIVE IDs without a registered handler: **0**.
- All 171 enabled ACTIVE eligible IDs are present in the Registry; this does **not** mean all effects have V19 parity or are playable in every state. In particular Replay remains fail-closed and several earlier handlers have recorded scope gaps.
- Unique action feature tokens: **172** (includes synthetic `trolley-response`).
- Model input Tensor: **35157** (source-derived; not runtime verified).
- Next task: `NATIVE-CARDS-CONSOLIDATED-CLOSEOUT` — no additional enabled ACTIVE card IDs remain in the current pinned Catalog pool after exclusions.

AI exclusions remain `pawn-storm, hypocrisy, emergency-evacuation, cleanup, portal-gun, premove`. Death Squad remains eligible. Draft selection remains excluded.

## Required consolidated work

Audit legal-action completeness and fail-closed active handlers; reconcile turn-boundary, capture, chance, installation, large-piece and special-movement hooks; validate information-state/observation consistency; then run the consolidated C++ build, Native runtime suites, V19 oracle/differential comparison and full regression when authorized. Deep CFR remains blocked pending that evidence.

No C++ build, Native tests, V19 oracle, differential validation, full regression, or Deep CFR training was run for v0.24. This package contains source implementation and static checks only.
