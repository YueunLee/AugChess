# G5b — Log 방향 지정 및 자동 굴림

## 규칙 의미

Log는 방향을 지정할 때 움직이지 않는다. 플레이어는 Log에 인접한 8칸 중 하나를 선택하며, 선택한 칸의 상대 위치가 이후 굴림 방향을 나타낸다. UCI action은 일반 이동과 구별하기 위해 `l` suffix를 사용한다. 예를 들어 `d4e4l`은 d4의 Log가 동쪽을 선택한다는 뜻이며, Log는 d4에 그대로 남는다.

방향 지정 action은 턴을 소비한다. Log의 countdown은 2로 설정된다. 상대의 한 수가 완료되면 1이 되고, Log 소유자의 다음 수가 완료되면 0이 되어 그 소유자의 턴 종료 처리에서 한 칸 자동으로 굴러간다. 굴림에 성공하면 같은 방향과 countdown을 유지해 소유자의 다음 차례에도 한 칸씩 진행한다.

## 자동 굴림과 정지 조건

- 굴림은 Log 소유자의 action이 완료된 뒤에만 평가한다.
- 보드 밖으로 나가려는 경우 방향과 countdown을 지워 정지한다.
- 아군, King, Guard, Jester, Wall, Football, BlackHole, capture-protected 또는 fresh-capture-blocked 대상, pseudo-royal 대상 앞에서는 포획하지 않고 정지한다.
- 그 밖의 적 단일 칸 기물은 자동 포획하고 Log가 해당 칸으로 이동한다.
- 자동 포획은 half-move clock과 castling-right 상태를 갱신한다.

## 상태·탐색 통합

- 방향과 countdown은 Log 인스턴스에 귀속되므로 Log가 이동하면 상태도 함께 이동한다.
- FEN 확장 marker `ld@<square>=<direction>:<countdown>`으로 저장한다. 방향 코드는 N, NE, E, SE, S, SW, W, NW 순서로 1–8이다.
- 방향과 countdown은 position hash에 포함된다.
- 자동 굴림으로 이동·포획된 Log 상태는 child `StateInfo` undo journal에 기록하고, 부모 action을 되돌릴 때 역순 복구한다.
- 일반 이동, Grappler pull, Log 방향 action에서 턴이 실제로 끝날 때 countdown을 감소시킨다. Thief same-player continuation은 턴 종료가 아니므로 감소시키지 않는다.
- 방향 지정은 체크 회피 행동으로 노출하지 않는다.

## 검증

`tests/augmentchess/test_g5_log.py`는 10개 통합 검사 그룹으로 8방향 생성, stationary direction action, FEN/hash round-trip, 상대 응수 후 countdown, 소유자의 다음 action 뒤 자동 이동, 반복 굴림, 적 포획, 아군 blocker, 보호 대상 blocker, 체크 중 방향 action 제한, perft make/undo 및 alpha-beta search 경로를 확인한다. GCC Release와 G5b 전용 Debug 빌드에서 각각 10개 그룹이 통과했다.

## 범위 제한

이것은 완전한 G5 Action API가 아니다. 현재 포팅은 8×8 보드의 단일 칸 기물과 명시한 blocker predicate를 대상으로 한다. 원본 V19의 high-ground/collapsed terrain, multi-cell capture, 파손된 대형 기물 처리, 전체 indirect-capture protection 및 capture-triggered 후속 이벤트는 포함하지 않는다. 원본 V19는 Log가 King을 잡으면 게임 종료로 처리하지만 Fairy-Stockfish 단계에서는 terminal/royal-role G9가 구현되지 않았으므로 King 및 pseudo-royal 대상을 blocker로 취급한다. 여러 Log의 자동 굴림 순서는 원본 런타임의 PieceId 정렬 대신 보드-square 순서로 처리한다. 이러한 차이가 있으므로 G5b는 명시적인 부분 구현이며 full V19 parity를 뜻하지 않는다.
