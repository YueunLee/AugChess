# 구현 현황 — G0–G5c 부분 포팅

| 단계 | 범위 | 상태 |
|---|---|---|
| G0 | 75종 identity, PieceType/PieceSet 확장, named FEN | 구현·회귀 통과 |
| G1 | 75종 기본 이동 프로필 | 구현·회귀 통과 |
| G2 | 일부 상태 의존 이동·기억·Aura | 부분 구현·회귀 통과 |
| G3 | 일부 특수 경로·공격 판정 | 부분 구현·회귀 통과 |
| G4 | Thief 이동 이력·강제 후속 이동·same-player search | 구현·회귀 통과 |
| G5a | 단일 칸 Grappler pull | 부분 구현·전용 10개 회귀 통과 |
| G5b | Log 방향 지정 및 자동 굴림 | 부분 구현·전용 10개 회귀 통과 |
| G5c | Merchant 매수·골드·전향/Royal terminal | 부분 구현·전용 15개 회귀 통과 |
| G5d–G9 | Dragon swap, Wizard spells, general Action, capture effects, Chance/events, neutral/royal, multi-cell/HP, terminal/search/eval | 미구현 |

## G5a — Grappler

Grappler 자신은 제자리에 남고, 정렬된 적 단일 칸 기물을 인접 빈 칸으로 끌어온다. Pull은 일반 포획과 구분되는 UCI suffix `g`를 사용한다. Pull 뒤 양쪽 기물에 bound 상태를 저장하고, 해당 진영이 다른 이동을 하면 그 진영의 bound 상태를 해제한다. FEN 확장 상태, hash, make/undo, perft, alpha-beta 탐색 및 check-evasion 경로에 연결했다.

지원 제한: 8×8 단일 칸 기물, 기본 Queen 경로, 구현된 target-protection predicate만 지원한다. 다중 칸/HP 기물, ghost, frozen/poison/slime, Trickster의 Grappler profile, 전체 V19 target eligibility 및 카드 상호작용은 미지원이다.

## G5b — Log

Log는 인접 칸 선택으로 방향을 지정하지만 제자리에 남는다. 방향 지정 action은 `l` suffix로 구별되고, 턴을 소비한다. FEN marker `ld@<square>=<direction>:<countdown>`과 hash state를 저장하며, 소유자 action 완료 후 자동 굴림·포획·정지 처리를 수행한다. 자동 굴림의 이동/포획은 child StateInfo undo journal에 기록한다. 자세한 규칙 및 제한은 `docs/g5_log_slice_ko.md`에 있다.

King 포획 terminal, high-ground/collapsed terrain, multi-cell capture, capture-triggered event, 원본 PieceId 순서와의 exact parity는 구현하지 않았다.

## G5c — Merchant

Merchant는 stationary `m` action으로 적 단일 칸 기물을 매수한다. 기본 가격은 V19 encyclopedia combat value의 최소 2골드이며 Royal은 20골드, Missionary는 현재 기본 규칙의 예외로 3골드다. 일반 매수는 대상 색상을 바꾸고 Merchant는 제자리에 남는다. Royal 대상은 제거하고 구매자 승리 상태를 기록한다. 골드 상태는 Merchant별로 FEN marker `mg@<square>=<gold>`와 hash에 저장하고, Merchant 소유자의 턴 시작마다 +1골드를 지급한다. 자세한 가격표, 자원 상태, 제한은 `docs/g5_merchant_slice_ko.md`에 있다.

지원 제한: 단일 칸 기물만 처리한다. Colossus 구매/linked core, armistice/quantum/submerged/frozen/shield 등 카드·상태 기반 예외, Three Card Buffs에 따른 Missionary 가격, Merchant-remake의 주기적 수입, metadata-only Royal attributes 및 전체 Action/event API는 미구현이다. 따라서 전체 V19 Merchant parity가 아니다.

## 검증 현황

- `test_v19_catalogue.py`: 48 PASS, 0 FAIL (G0–G4, Release)
- `test_g5_grappler.py`: 10 PASS, 0 FAIL (G5a, Release/Debug 전용)
- `test_g5_log.py`: 10 PASS, 0 FAIL (G5b, Release/Debug 전용)
- `test_g5_merchant.py`: 15 PASS, 0 FAIL (G5c, Release/Debug 전용)
- GCC 14.2.0, Linux x86-64, `optimize=no`, NNUE embedding disabled

Release 회귀는 동일한 최종 바이너리에서 스위트별 독립 실행으로 확인했다. Debug에서는 G5a, G5b, G5c 전용 스위트를 각각 독립 실행해 통과했다. 기존 G0–G4 전체 Debug 스위트에서는 이전 체크포인트와 동일하게 Standard Bearer `pseudo_legal` assertion이 재현될 수 있어, 전체 Debug suite 통과를 주장하지 않는다. 테스트들을 한 번에 잇는 장시간 orchestration은 이 실행 환경에서 시간 제한에 걸린 사례가 있으므로, clean aggregate bootstrap exit code 역시 주장하지 않는다.

48+10+10+15 PASS는 해당 회귀 집합의 결과이며 전체 V19 parity, self-play 강도 또는 최적화 성능 검증이 아니다.

## 다음 AI 학습 범위

- 이동 전용 기물 분류: M1 12종, M2 2종, M3 7종. 표준 6종을 포함한 첫 M1 모델은 총 18 piece types다.
- Don Quixote와 Campfire는 각각 턴 시작 무작위 이동 및 인접 보호 Aura 때문에 M1에서 제외했다.
- Checker는 마지막 랭크에서 Checker King으로 승격한다.
- NNUE codec 확장 스크립트는 generator와 trainer 양쪽의 packed-SFEN type index를 가변 폭으로 바꾼다. Python codec 및 그룹 분류 검사는 통과했고, 패치 스크립트의 source-anchor 정합성은 pinned upstream 파일에서 확인했다. upstream C++ compile, 실제 데이터 생성·학습 및 엔진 inference 검증은 아직 수행하지 않았다.
- 현재 pinned NNUE generator의 64-type capacity는 M1–M3 최대 27종에는 충분하다. 81종 전체를 한 variant에 등록하려면 generator의 PieceType/PieceSet 64→128 확장이 별도 필요하다.
