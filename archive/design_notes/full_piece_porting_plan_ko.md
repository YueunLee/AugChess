# Augment Chess V19 전체 변형 기물 Fairy-Stockfish 이식 가능성 및 엔진 수정 설계

- 기준 V19 패키지: `AugChess_NativeOpenSpiel_v0.80.0_Task97_StandardChess_ExactQ_Runtime.zip`
- Fairy-Stockfish 기준: upstream commit `4779441312a5ddfbee5e340ce46a6b95d23cd421` (2026-12-04)
- 범위: 표준 체스 6종을 제외한 V19 에디터 변형 기물 75종
- 목적: 기물별 동작 요구를 Fairy-Stockfish 구조에 대응시키고, 같은 엔진 변경을 요구하는 기물은 그룹화
- 이동 전용 AI의 75종 전체 분류: docs/movement_only_piece_groups_ko.md
- NNUE packed-SFEN piece-index 확장: docs/nnue_piece_type_extension_ko.md

## 1. 결론

전체 75종은 Fairy-Stockfish fork를 수정하면 원칙적으로 구현 가능하다. 다만 현재 엔진의 `variants.ini`/Betza 확장만으로 75종의 실제 V19 동작을 완성할 수는 없다. 단순 행마는 기존 설정으로 상당수 표현할 수 있지만, 다음 기능들은 엔진의 자료 구조와 탐색 전이를 확장해야 한다.

1. 75개 identity를 동시에 보존하는 PieceType/FEN 체계
2. 기물별 상태 및 상태 의존 이동
3. 일반 포획과 다른 대상 자격·특수 포획 결과
4. 출발-도착 이동이 아닌 Action과 자원·추가 행동
5. 턴 경계 효과, 타이머, 자동 후속 전이 및 Chance node
6. 다중 칸 footprint·HP·연결된 body/core

이번 문서는 설계 검토다. 여기서 제시한 C++ 변경은 아직 구현되거나 테스트된 것이 아니다. V19 동작은 기준 Task97 패키지의 JavaScript 이동 생성기와 Native C++ 이동/전이 구현을 근거로 요약했다.

## 2. Fairy-Stockfish의 현재 구조

### 2.1 정적 variant 설정과 Betza

- `src/variants.ini`: variant 상속, 기물 문자, 이동 규칙, 승격·앙파상·포획 등 variant-level 옵션을 정의한다.
- `src/parser.cpp`, `src/variant.h/.cpp`: INI를 읽어 `Variant` 객체를 구성한다. `Variant`는 기물 종류와 규칙을 보유하지만, 기본적으로 게임 전체에 고정된 variant 설정이다.
- `src/piece.h/.cpp`: `PieceInfo`에 `steps`, `slider`, `hopper`를 방향과 `QUIET/CAPTURE` modality별로 저장한다. `from_betza()`는 정해진 이동 atom, 방향, 거리, quiet/capture, hopper 등의 정적 이동 규칙을 파싱한다.
- upstream `variants.ini`는 `customPiece1`부터 `customPiece25`까지의 일반 custom Betza 슬롯과 별도의 custom king movement를 문서화한다. 지원 Betza는 제한된 부분집합이다. 이는 현재 overlay가 쓴 14개 슬롯이 upstream의 전체 custom 슬롯 수라는 뜻은 아니다.

따라서 일반적인 leaper/rider/hopper, 방향 제한, 거리 제한, quiet-only/capture-only 이동은 설정으로 추가할 수 있다. 그러나 기물별 런타임 상태, 보드 조건, 비표준 행동, 포획 후 이벤트는 Betza 문자열만으로 표현되지 않는다.

### 2.2 합법 수 생성

`src/movegen.cpp`의 일반 생성기는 기물 종류별 bitboard를 순회한다. 각 기물에 대해 `Position::attacks_from()`과 `Position::moves_from()`를 호출하고, 점유된 목적지는 포획 후보, 빈 목적지는 조용한 이동 후보로 만든다. 이후 `generate<LEGAL>()`에서 왕 안전 등 합법성을 필터링한다.

현재 구조는 `from-square -> to-square` 형태의 일반 체스 이동을 기본 단위로 한다. 경로 자체가 의미를 갖는 이동(한 번 꺾기, 반사, portal, 중간 기물 sweep), 대상 종류에 따라 다른 포획, 위치를 바꾸지 않는 전향 등은 별도 generator/action 경로가 필요하다.

### 2.3 Position과 되돌리기

- `Position`은 `board[SQUARE_NB]`, `byTypeBB[PIECE_TYPE_NB]`, 색상 bitboard, piece count 등을 사용한다.
- `StateInfo`는 해시, 캐슬링, 앙파상, wall/gate, capture, promotion, 일부 variant 효과 등을 저장한다. 하지만 임의의 각 기물 인스턴스별 속성·타이머·기억을 저장하는 일반 상태 저장소는 아니다.
- `Position::do_move()`/`undo_move()`는 search에서 모든 수를 적용·복구하는 핵심 경로다. 일반 경로는 하나의 말을 하나의 칸에서 다른 칸으로 옮기는 이동과 직접 포획을 중심으로 되어 있다. Fairy-Stockfish에는 blast/petrify 등 특정 variant 후속 효과도 있지만, 이는 일반화된 임의의 V19 이벤트·다중 행동 저널과는 다르다.
- 모든 상태 변화는 `undo_move()`에서 정확히 복구되어야 하며, Zobrist hash/repetition key에도 포함되어야 한다.

### 2.4 기물 종류·색상·FEN 제한

