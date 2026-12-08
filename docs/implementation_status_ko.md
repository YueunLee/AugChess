# 구현 상태

기준 자료: Augment Chess V19 Task97 runtime package의 기물 명세와 Native 이동/전이 코드. 표준 체스 6종을 제외한 변형 기물은 75종입니다.

## 현재 범위

- Fairy-Stockfish upstream commit 4779441312a5ddfbee5e340ce46a6b95d23cd421을 submodule로 고정했습니다.
- 정적 이동 프로필 20개(기본 제공 6개 + custom Betza 14개)를 설정했습니다.
- Offering/Knightmaster는 Fers, Reaper/VIP는 KA 기본 행마를 공유하므로 V19 이름 22개를 매핑합니다.
- 파서 및 UCI/perft 기반 26개 integration checks가 통과합니다.
- 이번 단계에서 upstream C++ 코드는 수정하지 않았습니다. 이 범위의 기본 이동 기하는 설정만으로 표현 가능했습니다.

## 매핑과 빠진 능력

- Alfil, Chancellor, Archbishop, Fers, Wazir, Amazon: 기본 이동 기하.
- Berolina Pawn: 전진 대각선 quiet step, 첫 이동 2칸 대각선, 전진 직선 capture. 추가 카드/특수 규칙은 미검증.
- Reaper/VIP: KA 기본 기하만. 자동 처형·상태·개별 정체성 미구현.
- Grasshopper: 기본 hurdle 이동.
- Missionary: mF quiet 이동만. 제자리 진영 전환과 대상 자격/왕 처리 미구현.
- Slime: H 기본 이동만. 이동 후 생성/잠금 미구현.
- Standard Bearer: 기본 이동만. 오라 및 조건부 포획 미구현.
- Beacon: mK quiet 이동만. 활성/지속 효과 미구현.
- Paladin: mN quiet 이동만. 오라 효과 미구현.
- Camel, Eagle, Bat: 기본 이동 기하.
- Killer: B2 기하만. 자동 왕 추적/처형 미구현.
- Herald: mR3 기본 이동만. 상태 해제 시 점유 통과 미구현.
- Fanatic: fR2 기본 이동만. Retreat 상태 미구현.

75종 중 22개 이름만 위 20개 프로필에 연결되어 있습니다. 다른 53종은 이동 경로 꺾임/반사, 상태 의존 이동, 조건부 포획, 보드 객체, 비이동 행동, Chance, 다중 칸 footprint/HP 등의 별도 구현 검토가 필요합니다.

## 구조적 제한과 다음 작업

현재 variant는 표준 체스 기물 외 FEN 문자를 20개 모두 사용하므로, 이 한 variant에 독립적인 변형 기물 identity를 더 추가할 수 없습니다. 전체 75종을 단일 상태에서 구별하려면 Fairy-Stockfish의 FEN 문자 및 PieceType 용량, 저장/검색/평가 경로를 C++로 확장해야 합니다.

다음 단계는 단일 칸·단일 상태의 능력부터 V19 전이 명세에 맞춰 구현하는 것입니다. 우선 후보는 Missionary 전향, Beacon/Paladin 상태 효과, Herald 상태 의존 점프, Killer/Reaper 자동 후속 전이입니다. 모든 추가 구현은 실제 midgame 상태 parity fixture를 붙여 검증해야 합니다.

이 결과는 정적 이동 prototype이며, 전체 Augment Chess 규칙 엔진이나 V19 수준으로 조정된 AI가 아닙니다.
