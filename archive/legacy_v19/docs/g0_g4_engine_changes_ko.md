# G0–G4 엔진 변경 상세

이 문서는 `patches/augmentchess_v19_g0_g4.patch.gz`가 Fairy-Stockfish에 추가하는 변경을 구조별로 설명합니다.

## 1. Piece identity / PieceSet / FEN

Upstream의 PieceType은 6비트/64개였고 PieceSet은 `uint64_t`였습니다. 표준 기물과 75개의 V19 기물을 함께 독립 타입으로 표현하기 위해 PieceType을 7비트/128개로 확장하고 PieceSet을 2×64-bit로 바꿨습니다. 관련 배열, bit operations, piece encoding, parser, move encoding과 king sentinel도 같이 수정했습니다.

FEN 한 글자 알파벳만으로는 표준 6종 외 75종을 표현할 수 없으므로 `{PieceName}` / `{pieceName}` named token 문법을 추가했습니다. Parser뿐 아니라 Position의 FEN serialization, UCI display 및 관련 API/출력 경로가 token identity를 보존하도록 연결했습니다.

## 2. Per-instance StateInfo

같은 PieceType이어도 개별 V19 piece는 서로 다른 상태를 가질 수 있습니다. 이를 위해 각 물리 기물에 안정적인 uint64 instance ID를 부여하고, 이동 시 ID와 piece-local flags/profile/history를 함께 옮깁니다. 포획 시 ID는 제거되며 새 identity는 다음 ID를 받습니다.

`StateInfo`에 V19별 state array 및 color-level memory를 추가했습니다. StateInfo는 search의 make/undo 경로에서 복사되므로 대부분의 작은 상태는 기존 Position undo 구조를 재사용합니다. FEN의 `v19state=` 확장 필드는 instance ID, next-ID, 이동 기억, profile flags 및 Thief continuation을 저장합니다. 해당 상태는 incremental position key에도 반영됩니다.

## 3. Move generation / attack detection

정적 Betza만으로 표현할 수 없는 이동은 `Position::v19_path_move_squares()`를 통해 특수 목적지 집합을 생성합니다. `moves_from()`과 `attacks_from()` 양쪽에 같은 규칙을 연결해 단순 합법 이동과 왕 안전/체크 판정이 서로 다른 경로를 사용하는 일을 방지했습니다.

Pawn 이동은 일반 기물 move generator와 별도이므로 Standard Bearer Aura/Trickster Pawn profile은 `movegen.cpp` 및 Pawn attack path에도 연결했습니다.

## 4. G2 상태 의존 기능

현재 구현한 Berserker, Clockwork, Princess, Windmill, Parrot/Medium, Standard Bearer, Herald, Trickster, Royal Knight는 모두 Position state와 합법 수 생성에 연결되어 있습니다. 각 항목별 상태 조건은 `tests/augmentchess/test_v19_catalogue.py`의 전용 fixture로 확인합니다. 열거하지 않은 상태 효과까지 구현했다는 의미는 아닙니다.

## 5. G3 path-based movement

Protestant, Prime Minister, Hook/Brutus, Cardinal, Cannon, Pegasus의 경로 생성은 단일 직선 Betza rider와 의미가 달라 C++ 경로 계산을 추가했습니다. 이 경로 계산은 공격 판정에도 반영합니다. 예를 들어 Protestant의 점유 통과 이동이 상대 King에 대한 check를 만들 수 있고, Cardinal의 반사 경로가 실제 도달 목적지와 같은 attack map을 사용합니다.

## 6. G4 Thief와 search 의미

Thief는 이동 이력과 강제 continuation을 갖기 때문에 Piece-local state만 추가해서는 충분하지 않습니다.

- `v19ThiefLastDirection` / `v19ThiefVisited`는 같은 턴의 이동 제약을 보존합니다.
- `v19ThiefContinuationId`는 강제 후속 이동을 수행해야 하는 물리 기물 ID를 가리킵니다.
- 조용한 점프가 발생하고 후속 합법 수가 존재할 때만 continuation을 활성화합니다.
- continuation 중에는 다른 기물의 pseudo-legal/legal 이동을 거부합니다.
- continuation을 소비한 이동 이후 정상적으로 turn을 전환하고 Thief 이력을 초기화합니다.

중요한 세부사항: Fairy-Stockfish `between_bb(from,to)`는 목적지 칸을 포함하는 semi-open bitboard입니다. 이를 intermediate blocker 집합으로 그대로 사용하면 직접 포획도 막힙니다. Thief capture 경로 검사에서는 목적지 bit를 제외해 엄밀히 중간 칸만 검사합니다.

검색에서는 강제 후속 수를 일반 qsearch로 보내면 안 됩니다. qsearch는 quiet move를 생략하고 stand-pat을 허용하기 때문입니다. continuation이 있으면 depth 0 노드도 full move generator를 사용하는 depth-one search로 승격합니다. 같은 플레이어가 계속 움직이는 continuation child에서는 negamax 관점의 부호를 뒤집지 않고 동일한 alpha-beta window 관점을 유지합니다. 해당 continuation 상태에서는 null-move, futility 및 move-count pruning도 비활성화합니다.

## 7. 수정된 upstream 소스 파일

Aggregate patch가 수정하는 파일은 다음 16개입니다.

- `src/apiutil.h`
- `src/bitboard.h`
- `src/ffishjs.cpp`
- `src/movegen.cpp`
- `src/nnue/evaluate_nnue.cpp`
- `src/nnue/features/half_ka_v2.h`
- `src/parser.cpp`, `src/parser.h`
- `src/position.cpp`, `src/position.h`
- `src/search.cpp`
- `src/types.h`
- `src/uci.cpp`, `src/ucioption.cpp`
- `src/variant.cpp`, `src/variant.h`

수정 소스는 Fairy-Stockfish의 GPL-3.0 조건을 따릅니다.