기준 upstream의 `src/types.h`는 `PIECE_TYPE_BITS = 6`, `PIECE_TYPE_NB = 64`, `KING = 63`을 사용한다. `PieceSet`도 `uint64_t` 기반이다. 일반 custom Betza 슬롯은 25개이고 마지막 별도 슬롯은 custom royal/king movement 용도로 예약되어 있다.

V19의 표준 6종과 변형 75종을 모두 독립 identity로 표현하려면 최소 81개 타입이 필요하다. 따라서 PieceType을 최소 7비트로 확장하고, `PieceSet`을 128-bit bitset 또는 2-word bitset으로 바꾸어야 한다. `Piece`, `PIECE_NB`, type별 배열, 반복문, parser, evaluation indexing 등 이 상수에 의존하는 모든 코드를 조사해야 한다.

또한 Fairy-Stockfish `Variant::add_piece()`와 현재 FEN parser는 한 기물 종류를 한 알파벳 문자로 식별하고 대문자/소문자로 색을 구분한다. 한 글자 알파벳 26개 중 표준 체스 6종을 유지하면 추가 identity는 최대 20개다. 현재 v0.1 overlay가 6개 내장 type과 14개 custom type을 사용한 것은 이 20개 문자 공간을 다 썼기 때문이다. **upstream의 일반 customPiece 슬롯은 25개이므로, 'customPiece가 14개뿐'이라는 설명은 잘못이다. 실제 병목은 75 identity를 위한 FEN/기물 식별 체계다.**

75종을 한 판에서 구분하려면 한 글자 FEN을 다중 문자 token 또는 별도 ID 기반 board notation으로 확장해야 한다. `Position::set()/fen()`, `Variant::pieceToChar`, `parser.cpp`, UCI/API의 position 입력·출력 및 GUI 연동을 함께 바꿔야 한다.

### 2.5 Move와 Search

`Move`는 32-bit 정수 bit-field로 출발/도착 칸, move type, 승격/보조 piece 정보를 담는다. `SPECIAL` move type이 있더라도 pull, in-place conversion, swap, merchant purchase, wizard spell, direction selection처럼 여러 대상·값을 갖는 모든 V19 행동을 그 필드에 무리하게 끼워 넣을 수는 없다. 일반 이동과 특수 행동을 구별하는 tagged `Action` 구조체 또는 확장된 action ID/encoding이 더 안전하다. 이 경우 move list, TT move, PV, UCI 문자열 변환도 함께 수정해야 한다.

`src/search.cpp`는 기본적으로 2인 교대 zero-sum negamax alpha-beta를 사용하며, 수를 적용하고 자식 값을 부호 반전해 부모로 돌려준다. V19의 추가 행동/Encore처럼 같은 플레이어가 계속 행동하는 상황과, Offering/Undead/Monster 등의 확률 결과는 이 기본 전제와 맞지 않는다. 추가 행동은 turn owner를 보존하는 전이 규칙이 필요하고, Chance는 가능한 결과의 확률 가중 기대값 또는 별도 샘플링 탐색이 필요하다. 확률 결과를 `do_move()` 안에서 임의로 뽑는 것만으로는 올바른 확률 탐색이 되지 않는다.

### 2.6 평가

`Variant`에는 기물 재료값 설정이 있고, `variant.cpp`는 PieceType별 NNUE feature index를 구성한다. type 수를 늘리면 인덱스/배열/feature dimension을 바꿔야 한다. 초기 동작 검증은 classical evaluation으로 시작할 수 있지만, 강한 Augment Chess 엔진을 목표로 하면 새 기물 feature를 포함한 NNUE 학습·검증이 필요하다.

## 3. 공통 수정 그룹

아래 코드는 4절의 기물 표에서 사용한다. 한 기물은 여러 그룹에 동시에 속할 수 있다.

| 코드 | 수정 그룹 | Fairy-Stockfish에서 주로 수정할 곳 | 필요한 이유 |
|---|---|---|---|
| **G0** | 기물 identity·자료형·직렬화 | `types.h`, `variant.h/.cpp`, `parser.cpp`, `position.cpp` FEN, UCI/API | 81개 이상의 PieceType, PieceSet, Piece 배열과 75종 identity를 보존할 FEN token이 필요 |
| **G1** | 정적 이동 기하 | `variants.ini`, `piece.h/.cpp`, 일부 `movegen.cpp` | Betza로 표현 가능한 기본 이동. 단순 leaper/rider/hopper는 수정량이 작음 |
| **G2** | 상태 의존 이동 | `Position`, `StateInfo`, `attacks_from/moves_from`, `movegen.cpp`, hash/undo | 기물별 모드, 타이머, 복사한 이동 profile, 보드 상태 조건을 읽어 합법 수를 생성해야 함 |
| **G3** | 경로 기반 이동 | `movegen.cpp`, `Position` path/attack API, legality/check detection | 꺾임, 반사, 점유 통과, portal, sweep, hurdle path 등은 목적지 bitboard만으로 부족하고 경로 정보를 보존해야 함 |
| **G4** | 대상·포획·보호 규칙 | `movegen.cpp`, `Position::legal/attackers_to`, capture/apply 경로 | 적의 종류·왕 역할·보호 상태에 따라 포획 가능 여부와 결과가 달라짐 |
| **G5** | 별도 행동·자원 | `Action`/move list, UCI/API, `do_action/undo_action`, search | from-to 이동이 아닌 pull, 전향, swap, 구매, 주문, 방향 선택, 재배치 등 필요 |
| **G6** | 이벤트·타이머·Chance·턴 제어 | per-piece state, event scheduler, `StateInfo` delta journal, hash, `search.cpp` | 소유자 턴 시작/종료, 매 ply, 지연 효과, 자동 전이, Chance, extra turn을 처리해야 함 |
| **G7** | 다중 칸·HP·연결 body | `Position` occupancy, piece identity, path collision, apply/undo, FEN, evaluation | 한 기물이 여러 칸을 차지하고 body/core 관계와 손상 상태를 가짐 |
| **G8** | 왕 역할·중립·정지 객체 | role/owner model, check/terminal logic, `kingType`, `Color` 의존 배열 | 여러 왕 역할 identity, 왕 역할 변화, neutral actor, 포획 불가 설치물 등을 구별해야 함 |
| **G9** | 탐색·평가 확장 | `search.cpp`, TT/PV, `evaluate.cpp`, NNUE feature pipeline | Chance expectation, 동일 플레이어 연속 행동, 중립 자동 행동 및 새 기물 평가 필요 |

