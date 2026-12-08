# G0–G4 빌드 및 회귀 검증 기록

검증일: 2026-12-08

## Upstream / patch 기준

- Fairy-Stockfish upstream commit: `4779441312a5ddfbee5e340ce46a6b95d23cd421`
- Aggregate patch: `patches/augmentchess_v19_g0_g4.patch.gz`
- Patch는 upstream Git tree의 수정 대상 16개 파일에 대해 base blob ID가 일치하는지 비교했습니다.
- Clean source checkout에 patch 적용 후 빌드 및 테스트를 수행했습니다.

## Bootstrap payload 무결성

- 전달 파일: `release/g0_g4_payload.tar.xz.b64`
- Base64 파일 SHA-256: `e28d32336871c5dd3628ab0e8e5d25998493ba74c6467d9c8a615c4e7a65af9b`
- 복원된 XZ payload SHA-256: `ca4fdaac76311ac01251176a6aed04a6c4d2c044f1401dd920479186801cefeb`
- XZ integrity 검사: PASS
- 압축 해제 파일: patch, variant, regression test, build/run scripts, version metadata

새 작업 디렉터리에 clean Fairy-Stockfish source archive를 배치하고 `bootstrap.sh`의 clone 이후 경로를 재현했습니다. Payload SHA 검증, 복원, patch 적용, GCC 빌드 및 전체 회귀 테스트가 모두 완료됐으며 **bootstrap exit code 0**이었습니다.

이 환경에서는 GitHub host DNS 조회가 실패해 실제 `git clone https://github.com/YueunLee/AugChess.git` 네트워크 동작 자체는 실행하지 못했습니다. 따라서 원격 저장소에서 직접 clone하는 마지막 네트워크 단계는 별도 환경에서 확인해야 합니다. clean source checkout + 동일 submodule source + 실제 bootstrap script의 복원/적용/빌드 경로는 재현했습니다.

## 컴파일 환경

| 항목 | 값 |
|---|---|
| OS / Architecture | Linux x86_64 |
| GCC | 14.2.0 |
| Optimization | `optimize=no` |
| NNUE embedding | disabled; named-piece variant는 classical evaluation |
| Link | GNU linker, pthread |

## 테스트 결과

Bootstrap이 호출한 `tests/augmentchess/test_v19_catalogue.py`에서 **48 PASS, 0 FAIL**을 확인했습니다.

검사 범위에는 75 identity × 2 colors, 150 named-FEN round trips, 75 기본 이동 프로필, G2 상태 의존 이동·기억·Aura, G3 특수 경로 및 attack detection, G4 Thief 이동 이력·강제 후속 이동·FEN persistence·depth-one search, perft/hash/undo가 포함됩니다.

이 48개 PASS는 현재 회귀 항목의 통과이지, 전체 V19 게임 규칙의 완전한 parity 증명은 아닙니다.

## 제한

- `optimize=no`는 기능 검증용이며 성능 benchmark가 아닙니다.
- 신규 named identity용 NNUE 학습은 이루어지지 않았습니다.
- Self-play, Elo, search strength, full-game V19 parity는 검증하지 않았습니다.
- Chance, 비이동 action, 자동 이벤트, 중립 행위자, multi-cell/HP 및 전체 terminal semantics는 미구현입니다.
