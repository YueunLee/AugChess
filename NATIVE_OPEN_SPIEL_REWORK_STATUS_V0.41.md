# Native OpenSpiel Rework Status — v0.41

**Current checkpoint:** Task43 / v0.41, based on v0.40.

## PASSIVE status

- Fixed enabled V19 PASSIVE catalog: 95 cards.
- Native source-path implementations completed: **60/95 (63.2%)**.
- Legacy Hook completeness reviews: **20/20 closed**.
- Formerly hookless PASSIVE implementations remaining: **35**.
- ACTIVE card implementation remains paused until the PASSIVE set is complete.

## Task43 closeout

Task43 completed Racing King, Religious Victory, Gomoku, Highlander, Hope, Moving, Mad Horse, Rocket, Locust Swarm, and Summon Colossus. Native C++20 build passed. Task43 focused tests passed 12/12; Task42 + Task43 legacy tests passed 24/24; Task38–Task43 combined acquisition and completeness regressions passed 87/87. PASSIVE 95-card compatibility and prior Knight-transform, grouped-piece, Task36 and Task37 regression runners passed.

The fixed V19 source and catalog hashes remain unchanged. Exhaustive V19-vs-Native differential validation and exact V19 PRNG word-stream replay remain outside the current scope.

## Next task

Task44 / first formerly-hookless PASSIVE implementation batch:
`iron-monarch`, `knightmate`, `last-stand`, `london-system`, `merchant-guild`, `mongolian-gambit`, `otherworld`, `overwhelm`, `pawn-conversion`, `queen-afterimage`.