### 3.1 공통 기반 구조를 어떻게 바꿀 것인가

1. **Per-piece state**: 각 보드 기물에 안정적인 `PieceId`를 부여하고 `PieceState`에 mode, owner-turn countdown, capture counter, copied movement profile, lock, exposure count, retaliation charge, HP, royal role 등을 둔다. 타입 전체에 걸리는 상태가 아니라 개별 인스턴스 상태로 보존해야 한다.
2. **Undo journal**: 한 행동이 여러 말을 이동/제거/생성하거나 여러 상태를 바꿀 수 있으므로, `StateInfo`에 고정된 필드 몇 개를 추가하는 방식만으로는 부족하다. 행동마다 변경 전 값을 기록하는 delta journal을 두고 undo가 journal을 역순 복구하도록 설계한다.
3. **Hash**: piece placement뿐 아니라 PieceId, per-piece state, owner, timer, resource, pending event, terrain/body state, actor/turn phase까지 position key에 포함해야 한다. 그렇지 않으면 서로 다른 게임 상태가 TT/repetition에서 같은 상태로 취급될 수 있다.
4. **Action**: 일반 이동 외에 target conversion, pull, swap, buy, spell, direction choice, delayed-effect resolution 등 action kind와 필요한 대상·수치 필드를 표현한다. action notation, parser, move picker, TT/PV 저장을 함께 변경한다.
5. **Search**: player decision node는 max/min, Chance node는 `sum_i p_i V(s_i)`, neutral deterministic event는 강제 전이로 구분한다. 같은 플레이어의 extra action에서는 단순히 `-search()`로 값을 반전시키면 안 된다.
6. **Board occupancy**: 다중 칸 기물은 하나의 PieceId가 여러 square를 점유하는 구조가 필요하다. bitboard는 단순한 piece anchor만 표현하는 것이 아니라 전체 footprint와 blocked cells를 일관되게 제공해야 한다.

## 4. 전체 75개 변형 기물 분류

기호는 3절의 수정 그룹을 뜻한다. “기본 행마”는 해당 기물의 주요 이동 모양을 Fairy-Stockfish Betza/기본 기물로 표현할 수 있다는 의미이며, V19 능력 전체가 구현된다는 뜻이 아니다.

