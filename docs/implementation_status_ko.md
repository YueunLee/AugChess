# 구현 현황 — G0–G5a

| 단계 | 범위 | 상태 |
|---|---|---|
| G0 | 75종 identity, PieceType/PieceSet 확장, named FEN | 구현 및 회귀 통과 |
| G1 | 75종 기본 이동 프로필 | 구현 및 회귀 통과 |
| G2 | 일부 상태 의존 이동·기억·Aura | 부분 구현 및 회귀 통과 |
| G3 | 일부 특수 경로·공격 판정 | 부분 구현 및 회귀 통과 |
| G4 | Thief 이동 이력·강제 후속 이동·same-player search | 구현 및 회귀 통과 |
| G5a | 단일 칸 Grappler pull | 부분 구현, 전용 10개 회귀 통과 |
| G5b–G9 | 나머지 Action, capture effects, events/Chance, neutral/royal, multi-cell/HP, terminal/search/eval | 미구현 |

## G5a의 정확한 범위

Grappler 자신은 제자리에 남고, 정렬된 적 단일 칸 기물을 인접 빈 칸으로 끌어온다. Pull은 일반 포획과 구분되는 UCI action suffix `g`로 표현한다. Pull 뒤 양쪽 기물에 bound 상태를 저장하고, 해당 진영이 다른 이동을 하면 그 진영의 bound 상태를 해제한다. FEN 확장 상태, hash, make/undo, perft, alpha-beta 탐색 및 check-evasion 경로에 연결했다.

지원 제한: 8×8 단일 칸 기물, 현재 Grappler 기본 Queen 경로, 구현된 target-protection predicate만 지원한다. 다중 칸/HP 기물, ghost, frozen/poison/slime, Trickster의 Grappler profile, 전체 V19 target eligibility 및 카드 상호작용은 미지원이다.

## 검증

- `test_v19_catalogue.py`: 48 PASS, 0 FAIL (G0–G4)
- `test_g5_grappler.py`: 10 PASS, 0 FAIL (G5a)
- G5a 전용 debug 빌드: 10 PASS
- GCC 14.2.0, Linux x86-64, `optimize=no`, NNUE embedding disabled

기존 G0–G4 전체 debug 테스트에서는 G4 baseline의 Standard Bearer `pseudo_legal` assertion이 재현된다. 이는 이전 G0–G4 체크포인트에서도 재현됐으며 G5a 전용 debug 10개는 통과했다. Release G0–G4 suite는 통과한다.

48+10 PASS는 해당 테스트 집합의 결과이며 전체 V19 parity, 플레이 강도 또는 full-game semantics 검증이 아니다.
