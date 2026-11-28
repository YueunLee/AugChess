# White Box candidate support audit — v0.43

The fixed V19 White Box resolver candidate universe contains 90 enabled PASSIVE, non-RULE cards after excluding White Box itself and Big Rook, Big Bishop, Summon Colossus, and Omega Chesstron.

The current Native source-path implementation set covers 76/90 candidates. The remaining candidates are:

1. Princess
2. Resolve
3. Vanguard
4. Thief
5. Proficiency
6. Long En Passant
7. Wanted
8. Synchronization
9. Vigilance
10. Offering
11. Wanderer
12. Pawn Chain
13. Penta-Check
14. Killer

The current acquisition path fails closed with `TASK45_WHITE_BOX_CANDIDATE_UNSUPPORTED:<card-id>`. It does not remove unsupported cards, draw from a reduced subset, or renormalize chance probabilities. White Box is therefore not complete and is excluded from the 79/95 completion count.

After all 14 candidate cards have Native behavior, the full 90-candidate support must be wired into the chance node and tested for exact support and uniform `1/90` probabilities when all 90 candidates are eligible (and state-dependent support/probabilities when cards are already acquired or conflict-filtered).