| # | V19 기물 | 주요 동작·특수 규칙 | 필요한 그룹 | 이식 판단 |
|---:|---|---|---|---|
| 1 | **Berolina Pawn** | 전진 대각선 quiet 이동, 첫 이동 2칸, 바로 앞칸 포획. Retreat/Leap 효과 별도 | G0, G1, G2 | 기본 행마는 Betza 가능. 첫 이동·승격·앙파상·카드 상태는 별도 검증/분기 |
| 2 | **Chancellor** | Rook ray + Knight leap | G0, G1 | 정적 복합 행마. 낮은 난도 |
| 3 | **Archbishop** | Bishop ray + Knight leap | G0, G1 | 정적 복합 행마. 낮은 난도 |
| 4 | **Offering** | Fers 이동. 제거될 때 지연 사건을 예약하고 최고가 비왕 후보 제거 Chance, 이후 홈 rank Amazon 소환 Chance | G0, G1, G6, G9 | 이동은 단순. 지연 event ledger·확률 support·소환·undo/search는 큰 수정 |
| 5 | **Wanderer** | Wazir 이동. 같은 ply에서 이미 움직였으면 다시 행동 불가 | G0, G1, G2, G6 | 행마는 단순. ply당 행동 잠금의 per-piece state 필요 |
| 6 | **Crown** | 현재 Task97 October-7 balance에서는 일반 이동 생성 차단. Royal-role/생존 상태는 별도 | G0, G8 | 정지 piece로 둘 수 있으나 왕 역할·terminal semantics가 필요. 과거 King-step 프로필과 혼동 금지 |
| 7 | **Grappler** | Queen 이동 + 정렬된 적을 자기 옆으로 끌어오는 pull. 양쪽 bound; 대형 기물은 footprint 전체 이동 | G0, G3, G5, G6, G7 | 일반 행마는 단순. pull action과 두 기물 상태 변경은 대규모 특수 전이 |
| 8 | **Revolving Door** | Rook 이동/포획. 소유자 턴 경계에서 주변 8칸 점유 기물을 시계방향 회전; 설치물·대형 기물은 고정 장벽 | G0, G1, G6, G7 | Rook 행마는 단순. 턴 경계의 chain/footprint 재배치·충돌 해결은 큰 수정 |
| 9 | **Don Quixote** | 소유자 턴 시작 시 무작위 Knight 이동; 아군 기물은 포획할 수 없음 | G0, G1, G4, G6, G9 | 자동 턴 시작 이벤트, 무작위 이동 결과, 아군 대상 제외가 필요. Knight 행마만으로는 전체 동작을 구현할 수 없음 |
| 10 | **Medium** | 마지막으로 포획된 기물의 이동 profile 복사. 유효한 기억이 없으면 이동 불가 | G0, G2, G6 | 런타임 profile memory가 필요. 전역 PieceMap을 수정하면 다른 Medium 인스턴스/검색 branch가 오염되므로 per-piece state 필수 |
| 11 | **Killer** | B2 대각선 이동. 행동 후 합법 경로상 적 King-role을 자동 추적·포획하고 승리 처리 | G0, G1, G4, G6, G8, G9 | 기본 행마는 단순. 자동 후속 전이와 왕 역할/terminal 처리가 필요 |
| 12 | **Beacon** | 빈 인접 칸으로만 King-step. 활성화 및 지속 효과 별도 | G0, G1, G2, G6 | quiet-only 행마는 Betza 가능. active/timer는 per-piece effect state 필요 |
| 13 | **Transmission Tower** | 정지 설치물. 인접한 자격 있는 아군 minor가 Tower 주변 빈 칸으로 재배치되는 별도 action | G0, G5, G8 | immobile piece는 가능. 다른 기물을 이동시키는 relay action과 target eligibility 필요 |
| 14 | **Barrier** | 정지 장애물/보호 객체. 경로를 막고 왕·특정 기물을 보호 | G0, G3, G4, G8 | wall/immobile 유사 기능은 가능하지만 보호·타깃 불가 규칙 별도 |
| 15 | **Big Rook** | Rook 계열 대형 footprint, HP/내구도 및 다중 칸 충돌 | G0, G7 | 단일 square Rook으로는 불가. multi-cell occupancy/HP 필요 |
| 16 | **Missionary** | 대각선 인접 빈 칸으로 이동. 적 점유 칸이면 자기 자리에 남아 대상 진영을 바꾸는 convert action; 금지 대상·왕 전향 예외 | G0, G4, G5, G8 | `mF`는 빈 칸 이동만. in-place conversion은 일반 capture와 다른 action |
| 17 | **Core** | Colossus의 linked body/core 구성 요소. 독립 이동 piece가 아님 | G0, G7, G8 | 단독 piece로 모델링 불가. Colossus와 동일한 body identity/link 모델 필요 |
| 18 | **Colossus** | 다중 칸 footprint, HP, core 연결 | G0, G7 | 대규모 board representation 변경. 구현 가능하지만 가장 침습적인 축 |
| 19 | **Omega Chesstron** | 대형 기물 전용 dash path 및 sweep/landing 영역 | G0, G3, G7 | 전용 path generator와 footprint/충돌 모델 필요 |
| 20 | **Protestant** | 대각선 최대 3칸. 중간 점유 칸을 통과할 수 있고 Portal 경로 존재 | G0, G3, G4 | 일반 Bishop rider와 다름. 경로를 저장하고 portal/중간 점유를 검사해야 함 |
| 21 | **Herald** | 빈 칸 orthogonal 1~3. `heraldJumpUnlocked` 상태일 때 중간 기물 통과 | G0, G1, G2, G3 | 기본 `mR3` 가능. 상태에 따라 path blocking을 변경해야 함 |
| 22 | **Cannon** | Orthogonal 이동. 목적지 전 정확히 한 screen 필요; screen 뒤 빈 칸 이동 또는 대상 포획. screen 자체 포획 금지 | G0, G3, G4 | Fairy 내장 Cannon과 V19는 quiet 이동의 screen 조건 등이 달라 그대로 재사용 불가. 전용 screen/path 검사 필요 |
| 23 | **Fanatic** | 진영 기준 앞으로 orthogonal 1~2칸, 2칸은 중간칸 비어야 함. Retreat 상태면 후방 추가 | G0, G1, G2 | 정적 전진 profile 가능. Retreat 조건은 status-aware movement |
| 24 | **Prime Minister** | King-step 또는 빈 중간칸을 지나 방향을 바꾸는 두 단계 King-step | G0, G3 | 직선 `K2`로 불가. 2-segment bent-path generator 필요 |
| 25 | **Eagle** | Alfil + Dabbaba leap | G0, G1 | 정적 leaper 조합. 낮은 난도 |
| 26 | **Amazon** | Queen + Knight | G0, G1 | 기본 복합 기물. 낮은 난도 |
| 27 | **Cardinal** | 대각선 이동 중 보드 경계 및 Wall에서 방향 반사 | G0, G3 | 일반 Bishop ray가 아닌 path reflection 필요 |
| 28 | **Pegasus** | 다른 모든 빈 칸으로 이동. 포획은 Knight offset에서만 허용 | G0, G3, G4 | quiet destination과 capture target generator를 분리해야 함 |
| 29 | **Jester** | Queen ray. King-role/Regency heir/Merchant 등 특정 target class만 포획 | G0, G1, G4, G8 | Q geometry는 단순. 대상 타입별 capture predicate 필요 |
| 30 | **Camel** | (3,1)/(1,3) leap | G0, G1 | 정적 leaper. 낮은 난도 |
| 31 | **Log** | 인접 칸 선택으로 이동 방향을 지정; Log 자체는 움직이지 않음 | G0, G5 | Move가 아닌 명령/선택 Action. UCI/API/action list 추가 필요 |
| 32 | **Merchant** | 금화를 지불해 적 기물을 매수·전향. 가격은 가치/왕 역할 등에 따라 다르고 Merchant는 제자리 | G0, G4, G5, G8, G9 | 경제 자원과 대상 선택, 전향 action 필요 |
| 33 | **Hook** | Orthogonal 경로 중 빈 칸에서 한 번 90도 꺾음. Portal/투명 기물 등 경로 의미 포함 | G0, G3 | 직선 rider로 불가. 꺾임이 허용되는 path search 필요 |
| 34 | **Grasshopper** | Queen 방향으로 처음 만나는 점유 칸을 hurdle로 삼아 바로 다음 칸 착지 | G0, G1 | Betza grasshopper/hopper로 표현 가능. 경계·hurdle cases 테스트 |
| 35 | **Dragon** | Knight leap 또는 자격을 만족하는 아군 기물과 위치 교환 | G0, G4, G5, G7 | N 이동은 단순. ally swap은 2개 piece 이동/대상 검사/undo 필요 |
| 36 | **Royal Knight** | Knight leap. Royal-knight-king effect가 켜지면 King-step 추가 | G0, G1, G2 | 상태 의존 복합 행마 |
| 37 | **Man** | King-step 한 칸 | G0, G1 | 정적 행마는 단순. 왕 역할과 구별되는 identity 보존 필요 |
| 38 | **Assassin** | Knight leap + Queen ray에서 첫 점유 적이 King-role이면 원거리 포획 | G0, G3, G4, G8 | N 이동은 단순. royal-only ray capture는 target-sensitive attack 필요 |
| 39 | **Reaper** | King-step + Alfil. 인접한 아군이 적에게 제거될 때 counter; 세 번째 누적 시 적 King-role 실행·이동·승리 | G0, G1, G4, G6, G8, G9 | KA 행마만 단순. allied-death observer, counter, automatic execution, terminal 처리 필요 |
| 40 | **Knightmaster** | Fers 대각선 한 칸 | G0, G1 | 정적 행마. Offering과 geometry만 공유 |
| 41 | **Standard Bearer** | Pawn 이동 + 좌우 한 칸 이동. 같은 rank 아군 Pawn aura; lateral capture에는 capture-ready 조건 | G0, G1, G2, G4 | 정적 geometry만 부분 근사. aura와 conditional lateral capture가 필요 |
| 42 | **Guard** | King-step. 일반 포획 대상이 될 수 없고 자신도 보통 포획하지 못함; 명시된 효과는 예외 | G0, G4, G8 | 단순 King geometry 외에 보호/비포획 정책과 role/identity 필요 |
| 43 | **Recruiter** | King-step. 기본적으로 포획 불가 또는 제한; 카드·효과 예외와 conscription/spawn 연계 | G0, G4, G5, G8 | capture policy + 별도 생성/영입 action 연결 필요 |
| 44 | **Scarecrow** | immobile. 아군 희생 후 pending install; 대기 중 무적, 3 owner-turn 후 설치 | G0, G5, G6, G8 | 설치 객체와 pending event/timer를 분리 저장해야 함 |
| 45 | **Squire** | 기본 Pawn과 같은 이동/포획 | G0, G1 | 기본 Pawn geometry. 독립 identity/카드 효과는 별도 |
| 46 | **Checker** | 전진 대각선 빈 칸 이동 및 적 점프 포획; 마지막 랭크 도달 시 Checker King으로 자동 승격 | G0, G3, G4 | hurdle과 착지 칸을 묶는 jump-capture action 및 Pawn과 같은 승격 전이 필요 |
| 47 | **Checker King** | Checker의 승격 대상; 네 대각선 방향 이동 및 점프 포획 | G0, G3, G4 | Checker jump generator를 네 방향으로 확장하고 승격 직후 새 이동 규칙 적용 |
| 48 | **Wizard** | 빈 인접 칸 King-step + mana 비용이 다른 Lightning/Shield/Meteor/Time Stop 주문 action | G0, G5, G6, G9 | 주문별 resource validation, effect transition, turn-stop semantics 필요 |
| 49 | **Dark Wizard** | 특수 King-role/royal identity. 기준 Native importer의 일반 이동 경로에서 표준 기하를 확정하지 못함 | G0, G8 | 이동을 King-step으로 가정하면 안 됨. 정확한 importer/role path 추적 후 별도 결론 |
| 50 | **Alfil** | (2,2) diagonal leap | G0, G1 | 정적 leaper. 낮은 난도 |
| 51 | **Bat** | Orthogonal 1~2칸, 중간 점유를 통과하지 못함 | G0, G1 | 거리 제한 rider로 표현 가능 |
| 52 | **Windmill** | 인스턴스별 Bishop/Rook mode. 이동 후 매번 mode toggle; 초기 Bishop | G0, G2, G6 | 동적 PieceInfo 선택과 per-piece state toggle 필요 |
| 53 | **Idol** | Queen ray. 특정 상태/Socialism 외에는 포획 불가; 인접 아군에게 합법 후속 수가 있으면 진영당 한 번 Encore 추가 행동 | G0, G4, G6, G8, G9 | immunity와 추가 turn action, side-turn counter, legal-followup check 필요 |
| 54 | **Lobster** | 진영 기준 앞으로 한 칸 직선 또는 좌우 대각선 | G0, G1 | directional Betza로 가능. 단, 현재 overlay는 슬롯 할당하지 않음 |
| 55 | **Baby Bear** | King-step. 소환 후 owner 기준 7수 지나면 Bear로 변환, Queen 이동과 retaliation state 획득 | G0, G2, G6, G7 | timer 기반 타입 변환과 상태 초기화 필요 |
| 56 | **Bear** | Queen ray. 기본 retaliation 2회; 포획 시도자를 제거하고 charge 감소, 왕 공격자면 승리, 이후 잠금 | G0, G4, G6, G8 | ordinary capture를 반격 이벤트로 대체해야 함 |
| 57 | **VIP** | King-step + Alfil. balance/card profile에 따라 활성화; royal role 조건 확인 필요. Reaper counter는 없음 | G0, G1, G2, G8 | KA geometry는 가능. Reaper와 identity/state를 공유하면 안 됨 |
| 58 | **Siege Ram** | Orthogonal 1~2칸. 경로 중간/도착의 아군·적 기물을 sweep/remove | G0, G3, G4, G6 | 일반 R2는 중간 점유를 통과하지 못함. path sweep 및 multi-capture journal 필요 |
| 59 | **Magic Girl** | King-step. Surge 등 상태 효과가 이동 profile/능력 변경 | G0, G2, G6 | K base + effect-specific state transitions |
| 60 | **Berserker** | 자기 편 기물 수에 따라 Q+N, R+K 또는 K-only로 profile 전환 | G0, G2 | 현재 board count 기반 동적 이동 생성 필요 |
| 61 | **Slime** | H (3,0) orthogonal leap. 이동 후 원래 칸에 새 Slime 생성 가능; 다른 기물 이동 잠금 | G0, G2, G6 | multi-piece apply/undo, spawn identity, lock status 필요 |
| 62 | **Siren** | King-step. 소유자 turn 시작 시 적 identity별 연속 인접을 기록; 두 번 연속이면 전향, 대상 whitelist/royal win | G0, G4, G6, G8 | identity-based exposure ledger와 scheduled conversion 필요 |
| 63 | **Trickster** | `tricksterMoveType` 상태로 profile 선택(없으면 Queen); 카드/무작위 선택으로 변경 | G0, G2, G6, G9 | 런타임 profile selection과 Chance/action 전이가 필요 |
| 64 | **Undead** | King-step. 제거 후 Chance/상태에 따라 부활·재생성 | G0, G6, G9 | capture event와 resurrection Chance node 필요 |
| 65 | **Campfire** | Quiet-only Rook ray 및 상하좌우 인접 칸/기물 보호 Aura | G0, G1, G2, G4 | 정적 Rook 이동 외에 인접 보호 대상 판정이 필요하므로 순수 이동 기물이 아님 |
| 66 | **Hedgehog** | King-step. Bear와 같은 retaliation charge; 공격자 제거, 왕 역할 제거 시 승리, 이후 lock | G0, G4, G6, G8 | Bear의 retaliation event pipeline을 공유 가능하나 개별 state/geometry 보존 |
| 67 | **Princess** | 상태에 따라 Fers 한 칸 또는 Queen ray | G0, G2 | per-instance profile state 필요 |
| 68 | **Big Bishop** | Bishop 계열 다중 칸 footprint와 HP/손상 상태 | G0, G7 | Big Rook/Colossus와 같은 occupancy/HP 기반 필요 |
| 69 | **Monster** | 중립 actor. King-step 인접 후보로 3 half-move마다 Chance 자동 이동; 대상별 capture restrictions | G0, G4, G6, G8, G9 | neutral ownership/turn scheduler와 chance/capture eligibility 필요 |
| 70 | **Thief** | Orthogonal 1~3. 중간 점유 jump 조건, 직전 방향 역행/방문 칸 제한, 추가 두 번째 행동 상태 | G0, G2, G3, G5, G6 | path history와 extra-action state가 필요 |
| 71 | **Brutus** | Hook처럼 한 번 꺾이는 직각 경로 + Frontline/보호 등 target 예외 | G0, G3, G4 | Hook path generator 재사용 가능, target rule 별도 |
| 72 | **Clockwork** | Queen ray, 인접 칸 하나 이상 점유 시에만 이동 가능 | G0, G2 | board-context predicate를 move generation 전에 평가해야 함 |
| 73 | **Parrot** | 같은 편에서 마지막으로 이동한 기물의 이동 profile 복사; 유효 memory 없으면 이동 불가 | G0, G2, G6 | side-level last-move memory + per-Parrot dynamic profile query 필요 |
| 74 | **Paladin** | 빈 칸 Knight leap. 적 Paladin의 3x3 Radiance는 착지 금지, Slider는 통과도 금지; 출발 칸 조건 예외 | G0, G2, G3, G4 | quiet N만 Betza 가능. aura가 path/landing legality 모두에 관여 |
| 75 | **Octopus** | King-step. 소유자 turn 종료 때 적이 인접하지 않으면 submerged state | G0, G2, G6 | turn-boundary adjacency event와 상태 전이 필요 |

