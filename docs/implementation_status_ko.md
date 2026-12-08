# 구현 현황 — G0–G5b 부분 포팅

| 단계 | 범위 | 상태 |
|---|---|---|
| G0 | 75종 identity, PieceType/PieceSet 확장, named FEN | 구현·회귀 통과 |
| G1 | 75종 기본 이동 프로필 | 구현·회귀 통과 |
| G2 | 일부 상태 의존 이동·기억·Aura | 부분 구현·회귀 통과 |
| G3 | 일부 특수 경로·공격 판정 | 부분 구현·회귀 통과 |
| G4 | Thief 이동 이력·강제 후속 이동·same-player search | 구현·회귀 통과 |
| G5a | 단일 칸 Grappler pull | 부분 구현·전용 10개 회귀 통과 |
| G5b | Log 방향 지정 및 자동 굴림 | 부분 구현·전용 10개 회귀 통과 |
| G5c–G9 | 나머지 Action, 일반 특수 포획, Chance/events, neutral/royal, multi-cell/HP, terminal/search/eval | 미구현 |

## G5a — Grappler

Grappler 자신은 제자리에 남고, 정렬된 적 단일 칸 기물을 인접 빈 칸으로 끌어온다. Pull은 일반 포획과 구분되는 UCI suffix `g`를 사용한다. Pull 뒤 양쪽 기물에 bound 상태를 저장하고, 해당 진영이 다른 이동을 하면 그 진영의 bound 상태를 해제한다. FEN 확장 상태, hash, make/undo, perft, alpha-beta 탐색 및 check-evasion 경로에 연결했다.

지원 제한: 8×8 단일 칸 기물, 기본 Queen 경로, 구현된 target-protection predicate만 지원한다. 다중 칸/HP 기물, ghost, frozen/poison/slime, Trickster의 Grappler profile, 전체 V19 target eligibility 및 카드 상호작용은 미지원이다.

## G5b — Log

Log는 인접한 8방향 중 하나를 지정하지만, 방향 지정 action 자체에서는 움직이지 않는다. UCI suffix `l`을 사용하며 해당 행동은 턴을 소비한다. 방향과 countdown은 FEN marker `ld@<square>=<direction>:<countdown>` 및 position hash에 저장한다. 상대의 수가 끝난 직후에는 Log가 이동하지 않고 countdown만 갱신되며, Log 소유자의 다음 수가 끝날 때 한 칸 자동 굴림을 수행한다. 굴림은 후속 소유자 턴에도 반복되며, 보호되지 않은 적 단일 칸 기물을 포획할 수 있다. 아군·King·특수 blocker·보호 대상·보드 경계에서 멈춘다.

자동 이동과 포획은 child StateInfo undo journal에 기록하여 make/undo, perft, alpha-beta 탐색에 연결했다. 정확한 세부 동작과 제한은 `docs/g5_log_slice_ko.md`를 참조한다.

지원 제한: 단일 칸 기물과 명시된 blocker predicate만 포팅했다. King 포획 terminal 처리, high-ground/collapsed terrain, multi-cell/HP target, capture-triggered 후속 이벤트, 여러 Log의 원본 PieceId 정렬 처리 등은 미구현이다. 따라서 G5b는 전체 V19 Log 규칙의 완전한 포팅이 아니다.

## 검증 현황

- `test_v19_catalogue.py`: 48 PASS, 0 FAIL (G0–G4, Release)
- `test_g5_grappler.py`: 10 PASS, 0 FAIL (G5a, Release)
- `test_g5_log.py`: 10 PASS, 0 FAIL (G5b, Release)
- G5b 전용 Debug 빌드: Log 테스트 10 PASS
- GCC 14.2.0, Linux x86-64, `optimize=no`, NNUE embedding disabled

세 테스트 스위트는 각각 독립된 완료 실행으로 확인했다. 세 스위트를 한 번의 orchestration 프로세스에 연속 연결했을 때 이 실행 환경에서 시간 제한에 걸린 사례가 있으므로, clean aggregate bootstrap exit code를 주장하지 않는다. G0–G4 전체 Debug suite에서는 이전 체크포인트와 동일한 Standard Bearer `pseudo_legal` assertion이 재현될 수 있으며, G5b Debug 검증은 Log 전용 스위트로 한정했다.

48+10+10 PASS는 명시한 회귀 집합의 결과다. 전체 V19 parity, self-play 강도 또는 최적화 성능 검증을 뜻하지 않는다.
