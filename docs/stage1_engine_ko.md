# Fairy-Stockfish Stage 0+1 엔진

이 구현은 기존의 G0–G9 또는 M1–M3 분류/패치 체인을 사용하지 않는다. 기준은 AugChess의 Stage 0–4 단계 분류이며, 이 변경은 **Stage 0의 정적 10종을 보존하면서 Stage 1의 특수 이동 8종을 Fairy-Stockfish C++ 엔진에 추가**한다.

## Stage 0 roster

표준 체스 6종에 다음 10종을 더한다.

| 기물 | FEN 문자 | 이동 |
|---|---:|---|
| Fanatic | `Y/y` | 전방 직선 최대 2칸 |
| Alfil | `A/a` | 대각선 2칸 도약 |
| Alibaba | `X/x` | Alfil + Dabbaba 도약. 기존 Eagle과 동일한 기물이며 명칭은 Alibaba로 통일 |
| Camel | `M/m` | (3,1) Knight 계열 도약 |
| Grasshopper | `G/g` | Queen 방향 첫 장애물을 넘은 바로 다음 칸에 착지 |
| Man | `U/u` | King-step, 단 왕 역할은 아님 |
| Archbishop | `H/h` | Bishop + Knight |
| Chancellor | `C/c` | Rook + Knight |
| Amazon | `Z/z` | Queen + Knight |
| Lobster | `L/l` | 진영 기준 전방 직선 또는 전방 대각선 한 칸 |

## Stage 1 roster 및 C++ 규칙

| 기물 | FEN 문자 | 구현 규칙 |
|---|---:|---|
| Berolina Pawn | `D/d` | 일반 폰의 quiet/capture 기하를 반대로 적용한다. 전방 대각선으로 조용히 이동하고, 초기 두 칸 이동도 같은 대각선으로 한다. 포획은 정면 한 칸에서만 허용한다. 승격과 별도 앙파상 victim square를 지원한다. |
| Monsignor | `E/e` | Bishop 방향으로 최대 3칸 이동한다. 중간 기물은 통과하며, 도착 칸은 비어 있거나 적 기물이어야 한다. |
| Cannon | `F/f` | 직교 방향으로 정확히 하나의 비-Cannon screen을 넘어 이동하거나 포획한다. screen 뒤의 빈 칸으로 이동할 수 있고, 첫 비-Cannon 점유 칸을 포획할 수 있다. Cannon은 screen이 될 수 없고 다른 Cannon을 포획할 수 없으며 경로를 막는다. |
| Unicorn | `I/i` | 보드의 모든 빈 칸으로 이동한다. 포획은 Knight offset에서만 허용한다. |
| Herald | `J/j` | 직교 방향 최대 3칸이며 모든 기물을 통과할 수 있다. 포획은 할 수 없다. 적 King 주변 8칸에 착지하면 포획/체크메이트가 아닌 즉시 승리로 처리한다. |
| Cardinal | `O/o` | Bishop ray로 이동하며 보드 경계에서 반사해 계속 진행한다. 첫 점유 칸에서 멈춘다. 경계를 넘어 wrap하지 않으며 이미 방문한 칸으로 반복하지 않는다. |
| Prime Minister | `S/s` | King-step을 최대 두 번 연속 수행한다. 두 번은 하나의 장거리 Move가 아니라 **별도 Action 두 개**다. 첫 Action 후 같은 Prime Minister만 움직일 수 있고, side-to-move는 유지된다. 두 번째 Action 후 턴을 전환한다. 탐색도 같은 플레이어의 값을 부호 반전 없이 이어서 평가한다. |
| Hook | `V/v` | Rook처럼 직교 이동하며, 꺾지 않거나 빈 칸에서 한 번 90도 꺾을 수 있다. 중간 경로와 꺾는 칸은 비어 있어야 하며 포획은 최종 도착 칸에서만 가능하다. |

Prime Minister continuation, Herald winner 및 Berolina의 실제 EP victim은 `StateInfo`, Zobrist key, FEN extension, make/undo에 반영한다. FEN 확장 필드는 각각 `s1pm=<square>`, `s1hw=w|b`, `s1be=<square>`다. 이 확장은 Fairy-Stockfish 내부 FEN용이며 표준 외부 PGN 호환 필드는 아니다.

## 제외 범위

Stage 1은 이동 규칙만 구현한다. 카드 효과, 설치물/지형, 특수 포획 효과, 이벤트·Chance, 자원, 대형 footprint, HP 및 나머지 Stage 2–4 기물은 이 patch에 포함되지 않는다. 특히 G0–G4 기반 엔진 변경을 Stage 1의 기반이나 prerequisite로 사용하지 않는다.

## 빌드 및 검증

저장소 루트에서 실행한다.

```bash
git submodule update --init -- engine
bash scripts/build_stage1_engine.sh
```

스크립트는 다음을 수행한다.

1. `engine` submodule이 upstream commit `4779441312a5ddfbee5e340ce46a6b95d23cd421`인지 확인한다.
2. pinned submodule을 `build/fairy-stockfish-stage0-stage1/engine`에 별도로 export한다. submodule working tree는 수정하지 않는다.
3. Stage 0+1 전용 patch를 checksum 검증 후 적용한다.
4. Stage 0 및 Stage 1 variant parser를 검증한다.
5. Stage 1 UCI/perft/search 회귀와 기존 Stage 0 이동 기하 회귀를 실행한다.

환경 변수 `COMP`, `COMPILER`, `JOBS`, `ARCH`, `OPTIMIZE`, `LARGEBOARDS`, `STAGE1_BUILD_DIR`로 빌드 구성을 바꿀 수 있다. 빠른 기능 검사는 `OPTIMIZE=no LARGEBOARDS=no`를 사용할 수 있고, Stage 0 NNUE 파이프라인과 같은 큰 보드 빌드는 `LARGEBOARDS=yes`를 유지한다.

Stage 1 엔진은 다음 위치에 생성된다.

```text
build/fairy-stockfish-stage0-stage1/engine/src/stockfish
```