## 5. 그룹별 구현 가능성 및 수정량

### A. 정적 행마: 수정량 낮음~중간, 구현 가능성 높음

대상: Chancellor, Archbishop, Knightmaster, Alfil, Eagle, Amazon, Camel, Bat, Grasshopper, Man, Lobster, Squire, Campfire의 기본 profile 등.

Betza가 표현할 수 있는 이동은 설정으로 추가한다. 새 C++ move generator를 만들 필요가 없을 가능성이 크다. 다만 V19 identity 전체를 유지해야 하므로 G0 identity/FEN 확장은 별도로 필요하다. Pawn 계열(Berolina, Squire, Standard Bearer)은 첫 이동·승격·앙파상 및 방향 상태를 별도로 검증해야 한다.

### B. 상태 의존 이동: 수정량 중간~높음, 구현 가능성 높음

대상: Medium, Don Quixote memory, Wanderer, Beacon, Herald, Fanatic, Royal Knight, Standard Bearer, Windmill, VIP, Magic Girl, Berserker, Trickster, Princess, Clockwork, Parrot, Paladin, Octopus.

공통 원인은 `PieceInfo`/`PieceMap`이 타입별 정적 이동 profile이고, 같은 type의 모든 인스턴스가 같은 geometry를 공유한다는 점이다. 움직임을 `Position::moves_from(color, type, square)`에서 `pieceId`/`PieceState`를 조회하도록 확장해야 한다. per-piece mode/memory/lock/countdown이 `StateInfo` reversible state와 hash에 들어가야 한다. 상태가 바뀔 때마다 다른 profile의 이동을 반환하게 한다.

