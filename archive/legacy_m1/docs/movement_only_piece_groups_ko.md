# V19 변형 기물 75종 — 이동 전용 구현 분류

표준 체스 6종을 제외한 75종을 실제 V19 능력까지 고려해 상호 배타적으로 분류했다. 기준은 “행마 모양이 단순한가”가 아니라 “고유 상태·이벤트·Aura·특수 포획·Action 없이 이동 규칙만 구현해도 실제 기물 동작을 정확히 표현할 수 있는가”이다.

| 그룹 | 수 | 정의 |
|---|---:|---|
| M1 | 12 | 정적 Betza/기본 이동만 구현하면 되는 기물 |
| M2 | 2 | 특수 목적지 생성 또는 Pawn 고유 전이가 필요한 기물 |
| M3 | 7 | 특수 경로·점프 포획 generator가 필요한 기물 |
| 기타 | 54 | 고유 능력·상태·Action·Chance·Royal·대형 구조 때문에 초기 이동 전용 집합에서 제외 |
| 합계 | 75 | 중복·누락 없음 |

## M1 — 정적 행마만 필요한 12종

| 기물 | 행마 |
|---|---|
| Chancellor | Rook + Knight |
| Archbishop | Bishop + Knight |
| Eagle | Alfil + Dabbaba |
| Amazon | Queen + Knight |
| Camel | (3,1)/(1,3) 도약 |
| Grasshopper | Queen 방향 첫 hurdle 뒤의 다음 칸으로 착지 |
| Man | King-step. King/Royal 역할은 부여하지 않음 |
| Knightmaster | 대각선 한 칸(Fers) |
| Alfil | 대각선 (2,2) 도약 |
| Bat | 상하좌우 1~2칸, 중간 점유를 통과하지 않음 |
| Lobster | 진영 기준 전진 직선 또는 좌우 대각선 한 칸 |
| Squire | 일반 Pawn과 같은 이동·포획. 별도 identity 유지 |

Grasshopper는 Fairy-Stockfish의 일반 Betza hopper/grasshopper 지원을 사용할 수 있는 정적 경로 규칙으로 분류했다. 실제 이식에서는 hurdle 및 착지 칸 점유 조건을 테스트해야 한다.

M1 12종에 표준 체스 6종을 더하면 첫 학습 variant는 총 18 piece types이다.

## M2 — 별도 목적지/ Pawn 전이가 필요한 2종

| 기물 | 행마 | 별도 처리 |
|---|---|---|
| Berolina Pawn | 전진 대각선 이동, 정면 포획 | 첫 이동 2칸, 앙파상, 승격을 일반 Pawn과 다른 방향 규칙에 맞춰 처리 |
| Pegasus | 모든 빈 칸으로 조용히 이동, Knight offset의 적만 포획 | Quiet destination과 Capture destination 분리 |

카드로 부여되는 추가 효과 등은 M2 이동 전용 구현에 포함하지 않는다.

## M3 — 특수 경로/점프 포획 7종

| 기물 | 행마 | 필요한 generator |
|---|---|---|
| Protestant | 대각선 최대 3칸, 점유 칸 통과 및 Portal 경로 | 경로상의 점유 및 Portal 전이 |
| Prime Minister | King-step 또는 빈 중간 칸을 거치는 방향 전환 | 2구간 bent-path |
| Cardinal | 대각선 이동 중 보드 경계/Wall에서 반사 | 반사점과 진행 방향 추적 |
| Cannon | 직교 경로에서 Screen을 조건으로 이동·포획 | Screen 통과·개수·대상 분리 |
| Hook | 직교 경로에서 한 번 90도 꺾임 | 꺾임 위치 및 경로 조건 |
| Checker | 전진 대각선 이동 및 적을 뛰어넘는 점프 포획 | 중간 적과 착지 칸을 묶는 jump-capture |
| Checker King | 네 방향 대각선 이동 및 점프 포획 | Checker jump generator를 네 방향으로 확장 |

### Checker → Checker King 승격

