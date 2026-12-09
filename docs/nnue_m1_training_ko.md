# M1 18종 NNUE 학습 파이프라인

> 데이터 감사부터 실전 대국 강도 평가, 오류 원인 분석 및 다음 학습 계획까지의 전체 운영 기준은 [M1 NNUE 학습·검증·개선 전체 운영 계획](nnue_m1_training_lifecycle_ko.md)을 따른다.

## 목표와 범위

> **학습 목표 업데이트:** 기존 baseline run은 `lambda=1.0`의 Classical search-score distillation이었다. 이제 M1 경기 결과 기반 학습을 별도 실험으로 추가하고, 새 training script 기본값은 `LAMBDA=0.0`이다. 첫 outcome bootstrap 후 학습된 M1 NNUE를 게임 생성기의 평가기로 사용해 self-play를 반복한다. 자세한 절차와 명령은 [M1 결과 기반 NNUE 학습](nnue_m1_outcome_training_ko.md)을 따른다.


이 pipeline은 표준 체스 6종과 M1 기물 12종을 합친 총 18 piece types만 학습한다.

- M1: Chancellor, Archbishop, Eagle, Amazon, Camel, Grasshopper, Man, Knightmaster, Alfil, Bat, Lobster, Squire
- Don Quixote, Campfire, M2/M3 및 기타 기물은 제외한다.
- 실제 게임 보드는 8×8이다.
- 고유 King을 사용하는 HalfKAv2 feature dimension은 64 × 64 × (2 × 18 − 1) = 143,360이다.
- packed-SFEN은 가변 폭 piece code를 사용하며, 이 Variant의 DATA_SIZE는 512 bit다.
- 학습 데이터 생성은 CPU, PyTorch NNUE 학습은 사용자 CUDA GPU에서 수행한다.
- 추론 엔진은 largeboards=yes로 빌드하지만, Variant의 실제 보드 크기는 8×8로 유지한다.

## 규칙 및 type-index 동기화

Generator와 AugChess inference engine은 모두 variants/augmentchess_m1_nnue.ini를 그대로 로드한다. 다만 `trainer_config`는 variant-nnue-tools에만 추가된 명령이며 일반 inference engine의 UCI 명령은 아니다. 따라서 trainer schema(`variant.h`, `variant.py`)는 generator에서 한 번 생성하고, runtime 쪽에 같은 명령을 호출해 byte 비교하지 않는다.

대신 setup은 generator가 만든 schema의 18 types / 36 pieces / 512 bits를 검사하고, 두 pinned source의 `PieceType` enum 및 `PIECE_TYPE_BITS`가 동일한지 정규화 비교한다. 이후 runtime이 같은 INI를 정상적으로 읽는지 확인하고, 모든 train/validation 시작 position에서 generator와 runtime의 `perft 2` 결과를 비교한다. 이는 type-index ordering과 M1 이동 규칙의 두 가지 독립 조건을 확인한다.

M1은 정적 이동 profile 집합이므로, NNUE-tools 쪽에 V19 전체 G0–G4 상태/Action 시스템을 복제하지 않는다. Fairy-Stockfish의 built-in piece types와 custom Betza slots를 사용해 M1 이동만 동일하게 표현한다. 이 설정 파일을 두 엔진에서 공유하는 것이 규칙 일치의 기준이다.

M1 INI의 `pieceToCharTable = -`는 UCI 전용 pipeline에서 사용하지 않는 XBoard 기물 테이블을 비활성화한다. 이 필드는 XBoard의 `setup` 설명용이며, FEN/UCI 기물 문자를 해석하는 `pieceToChar` 매핑과는 별개다. 따라서 이 설정은 M1 기물의 FEN 파싱이나 UCI 학습/추론에 영향을 주지 않으며, 상속된 Chess 전용 테이블로 인해 발생하던 `Missing piece type` 경고도 없앤다. XBoard 프로토콜 지원은 이 M1 Variant의 범위에 포함하지 않는다.

| M1 기물 | Fairy-Stockfish type | 기호 및 profile |
|---|---|---|
| Chancellor | built-in Chancellor | c, RN |
| Archbishop | built-in Archbishop | h, BN |
| Eagle | customPiece1 | e, AD |
| Amazon | built-in Amazon | z, QN |
| Camel | customPiece2 | m, L (3,1 leaper) |
| Grasshopper | customPiece3 | g, gRgB |
| Man | built-in Commoner | u, K-step; non-royal |
| Knightmaster | built-in Fers | f, F |
| Alfil | built-in Alfil | a, A |
| Bat | customPiece4 | t, W2 |
| Lobster | customPiece5 | l, fWfsF |
| Squire | customPiece6 | s, Pawn profile; pawnTypes에 포함 |