### C. 경로 기반 행마: 수정량 높음, 구현 가능성 높음

대상: Hook, Brutus, Cardinal, Protestant, Prime Minister, Cannon, Pegasus, Checker, Checker King, Siege Ram, Omega Chesstron, Thief.

`PieceInfo`의 step/slider/hopper map은 기본적으로 방향과 거리, hurdle 종류를 저장한다. 그러나 V19의 꺾임·반사·portal·중간 점유 통과·경로 sweep 등은 도착 칸만으로 충분하지 않다. `PathCandidate` 같은 자료형으로 출발→중간 경로→착지, hurdle, 반사점, portal, sweep squares를 보존하고, legality와 do/undo가 같은 경로를 사용하게 해야 한다.

### D. 포획·보호·대상 자격: 수정량 높음, 구현 가능성 높음

대상: Missionary, Cannon, Jester, Pegasus, Assassin, Reaper, Standard Bearer, Guard, Recruiter, Barrier, Bear, Hedgehog, Siren, Monster, Paladin, Killer, Dragon 등.

현재 generic generator는 공격 bitboard와 quiet bitboard를 바탕으로 occupied target을 capture로 해석한다. V19는 “그 square로 이동해 포획”과 “제자리에서 대상 진영을 바꿈”, “특정 왕 역할만 포획”, “포획자가 제거되고 대상은 생존”, “특정 영역으로 착지/통과 불가”를 구분한다. `can_capture(attackerId, targetId, context)`와 별도의 `CaptureEffect`/`ActionKind`를 분리해야 한다. Check detection/attack maps도 일반적인 capture 가능성, 위협, 실제 target eligibility를 분리해야 한다.

