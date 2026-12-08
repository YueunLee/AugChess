# G0–G4 빌드 및 회귀 검증 기록

검증일: 2026-12-08

## Upstream / patch 기준

- Fairy-Stockfish upstream commit: `4779441312a5ddfbee5e340ce46a6b95d23cd421`
- Aggregate patch: `patches/augmentchess_v19_g0_g4.patch.gz`
- Patch는 upstream Git tree의 수정 대상 16개 파일에 대해 base blob ID가 일치하는지 비교했습니다.
- Clean checkout에 patch 적용 후 빌드 및 테스트를 수행했습니다.
- 전체 소스 ZIP의 patched source에서도 GCC 빌드 후 동일 테스트를 별도 실행했습니다.

## 컴파일 환경

| 항목 | 값 |
|---|---|
| OS / Architecture | Linux x86_64 |
| GCC | 14.2.0 |
| Clang installed | 17.0.0 (이번 최종 검증에는 사용하지 않음) |
| Optimization | `optimize=no` |
| NNUE embedding | disabled; named-piece variant는 classical evaluation |
| Link | GNU linker, pthread |

## 테스트 결과

최신 패키지 실행 파일 및 clean patch 적용 checkout에서 **48 PASS 출력 항목, 0 FAIL**을 확인했습니다.

검사 범위에는 75 identity × 2 colors, 150 named-FEN round trips, 75 기본 이동 프로필, G2 상태 의존 이동·기억·Aura, G3 특수 경로 및 attack detection, G4 Thief 이동 이력·강제 후속 이동·FEN persistence·search smoke test, perft/hash/undo가 포함됩니다.

테스트 스크립트의 48개 PASS 출력은 현재 회귀 항목의 통과이지, 전체 V19 게임 규칙의 완전한 parity 증명은 아닙니다.

## 제한

- `optimize=no`는 기능 검증용이며 성능 benchmark가 아닙니다.
- 신규 named identity용 NNUE 학습은 이루어지지 않았습니다.
- Self-play, Elo, search strength, full-game V19 parity는 검증하지 않았습니다.
- Chance, 비이동 action, 자동 이벤트, 중립 행위자, multi-cell/HP 및 전체 terminal semantics는 미구현입니다.
