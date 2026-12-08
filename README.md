# Augment Chess V19 × Fairy-Stockfish

Fairy-Stockfish를 기반으로 Augment Chess V19의 75개 변형 기물을 독립 identity로 등록하고, 현재 구현된 기본 이동 및 일부 상태 의존·특수 경로 규칙을 연결한 프로젝트입니다.

현재 구현 범위는 G0–G4이며 전체 V19 포트는 아닙니다. 카드 행동, Chance, 자동 이벤트, 다중 칸 기물, 일반 특수 포획 및 완전한 terminal semantics는 미구현입니다.

## GitHub clone 및 빌드

```bash
git clone https://github.com/YueunLee/AugChess.git
cd AugChess
bash bootstrap.sh
```

Bootstrap은 Git submodule을 초기화하고, `release/g0_g4_payload.tar.xz.b64`의 SHA-256을 확인한 뒤 압축 payload를 복원합니다. 복원된 patch를 고정 Fairy-Stockfish upstream에 적용하고 GCC 빌드 및 회귀 테스트를 실행합니다. Linux 또는 WSL2 환경을 대상으로 합니다.

## 구현 범위

- G0: 75개 piece identity, 7-bit PieceType, 2×64-bit PieceSet, named FEN
- G1: 75개 기본 Betza 이동 프로필
- G2: Berserker, Clockwork, Princess, Windmill, Parrot, Medium, Standard Bearer Aura, Herald, Trickster, Royal Knight 일부 상태 규칙
- G3: Protestant, Prime Minister, Hook/Brutus, Cardinal, Cannon, Pegasus 특수 경로
- G4: Thief 이동 이력, 강제 same-piece continuation 및 same-player search

세부 사항과 미완료 목록은 `docs/implementation_status_ko.md`와 `docs/full_piece_porting_plan_ko.md`를 참조하십시오.

## 검증

새 작업 디렉터리에서 payload 복원, SHA-256 검사, clean upstream patch 적용, GCC 14.2.0 빌드 및 전체 회귀 테스트를 `bootstrap.sh`로 실행했습니다. 결과는 **48 PASS, 0 FAIL, bootstrap exit code 0**입니다. 이 환경에서는 GitHub host DNS 조회가 실패해 실제 네트워크 `git clone` 동작 자체는 실행하지 못했습니다. 이 검증은 clone 이후 작업 경로를 재현한 것이며 실제 GitHub clone 검증과 구분해야 합니다.

48개 PASS는 현재 회귀 테스트 집합의 통과이며, 전체 V19 parity나 플레이 강도 검증이 아닙니다.

## Upstream 및 라이선스

Upstream commit: `4779441312a5ddfbee5e340ce46a6b95d23cd421`. Fairy-Stockfish는 GPL-3.0이며 원본 라이선스 파일과 저작권 고지를 보존해야 합니다.
