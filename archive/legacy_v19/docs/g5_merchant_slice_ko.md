# G5c — Merchant 매수 행동

## 규칙 요약

Merchant는 자기 차례에 적 기물 하나를 지정해 매수한다. UCI action은 일반 이동과 구분하기 위해 `m` suffix를 사용한다. 예를 들어 `a4e4m`은 a4의 Merchant가 e4의 적 기물을 매수한다는 뜻이다. Merchant는 원래 칸에 남고, 매수 대상도 같은 칸에 남은 채 소유 색상만 바뀐다. 매수는 한 턴을 소비한다.

매수 대상이 Royal이면 대상 기물을 제거하고 매수한 플레이어의 승리 상태로 전환한다. 현재 코드가 Royal로 인식하는 종류는 King, RoyalKnight, DarkWizard, ShotgunKing, Vip, Merchant, TimeTraveler, VampireLord 및 `V19_REGENCY_HEIR` 플래그가 붙은 기물이다.

## 비용과 골드

비용은 Fairy-Stockfish의 탐색 평가 가중치에서 계산하지 않고 V19의 고정 `ENCYCLOPEDIA_PIECE_VALUES` 표로 계산한다.

- 일반 기물: `max(2, V19 encyclopedia combat value)`
- Royal 대상: 20골드
- Coffin: 1골드 예외 (현재 75 identity INI에는 해당 기물이 등록되어 있지 않음)
- Missionary: 기본 규칙 기준 3골드
- Crown과 Core처럼 백과사전 전투 가치가 0인 대상: 최소 비용에 따라 2골드

Merchant별 골드는 개별 Merchant 인스턴스에 귀속된다. `mg@<square>=<gold>`로 FEN에 저장하며, 골드가 0이면 marker를 생략한다. Merchant 소유자의 턴이 시작될 때마다 그 진영의 각 Merchant에게 1골드를 지급한다. 최초 FEN의 첫 번째 차례 시작 시에는 소급 지급하지 않는다. 자원은 hash key에도 포함된다.

## 구현 세부

- 매수 행동은 `V19_MERCHANT_PURCHASE` MoveType 및 UCI suffix `m`으로 표현한다.
- 일반 매수는 대상 PieceType 및 인스턴스 ID를 보존하며 색상만 변경한다.
- Royal 매수는 대상을 제거하고 `mw=w` 또는 `mw=b` terminal FEN marker로 승자를 저장한다.
- gold, target color/identity, terminal winner, material/pawn hash 및 FEN 상태는 make/undo 경로에 반영한다.
- Merchant 행동도 턴 완료로 처리하므로 active Log countdown을 감소시키고, 해당 Merchant 소유자의 준비된 Log가 있다면 자동 굴림을 해소한다. 이 교차 효과 역시 undo journal로 되돌린다.
- Merchant 수는 QUIETS, NON_EVASIONS, QUIET_CHECKS, EVASIONS generation에 연결했다. 매수로 체크를 해소하거나 체크를 주는 경우를 별도 판정한다.

## 검증

`tests/augmentchess/test_g5_merchant.py`는 15개 통합 검사 그룹을 포함한다. 구분된 구매 행동 생성, Knight 소유권 전환 및 실제 가격 3, FEN/hash round-trip, 골드 부족, Pawn 최소 비용, Crown/Core 최소 비용, Missionary 예외 3, 보호 대상 거부, 체크 회피 매수, Royal 구매와 terminal winner, 턴 시작 수입, Merchant action과 Log countdown 교차 효과, 교차 효과 undo, perft make/undo 및 alpha-beta search를 검사한다.

GCC 14.2.0 Release와 G5c 전용 Debug 빌드에서 15개 그룹이 통과했다. G0–G4 48개, G5a 10개, G5b 10개 기존 Release 회귀도 G5c 통합 뒤 다시 통과했다.

## 제한 및 V19와의 차이

이것은 전체 Merchant 규칙이나 공통 Action API가 아니라 단일 칸 기물에 대한 부분 포팅이다.

- Colossus 구매 및 linked Colossus core 전환은 지원하지 않고 Colossus 대상을 막는다.
- Armistice, quantum lock, submerged/frozen/shield, Three Card Buffs 등 카드/상태 기반의 보호·가격 규칙은 통합되어 있지 않다. Missionary 3골드 예외를 기본값으로 고정했다.
- Merchant-remake의 3/4턴 주기 수입 정책은 미구현이며, 소유자 턴 시작 시 +1골드 규칙만 지원한다.
- `crownRoyal` 및 `editorRoyal` 같은 metadata-only Royal 속성은 아직 엔진 piece flag로 일반화되지 않았다. 현재 지원하는 Royal 판정은 위의 명시된 identity와 Regency Heir flag에 한정된다.
- 여러 칸/HP 기물, 외부 자원 거래, 카드 이벤트, Chance, full terminal/search semantics는 이 단계 범위 밖이다.

따라서 15개 PASS는 명시한 구현 범위의 회귀 통과이며, V19 전체 Merchant parity의 증명이 아니다.