Squire는 단순히 조용한 이동과 포획 geometry만 Pawn과 같게 만들지 않는다. pawnTypes, promotionPawnTypes, enPassantTypes, nMoveRuleTypes에 p와 s를 함께 넣어 Pawn 계열 전이를 적용한다. Squire는 초기 position에서 Pawn과 같은 rank에 배치한다.

NNUE trainer config는 generator의 trainer_config 명령으로 생성한다. setup script는 다음 매크로를 정확히 확인하고 하나라도 다르면 중단한다.

    #define FILES 8
    #define RANKS 8
    #define PIECE_TYPES 18
    #define PIECE_COUNT 36
    #define POCKETS false
    #define KING_SQUARES 64
    #define HAS_KING 1
    #define DATA_SIZE 512

이 Variant의 non-king type 순서는 Fairy-Stockfish의 PieceType ordering에 따라 Pawn, Knight, Bishop, Rook, Queen, Fers, Alfil, Archbishop, Chancellor, Amazon, Commoner, customPiece1–6 순서이며, unique King은 마지막이다. trainer schema는 generator가 생성하고, runtime 호환성은 두 소스의 `PieceType` enum 일치 검사와 runtime `check` / `perft 2` 검사로 확인한다.

## 학습 시작 position과 diverse layout books

각 시작 position에는 백과 흑 양쪽 모두 표준 체스 6종과 M1 12종을 하나씩 둔다. 각 색에 18개, 총 36개 기물이 존재한다. Pawn(`p`)과 Squire(`s`)는 각 진영의 홈 pawn rank에 배치해 첫 이동 2칸, en-passant 및 promotion semantics를 유지한다.

`variants/augmentchess_m1_nnue.ini`의 `startFen`은 엔진의 기본 position이다.

    rnbqkcha/pezmusg1/ftl5/8/8/FTL5/PEZMUSG1/RNBQKCHA w - - 0 1

하지만 **full training은 이 단일 FEN 또는 기존의 4-line EPD fixture를 학습 데이터로 사용하지 않는다.** `scripts/run_m1_retrain_diverse.sh`가 실행 때마다 seeded permutation으로 새로운 opening book을 생성한다.

기본 구성은 다음과 같다.

| Split | Canonical layout families | EPD lines | 용도 |
|---|---:|---:|---|
| Train | 256 | 1,024 | Bootstrap 및 outcome training |
| In-domain validation | 동일한 256 | 1,024 | 다른 seed로 생성한 독립 게임, checkpoint 선택 |
| OOD validation | 64개의 완전히 다른 layout | 256 | 학습 종료 후 robustness 평가 |

각 canonical layout은 기본 배치/좌우 반사와 White-to-move/Black-to-move의 네 EPD line으로 표현한다. 각 family 안에서 네 line은 동일한 piece arrangement를 공유하므로 네 개의 독립 layout으로 세지 않는다.

Layout 생성기는 King을 항상 back rank에 고정하되 file을 무작위로 선택한다. 나머지 15개 non-pawn piece types 중 7개는 back rank의 남은 칸, 5개는 pawn rank, 3개는 그 앞 rank에 무작위 배치한다. Pawn과 Squire는 pawn rank의 서로 다른 두 file에 두고, 나머지 한 칸은 비운다. 양쪽 진영은 색상 대칭으로 구성하며, 각 색에서 King이 back rank에 있고 18개 type이 정확히 한 번 나타나는지 검사한다.

무작위로 만들었다는 이유만으로 position을 곧바로 사용하지 않는다. 각 candidate에 대해 generator와 runtime 두 엔진에서 네 FEN 모두를 검사한다. 양쪽 side-to-move에서 모두 King이 check 상태가 아니고 `perft 1`에서 합법수가 존재하는 candidate만 채택한다. generator와 runtime 간 legality 결과가 다르면 즉시 중단한다. 충분한 수의 유효 layout을 생성하지 못해도 training은 시작하지 않는다.

Train과 in-domain validation은 같은 256-family book을 사용하지만 서로 다른 `DATASET_SEED_TAG`로 독립 게임을 만든다. 따라서 layout pool의 분포는 일치하고, 같은 게임이나 같은 position을 공유하지 않는다. OOD book은 64개의 unseen family로 별도 생성하며, checkpoint 선택에는 사용하지 않는다.

