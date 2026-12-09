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

## 학습 시작 position과 validation split

각 EPD position에는 백과 흑 양쪽 모두 표준 6종과 M1 12종을 하나씩 둔다. 즉, 각 색에 18개, 총 36개 기물이 있고 18개 piece type이 양쪽에서 모두 등장한다.

`variants/augmentchess_m1_nnue.ini`의 기본 `startFen`은 다음 배치다.

    rnbqkcha/pezmusg1/ftl5/8/8/FTL5/PEZMUSG1/RNBQKCHA w - - 0 1

`data/m1_train.epd`에는 이 기본 배치와 좌우 반사 배치, 그리고 양쪽 side-to-move가 들어 있다. 네 줄이지만 대칭을 정규화하면 **하나의 canonical layout family**다. Fairy-Stockfish opening-book reader는 EPD line들을 shuffle해 self-play 게임의 시작 position으로 사용한다.

`data/m1_validation.epd`는 기물 배치를 바꾼 **별도의 하나의 layout family**다. 이 파일은 primary validation이 아니라 unseen-layout OOD robustness test 용도다.

고정된 기본 M1 시작 배치가 제품 실행 목표라면 train과 primary validation은 같은 `data/m1_train.epd`를 사용하되, 서로 다른 dataset seed tag로 독립 self-play 게임을 생성해야 한다. 같은 시작 EPD를 사용한다는 사실 자체는 leakage가 아니다. 같은 게임 또는 같은 게임의 position이 split을 가로질러서는 안 된다. 독립 seed로 생성한 게임을 split하면 실제 배치에서의 일반화 성능을 평가할 수 있다.

다른 layout family는 checkpoint 선택에 사용하는 validation에 섞지 않는다. `data/m1_validation.epd`는 별도 OOD test로 남겨 결과를 따로 기록한다. `scripts/run_m1_retrain_pipeline.sh`는 `VALIDATION_BOOK`을 기본적으로 `TRAIN_BOOK`과 동일하게 설정하고, 다른 book을 primary validation으로 지정하면 중단한다. OOD book은 `OOD_TEST_BOOK`으로 별도 전달한다.

여러 M1 초기 배치에 일반화하는 것이 실제 제품 목표라면 현재 EPD 두 개만으로는 부족하다. Train에는 다수의 canonical layout family와 독립 seed를 포함하고, same-layout validation, unseen-layout validation, locked test를 각각 별도 구성해야 한다.

## 기존 outcome 모델의 in-domain 재평가

이미 생성된 outcome candidate를 재학습 없이 실제 기본 시작 배치에서 평가하려면 pipeline stamp를 전달한다.

```bash
bash scripts/audit_m1_outcome_in_domain.sh 20261209T120237Z-201447
```

이 감사는 pipeline manifest의 SHA-256을 확인하고, 기존 OOD validation 결과와 packed data를 보존한 뒤, 같은 deployment layout family에서 새로운 seed로 독립 게임을 생성한다. 기본값은 train 100,000 records와 validation 100,000 records이며, 기존 run의 search depth, generator thread 수, frozen bootstrap NNUE를 그대로 사용한다. Bootstrap과 outcome candidate의 checkpoint/serialized network를 같은 in-domain 데이터에 평가한다. 이전 OOD 결과도 archive에 함께 포함한다.

생성 파일은 `m1_outcome_in_domain_audit_20261209T120237Z-201447.tar.gz`이며, 이 작업은 학습·checkpoint 선택·모델 승격을 수행하지 않는다. 검증 결과가 constant-mean baseline보다 나은지, frozen bootstrap보다 개선되는지를 확인한 다음 별도 대국 평가 여부를 결정한다.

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

Generator는 CPU에서 \`augmentchess-m1\` Variant의 실제 게임을 진행하며 position을 저장한다. 첫 결과 기반 round부터 기존 18-type M1 NNUE를 \`Use NNUE=true\`와 \`EvalFile=training_data/m1/augmentchess-m1.nnue\`로 고정하여 수 선택에 사용한다. 하지만 새 training script의 \`LAMBDA=0.0\`에서는 저장된 depth-search \`search_value\`가 loss target으로 사용되지 않는다. 학습 target은 각 M1 게임이 끝난 뒤 해당 게임에서 저장한 모든 position에 부여된 \`game_result\`다. Trainer는 이를 side-to-move 관점의 0=패, 0.5=무, 1=승으로 바꾸어 value NNUE를 학습한다. 기존 NNUE weight도 \`RESUME_FROM_NET\`으로 초기 weight로 불러온다. 따라서 Classical evaluator는 새 결과 run의 target도, rollout policy도 아니다. 이전 \`lambda=1.0\` network는 초기화 및 기존 baseline 비교용으로만 남는다. 자세한 설정, 종료 판정, 반복 학습 명령은 [M1 결과 기반 NNUE 학습](nnue_m1_outcome_training_ko.md)을 따른다.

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

### 5. Full data generation 및 training

Smoke test가 모두 통과한 후 아래를 실행한다.

    M1_DATA_DIR=training_data/m1/outcome_full TRAIN_COUNT=100000000 VAL_COUNT=5000000 DEPTH=8 bash scripts/generate_m1_nnue_data.sh
    M1_DATA_DIR=training_data/m1/outcome_full EPOCHS=5 BATCH_SIZE=8192 LAMBDA=0.0 bash scripts/train_m1_nnue.sh full

기본 full 설정은 train 1억 entries, validation 500만 entries, 2천만 positions/epoch, 5 epochs다. 현재 기본 loss는 `lambda=0.0`이므로 validation `val_loss`는 game-result의 scalar expected-score MSE다. 학습 스크립트는 TensorBoard validation loss가 가장 낮은 epoch checkpoint를 자동 선택해 serialize한다. 데이터 생성 시간은 CPU 수와 search depth에 좌우된다. GPU 메모리 부족 시 BATCH_SIZE를 낮춘다. 각 round는 `M1_DATA_DIR`을 별도로 지정하여 datasets/checkpoints/NNUE를 분리 보존할 수 있다.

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