### E. 별도 행동·자원·추가 행동: 수정량 높음, 구현 가능성 높음

대상: Grappler, Transmission Tower, Missionary, Log, Merchant, Dragon, Wizard, Idol, Recruiter, Scarecrow, Thief.

이 행동들은 출발/도착 칸 이동과 다르거나 여러 개의 board object를 바꾼다. `Action`을 `Move`와 분리하거나 Move의 상위 타입으로 만들고, 종류·대상·자원 비용·선택 파라미터를 담아야 한다. `do_action/undo_action`, notation/serialization, move list, TT/PV, search를 모두 action 단위로 확장한다. Encore/ThiefSecondMove 같은 추가 행동은 행동 뒤에도 동일 플레이어가 계속 선택권을 갖도록 turn controller가 필요하다.

### F. 이벤트·타이머·확률: 수정량 매우 높음, 구현 가능하지만 탐색 구조 변경 필요

대상: Offering, Killer, Revolving Door, Reaper, Scarecrow, Windmill, Idol, Baby Bear, Bear, Slime, Siren, Trickster, Undead, Monster, Thief, Octopus, Beacon 및 각종 turn-boundary effect.

공통 원인은 V19 효과가 일반 수의 즉각적인 from-to 결과가 아니라 특정 소유자 턴 시작/종료, 상대 행동 후, 매 half-move, 일정 turn countdown 이후에 발동한다는 점이다. `EventScheduler`와 per-piece timer, pending trigger queue가 필요하다. 이벤트가 여러 기물·상태·자원을 동시에 바꿀 수 있으므로 delta undo journal과 hash 업데이트가 필수다.

Chance는 실제 플레이에서는 V19 확률 분포에서 outcome을 뽑으면 되지만, AI 탐색에서 최선의 결정을 하려면 chance node를 명시적으로 평가해야 한다. `V(s)=Σ_i p_i V(s_i)`를 구현하거나 샘플링 기반 search를 추가해야 한다. 현재 negamax의 단순 값 부호 반전으로는 충분하지 않다.

### G. 다중 칸·HP·연결 body: 수정량 매우 높음, 구현 가능하지만 기반 모델 변경

대상: Big Rook, Big Bishop, Colossus, Core, Omega Chesstron; Grappler/Revolving Door의 footprint 상호작용도 의존.

현재 board square는 단일 Piece를 보유한다. 한 identity가 여러 칸을 점유하는 `PieceId -> footprint` 모델과 `square -> PieceId` 점유 map이 필요하다. 충돌/포획/이동은 anchor square뿐 아니라 footprint 전체를 대상으로 해야 한다. body/core 링크, HP, 부분 손상/파괴, 다른 기물/설치물/경계와의 상호작용을 apply/undo, hash, repetition, FEN, evaluation에 포함해야 한다.

### H. 왕 역할·중립·정지 객체: 수정량 높음, 구현 가능

대상: Crown, Dark Wizard, VIP, Guard, Barrier, Transmission Tower, Scarecrow, Core, Monster 및 여러 royal-target effects.

`Variant::kingType`은 기본적으로 variant 전체의 king movement type을 가리킨다. V19처럼 여러 독립 기물이 왕 역할을 가지거나 효과에 따라 역할이 바뀌는 것을 완전히 표현하지 못한다. per-piece `royalRole` 및 terminal policy가 필요하다. `Color`도 WHITE/BLACK 2값을 전제로 여러 array와 `~color` 연산에 쓰인다. Monster는 제3의 승리 플레이어로 만들 필요는 없지만, 중립 환경 actor/자동 행동으로 처리할 별도 ownership/actor semantics가 필요하다. Dark Wizard의 정확한 이동은 Task97 소스 경로에서 확정되지 않았으므로 해당 동작은 추가 추적 전까지 미정으로 유지해야 한다.

## 6. 전체 구현 순서 제안