기존 `data/m1_train.epd`와 `data/m1_validation.epd`는 각각 한 family만 갖는 초기 smoke/compatibility fixture로 보존한다. 새 full retraining pipeline은 최소 64 train families와 32 OOD families를 요구하므로 이 fixture를 그대로 사용하면 preflight에서 중단된다.

## Diverse M1 retraining 및 검증 실행

전체 작업은 다음 한 명령으로 수행한다.

```bash
git pull --ff-only origin main
bash scripts/run_m1_retrain_diverse.sh
```

기본값은 train/in-domain validation 256 families, OOD 64 families, bootstrap 1,000,000/100,000 records, outcome 1,000,000/100,000 records, OOD 100,000/100,000 records, depth 6, batch size 2,048, 5 epochs다. Layout generation seed는 pipeline stamp에서 재현 가능하게 파생되며 layout book manifest에 기록된다. 필요하면 LAYOUT_SEED 환경변수로 고정할 수 있다.

파이프라인은 다음을 순서대로 수행한다.

1. 기존 generator/runtime revision 및 M1 Variant를 확인한다.
2. 두 엔진에서 legal position 검사를 통과한 train/OOD layout book을 생성한다.
3. Diverse train book으로 Classical-search bootstrap을 처음부터 학습한다.
4. 같은 frozen bootstrap NNUE로 독립 seed의 in-domain outcome train/validation 게임을 생성한다.
5. `lambda=0.0`으로 outcome-only fine-tuning을 수행한다.
6. Bootstrap과 outcome candidate를 in-domain validation에 평가한다.
7. 학습에 사용하지 않은 64개 layout family로 OOD 데이터를 생성하고 두 모델을 평가한다.
8. EPD books, manifests, packed data, generator/training logs, TensorBoard metrics를 하나의 진단 archive로 묶는다. Checkpoint와 `.nnue`는 archive에서 제외한다.

기본 생성 layout 수와 seed를 바꾸는 예시는 다음과 같다.

```bash
TRAIN_LAYOUTS=192 OOD_LAYOUTS=48 LAYOUT_SEED=20261210 \
  bash scripts/run_m1_retrain_diverse.sh
```

완료 후 생성되는 `m1_retrain_<stamp>-diagnostics.tar.gz`를 전달하면 in-domain 및 OOD 성능, label/calibration, layout별 분포와 학습 곡선을 함께 분석할 수 있다. 모델 승격은 in-domain result MSE가 frozen bootstrap과 constant-mean baseline을 모두 이기고, OOD 결과 및 matched-color engine match까지 검토한 뒤에만 결정한다.

## Linux / Docker 환경에서 실행

SSH로 접속한 원격 Docker 컨테이너에서 실행하는 경우에는 **컨테이너 내부의 저장소 루트**에서 아래 명령을 실행한다. 호스트 PC나 WSL2의 경로를 혼용하지 않는다.

### 1. Engine, generator, trainer 준비

저장소를 받은 뒤 다음을 실행한다.

    git clone https://github.com/YueunLee/AugChess.git
    cd AugChess
    bash scripts/setup_m1_nnue.sh

Clang 17을 명시적으로 사용하려면 다음과 같이 실행한다. 기본값은 GCC를 우선 탐색하고, 없으면 Clang을 탐색한다.

    CXX=clang++-17 bash scripts/setup_m1_nnue.sh

이 스크립트는 다음 fixed upstream revisions를 사용한다.

- variant-nnue-tools: f638781c68c532180a791aa61f384721e9f00d19
- variant-nnue-pytorch: bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6

수행 작업:

1. M1 membership/FEN Python tests
2. 두 upstream checkout의 pinned revision 확인
3. generator packed-SFEN writer와 trainer decoder에 공통 type-code patch 적용
4. CPU training-data generator C++ build
5. M1 Variant로 trainer variant.h / variant.py 생성
6. 8×8 / 18 types / 36 pieces / 512 bits schema assertion
7. trainer C++ DataLoader build
8. pinned Fairy-Stockfish submodule을 초기화하고 M1 전용 inference engine을 largeboards=yes로 빌드
9. generator/runtime의 `PieceType` enum 및 `PIECE_TYPE_BITS` 일치 검사
10. generator와 inference engine 각각에서 같은 M1 Variant INI 검사
11. train/validation 시작 position 각각에서 양쪽 엔진의 `go perft 2` 루트 move/count 비교