사용자가 확정한 규칙: Checker가 진영의 마지막 랭크에 도달하면 Pawn promotion과 같이 Checker King으로 승격한다. 백은 8번째 랭크, 흑은 1번째 랭크가 승격 랭크다. 승격 후 즉시 네 방향 대각선 이동·점프 포획 규칙을 사용하고, 승격 선택지는 Checker King 하나다.

강제 포획, 연속 점프, 승격 후 남은 점프를 이어가는지 등의 추가 체커 규칙은 이 설명만으로 추정하지 않고 V19 원본 동작을 확인해 적용한다. 승격은 PieceType, FEN, hash, make/undo, move generation, perft/search까지 검증한다.

## 기타 — 초기 이동 전용 집합에서 제외하는 54종

### A. 상태·기억·Aura·턴 경계·자동 효과 (24)

| 기물 | 제외 이유 |
|---|---|
| Wanderer | 같은 ply 내 행동 횟수 제한 |
| Don Quixote | 소유자 턴 시작 시 무작위 Knight 이동, 아군 포획 불가 |
| Medium | 마지막 포획 기물의 이동 프로필 기억·복사 |
| Beacon | 활성화 및 지속 효과 |
| Herald | 상태에 따른 중간 기물 통과 |
| Fanatic | Retreat 상태에 따른 후방 이동 |
| Royal Knight | 상태에 따른 King-step 추가 |
| Standard Bearer | Pawn Aura 및 조건부 측면 이동·포획 |
| Windmill | 인스턴스별 Bishop/Rook 모드 전환 |
| Baby Bear | owner-turn timer 후 Bear로 변환 |
| Bear | 포획 시도자 반격 및 charge |
| VIP | 상태/카드 조건 및 Royal role |
| Magic Girl | Surge 등 상태에 따른 능력 변화 |
| Berserker | 아군 수에 따른 이동 프로필 변화 |
| Slime | 이동 후 생성 및 다른 기물 이동 제한 |
| Siren | 인접 노출 누적 후 전향 |
| Trickster | 저장된 이동 프로필 선택·변경 |
| Hedgehog | 반격 charge 및 상태 변화 |
| Princess | Fers/Queen 모드 전환 |
| Clockwork | 주변 점유 상태에 따른 이동 제한 |
| Parrot | 마지막 아군 이동 기물의 프로필 복사 |
| Paladin | 적 Paladin Aura의 경로·착지 제한 |
| Octopus | 턴 종료 시 submerged 전환 |
| Campfire | Quiet-only Rook 이동 외에 상하좌우 인접 보호 Aura |

Don Quixote의 Knight 행마만 보고 M1에 넣으면 잘못이다. 소유자 턴 시작 이벤트와 무작위 이동, 아군 대상 제외가 필요하다. Campfire도 Quiet-only Rook 이동 외에 상하좌우 인접 칸/기물에 보호를 부여하므로 M1이 아니다.

### B. 별도 Action·특수 포획·Royal·Chance·중립 행위자 (25)

Offering, Crown, Grappler, Revolving Door, Killer, Transmission Tower, Barrier, Missionary, Log, Merchant, Dragon, Jester, Assassin, Reaper, Guard, Recruiter, Scarecrow, Wizard, Dark Wizard, Idol, Siege Ram, Undead, Monster, Thief, Brutus.

주요 원인은 지연 이벤트/Chance, 정지·보호 객체, pull/swap/전향/구매/주문, 대상 종류별 포획, 추가 행동, 중립 자동 행동, 경로 sweep 등이다.

### C. 대형 기물·다중 칸·HP·연결 body (5)

Big Rook, Core, Colossus, Omega Chesstron, Big Bishop.

이들은 다중 칸 footprint, HP, 연결 body/core 또는 대형 경로가 필요하므로 단일 칸 기물 기반의 이동 전용 학습 집합에서 제외한다.

## 점진적 학습 단계

1. M1 12종 + 표준 6종 = 18종 모델
2. M2 2종을 추가 = 20종 모델
3. M3 7종을 추가 = 27종 모델
4. 이후 나머지 54종을 기능별로 추가

기계 판독 가능한 membership은 data_movement_groups.json에 저장했고, 테스트가 75종의 중복·누락 및 12/2/7/54 개수를 확인한다.
