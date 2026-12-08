# G5a — Grappler pull slice

## Action semantics

Grappler pull은 일반 체스의 출발-도착 이동이나 포획이 아니다. Grappler는 제자리에 남으며, 정렬된 적 단일 칸 기물을 Grappler 바로 옆의 빈 착지 칸으로 끌어온다. 이동 목록에서는 일반 이동과 구별되는 UCI suffix `g`를 사용한다. 유효한 pull 후보는 대상의 일반 포획 후보를 대체한다.

## State transition

- 대상 기물만 새 착지 칸으로 재배치한다. Piece identity와 piece-local state는 유지한다.
- Grappler와 끌려온 대상 양쪽에 bound flag를 기록한다.
- bound 대상은 자기 진영의 다음 행동 선택에서 움직일 수 없다.
- 해당 진영이 다른 기물을 움직이면 그 진영의 bound 상태를 해제한다.
- bound 상태는 FEN의 `gb@<square>` 확장 marker로 직렬화하며 hash/repetition key에 반영한다.
- make/undo, perft, alpha-beta search 및 pull로 체크를 피하는 경로를 연결한다.

## Regression coverage

`tests/augmentchess/test_g5_grappler.py`는 pull/capture 대체, target relocation, bound 상태, bound piece legal-move exclusion, side-specific release, FEN/hash persistence, make/undo/perft, search 및 check evasion, protected target rejection을 검사한다.

## Limitations

This is not a generic Action abstraction and does not complete G5. 지원 범위는 8×8 보드의 단일 칸 기물과 현재 Grappler 기본 Queen 이동 프로필로 제한된다. Multi-cell/HP pieces, ghost/frozen/poison/slime states, Trickster Grappler profiles, complete V19 target eligibility, card interactions, and all other G5 actions (Log, Merchant, Wizard, Dragon, Missionary, etc.) remain out of scope.