이번과 같이 generator, DataLoader, inference engine 빌드까지 끝났지만 마지막 runtime 검증에서 중단된 경우에는 전체 setup을 다시 실행할 필요가 없다. 최신 main을 pull한 뒤 기존 바이너리로 다음을 실행한다.

    git pull --ff-only origin main
    bash scripts/verify_m1_runtime.sh
    M1_DATA_DIR=training_data/m1/smoke bash scripts/train_m1_nnue.sh smoke

`verify_m1_runtime.sh`는 재컴파일하지 않고 pinned revision, PieceType enum ordering, M1 Variant 로딩 및 8개 train/validation position의 perft parity만 검사한다. 이미 생성된 train/validation .bin은 `pieceToCharTable` 수정의 영향을 받지 않으므로 다시 만들 필요가 없다.

선택한 컴파일러 정보는 `build/m1-compiler.txt`에 기록된다. GPU 준비 스크립트는 Python package freeze, GPU/driver, CUDA availability를 각각 `build/m1-python-freeze.txt`, `build/m1-gpu-environment.txt`, `build/m1-cuda-check.txt`에 남긴다. 데이터 생성 후에는 사용한 repository revisions와 train/validation 파일 SHA-256이 `training_data/m1/manifest.txt` 및 `dataset.sha256`에 저장된다.

GitHub Actions를 사용하지 않는다. 모든 build는 사용자의 local CPU/WSL2 환경에서 실행한다.

### 2. GPU Python 환경

    bash scripts/setup_m1_nnue_python.sh

기본 upstream requirements는 CUDA 11.8 PyTorch/CuPy wheel을 설치한다. Python 3.9 이상을 사용하고, CUDA 12.8 wheel 구성이 맞는 환경에서는 다음처럼 변경할 수 있다.

    NNUE_REQUIREMENTS=requirements-CUDA128.txt bash scripts/setup_m1_nnue_python.sh

설치 마지막에 torch.cuda.is_available()과 GPU 이름을 확인한다. CUDA가 인식되지 않으면 학습을 시작하지 말고 NVIDIA driver/PyTorch wheel 조합부터 해결한다.

### 3. Small smoke dataset 생성

먼저 작은 파일로 generator와 packed format을 확인한다.

    M1_DATA_DIR=training_data/m1/smoke TRAIN_COUNT=20000 VAL_COUNT=5000 DEPTH=4 bash scripts/generate_m1_nnue_data.sh

이 단계는 legacy EPD fixture를 사용해 generator와 packed-data format만 확인하는 smoke용이다. 정식 diverse-layout 학습에서는 먼저 무작위 초기화 bootstrap을 Classical search-score로 학습하고, 그 bootstrap NNUE를 고정해 여러 M1 layout에서 self-play 데이터를 생성한다. Outcome 학습의 LAMBDA=0.0에서는 저장된 depth-search search_value가 loss target으로 쓰이지 않고, 각 게임의 최종 game_result만 side-to-move 관점의 0=패, 0.5=무, 1=승으로 변환되어 학습된다. 정식 절차는 위의 Diverse M1 retraining 및 검증 실행 및 M1 결과 기반 NNUE 학습 문서를 따른다.

train/validation .bin 파일이 생성되면 `train_m1_nnue.sh`가 두 파일에서 각각 64개 batch를 읽도록 patched trainer C++ DataLoader preflight를 수행한다. 여기서 packed-SFEN의 18종 type index가 실제 trainer decoder를 거쳐 tensor로 변환되고, batch shape와 유한값 및 side-to-move encoding을 확인한다. 고정한 upstream revision에서는 `validate_training_data` 명령 자체가 제거되어 있으므로 사용하지 않는다.

### 4. GPU smoke training, serialization, engine load

    bash scripts/train_m1_nnue.sh smoke

이 스크립트는 다음을 연속 검증한다.

- 사용자 GPU가 PyTorch trainer에서 사용되는지
- train/validation 각 .bin의 첫 64개 record가 patched C++ DataLoader에서 정상 decode되는지
- 학습 본체가 epoch-size에 맞는 train/validation batches를 계속 읽는지
- checkpoint 생성
- checkpoint를 .nnue로 serialize
- .nnue → .pt → .nnue round-trip byte equality
- largeboards=yes AugChess engine에서 18-type network load
- 실제 M1 Variant의 8×8 position에서 search 및 bestmove 출력

### 5. Full diverse-layout training 및 검증

Smoke test가 모두 통과하면 개별 generate_m1_nnue_data.sh / train_m1_nnue.sh full 명령을 조합해 정식 모델을 학습하지 않는다. 그 방식은 현재 legacy EPD book 하나에 의존할 수 있어 다중 layout coverage와 분리된 OOD 평가가 보장되지 않는다.