1. **기반 확장**: 7-bit PieceType, 128-bit PieceSet, 다중 문자 piece token/FEN, PieceId·per-piece state, hash/undo journal의 설계를 먼저 확정한다.
2. **정적 기물 전체**: Betza로 표현 가능한 기본 geometry를 모두 등록하고, 각 기물의 identity를 분리한다. 현재 20 profile만 유지하는 것이 아니라 75종을 동시에 표현할 수 있게 한다.
3. **상태 의존 행마**: movement profile, lock, per-ply limit, aura/board predicate를 추가한다.
4. **특수 path 및 포획**: path candidate, target eligibility, conversion/capture substitution, multi-capture/sweep를 추가한다.
5. **별도 Action 및 turn controller**: pull/swap/merchant/spell/teleport/direction choice, same-player extra action을 구현한다.
6. **이벤트·Chance search**: 정확한 event ordering, timers, Chance support/probability, neutral Monster scheduling을 구현한다.
7. **다중 칸 기물**: occupancy/footprint/HP/core link를 통합한다. 이 구조가 안정되기 전에는 Big Rook/Big Bishop/Colossus 계열을 억지로 단일 square로 근사하지 않는다.
8. **평가·AI 검증**: 우선 classical evaluation으로 기능을 검증한 뒤, material calibration 및 필요한 경우 NNUE 재학습을 한다.
9. **V19 parity**: midgame injected positions에서 legal actions, post-action state, status durations, event order, capture/transform/expiry, terminal results를 비교한다. 시작 FEN과 기본 이동만으로 완료 판정을 내리지 않는다.

## 7. 구현 가능성 최종 판정

| 기능군 | 구현 가능성 | 난도 | 비고 |
|---|---|---|---|
| 정적 leaper/rider/hopper | 높음 | 낮음 | Betza 설정 중심 |
| 상태 의존 행마 | 높음 | 중간~높음 | per-piece state와 runtime profile lookup |
| 꺾임/반사/portal/sweep path | 높음 | 높음 | custom path generator 필요 |
| 조건부 포획/전향/반격 | 높음 | 높음 | target policy와 capture effect 분리 |
| 추가 행동/자원/extra turn | 높음 | 높음 | Action abstraction과 turn control |
| timer/event/Chance | 가능 | 매우 높음 | event scheduler + chance-aware search |
| neutral Monster | 가능 | 높음 | 환경 actor로 별도 처리 가능 |
| multi-cell/HP/body links | 가능 | 매우 높음 | board occupancy architecture 변경 |
| 왕 역할/terminal semantics | 높음 | 높음 | per-piece royal role로 확장 |
| AI 강도/NNUE | 기능 구현과 별개 | 높음 | 새 feature/재학습 필요 |

이 분석에서 Fairy-Stockfish로 구현이 원천적으로 불가능하다고 판정한 V19 기물은 없다. 다만 다중 칸 기물과 확률/추가 행동을 포함한 전체 이식은 현재 Fairy-Stockfish의 단순 variant configuration을 넘는 엔진 fork 수준의 개발이며, 탐색기 일부는 사실상 재설계해야 한다. 특히 Dark Wizard는 기준 V19 Native 경로에서 이동 기하가 확정되지 않아 먼저 원본 동작 추적이 필요하다.

## 8. 참조 소스

### Augment Chess V19

- `src/engine-v19-source.js`: `parrotBaseMoves`, `EDITOR_PIECE_TYPES`
- `ai/openspiel/native_cpp/augment_chess_v19_native_pieces.cc`: `GeometricallyLegal` 및 특수 move 적용/전이 경로
- 전체 기물별 V19 동작의 세부 문장은 함께 배포하는 `docs/piece_compatibility_ko.md`를 참조한다.

### Fairy-Stockfish (pinned upstream)

- [`src/variants.ini`](https://github.com/fairy-stockfish/Fairy-Stockfish/blob/4779441312a5ddfbee5e340ce46a6b95d23cd421/src/variants.ini)
- [`src/types.h`](https://github.com/fairy-stockfish/Fairy-Stockfish/blob/4779441312a5ddfbee5e340ce46a6b95d23cd421/src/types.h)
- [`src/piece.h`](https://github.com/fairy-stockfish/Fairy-Stockfish/blob/4779441312a5ddfbee5e340ce46a6b95d23cd421/src/piece.h)
- [`src/piece.cpp`](https://github.com/fairy-stockfish/Fairy-Stockfish/blob/4779441312a5ddfbee5e340ce46a6b95d23cd421/src/piece.cpp)
- [`src/variant.h`](https://github.com/fairy-stockfish/Fairy-Stockfish/blob/4779441312a5ddfbee5e340ce46a6b95d23cd421/src/variant.h)
- [`src/parser.cpp`](https://github.com/fairy-stockfish/Fairy-Stockfish/blob/4779441312a5ddfbee5e340ce46a6b95d23cd421/src/parser.cpp)
- [`src/movegen.cpp`](https://github.com/fairy-stockfish/Fairy-Stockfish/blob/4779441312a5ddfbee5e340ce46a6b95d23cd421/src/movegen.cpp)
- [`src/position.h`](https://github.com/fairy-stockfish/Fairy-Stockfish/blob/4779441312a5ddfbee5e340ce46a6b95d23cd421/src/position.h)
- [`src/position.cpp`](https://github.com/fairy-stockfish/Fairy-Stockfish/blob/4779441312a5ddfbee5e340ce46a6b95d23cd421/src/position.cpp)
- [`src/search.cpp`](https://github.com/fairy-stockfish/Fairy-Stockfish/blob/4779441312a5ddfbee5e340ce46a6b95d23cd421/src/search.cpp)
- [`src/variant.cpp`](https://github.com/fairy-stockfish/Fairy-Stockfish/blob/4779441312a5ddfbee5e340ce46a6b95d23cd421/src/variant.cpp)