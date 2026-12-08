# 구현 현황 — G0 through G4

기준 규칙: 사용자가 제공한 Augment Chess V19 Task97 runtime package의 `src/engine-v19-source.js` 및 Native C++ 구현. 75개 변형 기물의 세부 설명과 Fairy-Stockfish 매핑은 `full_piece_porting_plan_ko.md`를 기준으로 합니다.

## 완료 및 검증 범위

| 단계 | 범위 | 상태 |
|---|---|---|
| G0 | 75개 독립 기물 identity, PieceType 확장, PieceSet 확장, named FEN | 구현 및 테스트 완료 |
| G1 | 75개 기물 기본 이동 프로필 | 구현 및 기본 이동 생성 테스트 완료 |
| G2 | 일부 상태 의존 이동 및 기억 | 아래 명시한 항목 구현 |
| G3 | 일부 특수 경로·공격 판정 | 아래 명시한 항목 구현 |
| G4 | Thief 이력·강제 후속 이동 | 구현 및 search 테스트 완료 |
| G5–G9 | 추가 행동, 일반 특수 포획, Chance/이벤트, multi-cell, 전체 terminal/search/eval | 미완료 |

### G0 — identity와 직렬화

- `PIECE_TYPE_BITS` 6→7, `PIECE_TYPE_NB` 64→128, King sentinel을 새 범위에 맞게 변경.
- `PieceSet`을 64-bit 단일 값에서 2×64-bit로 확장하고 관련 bitset 연산·Piece/Move 인코딩·board arrays를 갱신.
- 75개 V19 기물을 `customPiece1`–`customPiece75`로 독립 등록.
- `{BerolinaPawn}` / `{berolinaPawn}` 형식의 색상별 이름 FEN token을 parser, position, UCI 및 관련 출력 경로에 연결.
- named-piece variant에서 기존 orthodox NNUE를 사용하지 않도록 classical evaluation으로 전환.

### G1 — 75개 기본 이동 프로필

75개 identity 모두에 기본 Betza profile 또는 이동하지 않는 기본 profile을 지정하고, 빈 보드에서 실제 합법 수 생성 결과를 테스트했습니다. 이는 해당 기물의 V19 능력 전체 구현을 의미하지 않습니다.

특히 조건이 필요한 측면 이동·포획은 조건부 로직 구현 전까지 무조건 허용하지 않도록 기본 profile에서 제외했습니다. Big Rook/Big Bishop 등은 아직 단일 칸 기본 기하에 불과하며 footprint/HP는 없습니다.

### G2 — 구현한 상태 의존 규칙

- **Berserker:** 아군 piece identity 수에 따른 3단계 이동 profile 전환(5 이하 Q+N, 6–9 R+King-step, 10 이상 King-step).
- **Clockwork:** 주변 인접 점유 조건을 만족할 때 이동 허용.
- **Princess:** 아군 Queen 존재 여부에 따른 Fers/Queen 이동 profile 전환 및 Regency-Heir 예외 구분.
- **Windmill:** Bishop/Rook 모드 전환, 이동 후 토글, FEN/hash/undo/color-flip 보존.
- **Parrot / Medium:** 기물 instance ID 기반 마지막 이동/마지막 포획 movement memory 저장 및 FEN 복원.
- **Standard Bearer:** 동일 rank 아군 Pawn Aura, capture-ready 및 보호 조건을 Pawn move generation과 attack/check 판정에 연결.
- **Herald:** jump-unlock 상태에서 직선 경로의 중간 점유 칸 통과.
- **Trickster:** piece instance별 동적 movement profile(Rook/Pawn 및 미설정 기본 Queen) 저장·이동·직렬화.
- **Royal Knight:** 진영별 효과에 따른 King-step 추가 및 FEN/color flip 보존.

여기서 G2는 전체 상태 효과 프레임워크가 완성되었다는 뜻이 아닙니다. 위에 열거한 기능만 실제로 연결했습니다.