정식 full run은 저장소 루트에서 다음 한 명령으로 수행한다.

    git pull --ff-only origin main
    bash scripts/run_m1_retrain_diverse.sh

기본값은 Train/in-domain validation 256 canonical layout families, 완전히 분리된 OOD 64 families, bootstrap train/validation 1,000,000/100,000 records, outcome train/validation 1,000,000/100,000 records, OOD train/validation 100,000/100,000 records, search depth 6, batch size 2,048, 5 epochs다. 이 pipeline은 layout book 생성, 두 엔진의 시작 position 합법성/이동 parity 검사, clean bootstrap 학습, outcome-only 재학습, in-domain/OOD 평가, 진단 archive 생성을 모두 수행한다. LAMBDA=0.0 모델은 validation의 scalar expected-score MSE가 frozen bootstrap과 constant-mean baseline을 모두 개선해야만 다음 engine match 평가 대상으로 고려한다.

## 왜 DATA_SIZE=512인가?

18개 total piece types 중 unique King은 packed board stream에서 King square header로 별도 저장된다. 따라서 board-stream에서 encode하는 non-king types는 17개다. 기존 5-bit code는 16개 type까지이므로 17개를 구별하려면 code 폭을 6 bit로 늘려야 한다. 여기서 6 bit는 occupied/empty marker 1 bit와 type index 5 bit를 포함하며 color bit는 별도다.

이 시작 position은 36개 piece를 갖는다. generator의 packed-size estimate는 8×8 board squares, 36-piece 상한, 18 types에 대한 two-color hand counts 및 고정 header를 반영한다. patched estimator에서 계산한 510 bit가 512-bit DATA_SIZE 안에 들어간다. 실제 generator의 trainer_config가 DATA_SIZE=512를 출력하지 않으면 setup script가 실패하도록 해 두었다. 경고를 피하려고 무조건 largedata=yes로 바꾸지 않는다.

## 초기 material values

M1-specific pieceValueMg/Eg는 Classical evaluator가 사용되는 fallback 및 비교 baseline의 초기값이다. 첫 결과 기반 round의 합법적인 M1 position에서는 기존 M1 NNUE를 move-selection에 사용하며, 이 material value는 loss target이 아니다. \`LAMBDA=0.0\`에서 supervised target은 오직 게임 결과다. 이 수치가 V19의 확정 전략 가치이거나 학습된 값이라는 뜻은 아니며, Classical baseline과 향후 fallback 평가에만 영향을 준다.

## 현재 이 실행 환경에서 검증하지 못한 항목

이 실행 환경에서 github.com DNS 조회가 실패해 upstream repositories를 clone할 수 없었고, local C++ build나 사용자 CUDA GPU에 접근할 수 없었다. 따라서 지금 시점에 C++ build, 실제 .bin 생성, GPU smoke, .nnue runtime load가 이미 성공했다고 주장하지 않는다. 이번 task에서는 그 모든 단계를 사용자의 local environment에서 재현하도록 config, scripts, assertions 및 runbook을 GitHub에 추가했다. setup/smoke 실행 log를 보존하면 실패 단계별로 원인을 좁힐 수 있다.

이 pipeline은 M1 movement-only Variant에 한정된다. M2/M3, Don Quixote, Campfire 및 기타 54종의 별도 능력은 포함하지 않는다. Loss 감소만으로 playing strength 향상을 판단하지 말고, 학습 후 별도 self-play 또는 engine match로 평가해야 한다.

## 적용 범위 및 네트워크 호환성 경계

이 18-type network는 **이 문서의 `augmentchess-m1` Variant에만 호환**된다. NNUE의 feature index는 현재 Variant의 PieceSet과 dense `pieceIndex` 순서로 결정되므로, 전체 75개 V19 기물을 동시에 등록한 Variant 또는 다른 PieceSet/기물 순서에서 그대로 로드할 수 없다.

따라서 학습·추론 모두 같은 `variants/augmentchess_m1_nnue.ini`를 로드하고 `UCI_Variant=augmentchess-m1`을 선택해야 한다. 이것은 “전체 V19 75종 게임용 네트워크”가 아니라, 표준 6종 + M1 12종만 선택한 staged M1 ruleset용 네트워크다. 이후 M2/M3를 추가하면 해당 Variant의 piece types, trainer schema와 network를 다시 생성하고 재학습해야 한다. 전체 75종을 동시에 지원하려는 별도 계획은 기존 64-type upstream limits와 feature dimension 문제를 해결해야 하므로 이 task 범위에 포함되지 않는다.
