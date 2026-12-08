# Augment Chess V19 × Fairy-Stockfish

Fairy-Stockfish를 확장해 Augment Chess V19의 **변형 기물 75종을 독립 identity로 등록**하고, 현재 확인 가능한 기본 이동 및 일부 상태 의존·특수 경로 규칙을 구현한 프로젝트입니다.

현재 엔진 구현 범위는 G0–G4입니다. 이는 전체 V19 게임 규칙 포트가 아닙니다. 미구현된 특수 행동, 카드, Chance, 자동 이벤트, 다중 칸 기물 및 완전한 V19 terminal semantics는 구현 상태 문서에 구분했습니다.

## 현재 구현 범위

- **G0 — 75종 identity / PieceType / FEN:** 7-bit PieceType, 128 타입 공간, 2×64-bit PieceSet, 이름 기반 FEN token
- **G1 — 정적 이동 프로필:** 75개 기물의 기본 Betza 프로필 및 합법 수 생성
- **G2 — 상태 의존 이동/기억 일부:** Berserker, Clockwork, Princess, Windmill, Parrot, Medium, Standard Bearer Aura, Herald unlock, Trickster 프로필, Royal Knight 효과
- **G3 — 특수 경로 일부:** Protestant, Prime Minister, Hook/Brutus, Cardinal, Cannon, Pegasus
- **G4 — Thief:** 이동 이력, 포획 경로 조건, 강제 same-piece continuation, same-player search

자세한 내용은 `docs/implementation_status_ko.md`, 엔진 변경은 `docs/g0_g4_engine_changes_ko.md`, 75종별 분석은 `docs/full_piece_porting_plan_ko.md`를 확인하십시오.

## GitHub에서 설치

```bash
git clone https://github.com/YueunLee/AugChess.git
cd AugChess
git submodule update --init --recursive
bash bootstrap.sh
```

`bootstrap.sh`는 `release/`에 저장된 버전 고정 payload를 복원하고, 고정된 Fairy-Stockfish submodule에 G0–G4 패치를 적용한 뒤 엔진을 빌드하고 회귀 테스트를 실행합니다. Linux 또는 WSL2 환경을 대상으로 합니다.

## 전체 소스 ZIP

전체 소스 ZIP에는 수정된 Fairy-Stockfish source snapshot과 Linux x86-64 실행 파일이 포함됩니다. 압축 해제 후 `bash tools/build_and_test.sh`로 다시 빌드하고 테스트할 수 있습니다.

## 빌드 설정 및 제한

기본 빌드는 GCC, x86-64, `optimize=no`입니다. 이는 재현 및 기능 회귀 검증용이며 성능 benchmark용 Release 최적화 설정이 아닙니다. `OPTIMIZE=yes JOBS=4 bash tools/build_and_test.sh`로 최적화 빌드를 요청할 수 있습니다.

- 새 named-piece identity에는 학습된 NNUE feature가 없으므로 classical evaluation을 사용합니다.
- Chance node, non-move action, 자동 이벤트, 전체 특수 포획, neutral actor, multi-cell/HP, 전체 terminal semantics는 아직 구현되지 않았습니다.
- 48개 PASS 항목은 현재 회귀 테스트 집합의 통과를 뜻하며, 전체 V19 parity나 플레이 강도 검증이 아닙니다.

## FEN / UCI 예시

```text
4k3/8/8/8/3{BerolinaPawn}4/8/8/4K3 w - - 0 1
```

```text
uci
setoption name VariantPath value /absolute/path/to/variants/augmentchess_v19.ini
setoption name UCI_Variant value augmentchess-v19
isready
position fen 4k3/8/8/8/3{BerolinaPawn}4/8/8/4K3 w - - 0 1
go depth 8
```

표준 FEN 문자가 아닌 중괄호 named token은 이 fork의 확장 문법입니다. 임의의 Fairy-Stockfish GUI가 이 문법을 지원한다고 가정하면 안 됩니다.

## 라이선스

Fairy-Stockfish upstream은 GPL-3.0입니다. `engine/Copying.txt`를 보존하고 수정 소스 재배포 시 GPL 의무를 준수하십시오.