### G3 — 구현한 특수 경로

- **Protestant:** 대각선 최대 3칸의 중간 점유 통과 경로.
- **Prime Minister:** 빈 중간 칸을 거치는 두 단계 King-step 경로.
- **Hook / Brutus:** 직교 경로의 한 번 꺾임.
- **Cardinal:** 보드 경계에서의 방향 반사.
- **Cannon:** 정확히 하나의 screen 뒤 이동/포획 경로.
- **Pegasus:** 빈 칸 전체에 대한 quiet 이동과 Knight-pattern 포획을 분리.

경로 후보 생성과 왕 안전/attack detection이 같은 경로 규칙을 사용하도록 연결하고 회귀 테스트했습니다.

### G4 — Thief

- 직교 1–3칸 이동.
- 현재 default V19 quiet-jump 정책에서 중간 점유 칸을 넘어 빈 칸으로 이동 가능.
- 포획은 목적지 이전 경로가 비어 있을 때만 허용.
- 같은 턴에 연속 이동할 때 이전 방향의 즉시 역행과 방문 칸 재방문 금지.
- 조용한 점프 후 동일 Thief에 합법 후속 수가 있으면 해당 Thief만 한 번 더 움직이고, 그동안 상대 턴으로 넘어가지 않음.
- 두 번째 이동 후 continuation 소비 및 정상 turn change.
- FEN에 piece ID, 방향, 방문 칸, continuation ID 저장·복원.
- 완성된 turn boundary에서 Thief 기억 초기화.
- alpha-beta search에서 강제 continuation은 quiet move를 생략하는 qsearch로 빠지지 않게 하고, same-player continuation에서는 minimax 값의 관점을 뒤집지 않음.

Thief의 오래된 catalog별 arrest/legacy 정책 전체를 포팅했다는 뜻은 아닙니다. 이 variant는 V19 default/current quiet-jump 및 remake memory semantics를 기준으로 구성했습니다.

## 검증 결과

`tests/augmentchess/test_v19_catalogue.py`의 최신 실행에서 **48 PASS 출력 항목, 0 FAIL**을 확인했습니다. 이 집합에는 다음 검사가 포함됩니다.

- variant parser / material value
- 75 identity × 2 colors를 3개 chunk로 나눈 named-FEN parser validation
- 색상별 named-FEN round trip 150개
- 75개 기본 이동 목적지 집합
- Berolina, Grasshopper, Cannon, Squire, Beacon, Missionary, Paladin 특수 이동 제약
- depth-2 perft 및 incremental hash / make-undo
- G2 상태 이동·memory·Aura·color flip
- G3 경로 및 check detection
- G4 Thief capture/quiet-jump/history/forced continuation/FEN/search
- named-piece classical alpha-beta search smoke test

검증은 GCC 14.2.0, Linux x86-64, `optimize=no`, NNUE embedding disabled build에서 수행했습니다. 이 결과는 기능 회귀 검증이지 최적화 성능, self-play 강도 또는 전체 V19 parity 검증이 아닙니다.

## 남은 구현 순서

1. G5 — Grappler pull/swap/reposition, Log, Merchant, Wizard 등 비이동 Action API 및 강제 추가 행동.
2. G6 — 일반 특수 포획/후속 효과: Missionary conversion, Assassin/Jester 대상 제한, Bear/Hedgehog retaliation, Killer/Reaper 처형 및 승리 판정.
3. G7 — 자동 이벤트·turn timer·capture ledger·Chance outcomes 및 reversible event journal.
4. G8 — neutral actor, royal-role/crown semantics, board objects와 보호/targetability.
5. G9 — multi-cell footprint/HP/core linking, Chance-aware search, evaluation/NNUE 및 전체 V19 terminal semantics.

각 항목은 해당 기물의 중반 상태를 직접 주입한 V19-vs-Fairy 회귀 fixture와 make/undo/hash/FEN 테스트가 있어야 완료 처리합니다.