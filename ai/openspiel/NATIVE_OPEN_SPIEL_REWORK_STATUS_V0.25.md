# AugmentChess Native OpenSpiel — 현재 구현 정리 (v0.25)

기준일: 2026-11-25 16:56 KST  
기준 소스: v0.24 프로젝트에 이번 재작업 중 실제 반영한 변경

## 1. 카드 범위 및 Handler 숫자의 정확한 의미

고정 Catalog에는 281개 카드가 있고, 그중 enabled는 272개입니다. 기존 AI 제외 6개(`pawn-storm`, `hypocrisy`, `emergency-evacuation`, `cleanup`, `portal-gun`, `premove`)를 뺀 AI 대상은 266개입니다. 이 266개는 `ACTIVE` 171개와 `PASSIVE` 95개로 구성됩니다.

현재 C++ Registry에는 171개 ACTIVE 카드가 모두 등록되어 있으며, Catalog의 대상 ACTIVE ID와 Registry ID가 정확히 일치합니다. 따라서 171은 전체 카드 구현 수가 아니라 ACTIVE 카드 action handler 수입니다. PASSIVE 95개는 별도의 `ON_ACQUIRE` 상태 및 이동·포획·턴 경계 규칙 경로로 처리합니다.

Handler 171개 등록은 각 효과의 완전 구현을 뜻하지 않습니다. 이 문서의 완료/미완료 판정은 아래 실제 검사 범위에 한정합니다.

## 2. 이번 재작업에서 반영한 공통 엔진 변경

- PASSIVE `APPLIED` 상태를 ACTIVE action handler 조회와 분리해 import할 수 있도록 상태 경계를 확장했습니다.
- V19의 공통 카드 획득 마커, 전역·색상별·기물별 효과, 지속 시간 및 이동 이력 메타데이터를 Native 상태 검증과 정보 상태 생성 경로에 연결했습니다.
- 변환 기물의 base type과 effective movement type을 구분하고, Pawn-derived 변형의 이동·halfmove/en-passant 조건을 분리했습니다.
- 대형 기물의 footprint 및 동시 core/설치물 상태를 이동·포획 판정에 연결했습니다. Big Rook/Bishop, Summon Colossus 및 설치물 상호작용의 일부를 보완했습니다.
- 포획·턴 경계 lifecycle에서 `necromancy-pool`, `coolGuyCapturedLast`, `siren-exposure`, 이동 횟수 및 예약 효과를 보존·갱신하도록 보완했습니다.
- Replay를 위한 마지막 이동 스냅샷을 생성하고, identity·보드·메타데이터 일관성 검사 후 복원하도록 연결했습니다.
- Native 생성 ID와 V19 opaque ID 형식을 분리해 공통 효과 ID 검증을 보완했습니다.

## 3. 현재 실제 검증 결과

| 항목 | 결과 | 해석 |
|---|---:|---|
| ACTIVE Registry | 171/171 | 대상 ACTIVE ID 누락 없음. 기능 동등성 검증과 별개 |
| PASSIVE 초기 이동 오라클 | 95/95 PASS | V19 paired fixture의 초기 합법 수 및 이후 상태 비교 통과 |
| PASSIVE 4-ply 기준 시퀀스 | 95/95 PASS | 카드당 하나의 4수 시퀀스에서 매 수 후 FEN·종료/턴·합법 수·정보 문자열·Tensor 일치 |
| C++ 개발 빌드 | PASS | C++20, `-O0` shared library |
| OpenSpiel 등록/초기 상태 | PASS | game 등록, 초기 합법 수 20개 |
| Observation/Information Tensor | 36,309 / 36,309 | 실제 OpenSpiel 런타임에서 조회한 크기 |
| Lifecycle import/clone 테스트 | PASS | 상태 import·clone 및 잘못된 timer binding 거부 |
| 변형 기물 targeted suite | PASS | 15개 결과 행 |
| Amazon targeted suite | PASS | 6개 테스트 |
| Basic Training targeted suite | PASS | 6개 테스트 |
| Card Actions targeted suite | PASS | 10개 테스트 |
| Grouped Piece targeted suite | PASS | 4개 테스트 |
| Knight Transform targeted suite | PASS | 4개 테스트 |
| Large Effects targeted suite | PASS | 10개 테스트 항목 |
| Replay 원본 상태 import→실행 | PASS | V19 생성 스냅샷을 Native에서 복원, FEN 일치 |
| Replay Native 이력 생성→실행 | PASS | Native가 이동 이력을 만든 뒤 Replay 실행, V19 FEN 일치 |

**최종 소스 재검사:** 마지막 C++ 소스를 다시 빌드한 뒤 95개 모두의 4-ply 비교를 재실행했고 95/95 PASS가 유지됐습니다.

**PASSIVE 검증의 범위 제한:** 4-ply는 카드별 하나의 결정적 기준 수열입니다. 95개 카드의 모든 전용 트리거·타이머 만료·포획·변환·자동 이동·특수 승리 조건을 모두 강제로 발생시키는 전수 시나리오가 아닙니다. 해당 비교 묶음에서 chance node는 발생하지 않았습니다.

**ACTIVE 표본 검사:** 총 60/171개 카드에 대해 원본 action oracle을 생성해 Native와 비교했습니다. 결과는 49 PASS, 6 CHANCE_PENDING, 2 SOURCE_NOT_OK, 2 DIFF, 1 NO_NATIVE_ACTION입니다.

- Chance 미해결: `dice`, `eagle`, `evasion`, `fanatical-ritual`, `football`, `freeze`
- Oracle 선행 조건 미충족: `canceling`, `judgment`
- 샘플 불일치: `chess-344200`, `chess-960`
- 샘플 보드에서 Native action 없음: `exile` (다른 Exile fixture는 PASS)
- 아직 표본 검사하지 않은 ACTIVE 카드: 111개

여기서 ACTIVE PASS는 해당 샘플의 선택 action과 기록된 결과 FEN이 일치했다는 의미입니다. 모든 가능한 보드·효과 조합에서 V19 동등성을 보증하지 않습니다. CHANCE_PENDING은 chance node 존재만 확인했고 확률 결과를 끝까지 재생해 비교한 결과가 아닙니다.

## 4. 아직 미완성인 항목 — 이번 snapshot에서 그대로 보존

1. ACTIVE 171개 전체의 V19 동작 동등성은 미검증입니다. 현재 oracle 표본은 60개뿐입니다.
2. 여섯 ACTIVE chance 경로의 모든 outcome/후속 상태 비교가 끝나지 않았습니다.
3. `chess-344200`, `chess-960`의 sampled DIFF를 해결하지 않았습니다.
4. `canceling`, `judgment`의 유효한 원본 선행 조건을 갖춘 oracle fixture가 필요합니다. `exile`의 상태 의존 샘플도 추가 확인이 필요합니다.
5. PASSIVE 95개는 기준 4-ply 수열을 통과했지만, 각 효과의 모든 특수 조건을 검증한 것은 아닙니다.
6. 최적화 Release 빌드, 전체 JavaScript 회귀 테스트, 전체 게임 시나리오 테스트, Deep CFR 학습은 완료하지 않았습니다.

기존 Task 22~30 보고서의 카드별 제한 사항도 여전히 유효합니다. Handler 등록을 이유로 그 제한을 닫거나 완료 처리하지 않았습니다.

## 5. AI 정책

- AI 제외 6개 카드는 계속 AI pool/acquisition/action path에서 제외합니다.
- Death Squad는 허용 상태를 유지합니다.
- Draft selection은 제외 상태를 유지합니다.

## 6. 재현 및 산출물

- `native_cpp/augment_chess_v19_native_pieces.cc`: 이번 재작업의 Native 핵심 소스
- `native_cpp/validation_evidence_v0.25/`: PASSIVE/ACTIVE oracle, Replay oracle, 요약 audit와 관련 fixture
- `NATIVE_PORT_TASKS.json`: 이전 0.24 task history와 이번 rework snapshot을 함께 보존
- `NATIVE_OPEN_SPIEL_PORT_STATUS.md`: 현재 상태 요약

현재 Native targeted suite는 위 표의 범위에서 통과했습니다. 이전 실행 로그 중 Tensor 크기 불일치 및 unsupported context로 실패했던 로그는 이후 코드·테스트 갱신 전의 오래된 기록이며, 최신 targeted suite 결과로 사용하지 않습니다.

개발 런타임은 CPython 3.13.5 / OpenSpiel 2.0.2를 사용했습니다. 공유 라이브러리 바이너리는 해당 환경 경로에 링크되므로 배포 ZIP에서는 제외하고, `native_cpp/build_native_large_effects_dev.sh`로 사용자의 OpenSpiel 환경에서 다시 빌드하도록 합니다.
