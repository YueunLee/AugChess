# 표준 체스 Fairy-Stockfish NNUE Baseline

## 목적

M1 변형 기물 실험과 독립적으로, 표준 체스만 사용하는 Fairy-Stockfish NNUE 학습이 정상적으로 작동하는지 확인한다. 이 단계는 M1 결과를 설명하기 위한 대조군이다. 표준 체스 baseline이 통과하기 전에는 M1 outcome-only 성능을 추가로 튜닝하지 않는다.

## Upstream 절차와 일치시키는 항목

이 실험은 Fairy-Stockfish가 제공하는 다음 두 upstream 프로젝트를 사용한다.

- 데이터 생성: https://github.com/fairy-stockfish/variant-nnue-tools
- PyTorch trainer: https://github.com/fairy-stockfish/variant-nnue-pytorch

설계는 upstream의 NNUE training-data generation 및 NNUE training 문서를 따른다.

- Training data generation: https://github.com/fairy-stockfish/variant-nnue-pytorch/wiki/Training-data-generation
- NNUE training: https://github.com/fairy-stockfish/variant-nnue-pytorch/wiki/NNUE-training
- Upstream CPU end-to-end smoke test: https://github.com/fairy-stockfish/variant-nnue-pytorch/blob/master/scripts/cpu_smoke_test.sh

두 upstream 저장소는 기존 M1 실험과 같은 고정 commit으로 별도 checkout한다.

- variant-nnue-tools: f638781c68c532180a791aa61f384721e9f00d19
- variant-nnue-pytorch: bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6

기존 M1 디렉터리와 충돌하지 않도록 다음 경로를 사용한다.

- build/orthodox-nnue-tools
- build/orthodox-nnue-pytorch
- training_data/orthodox/baseline_<stamp>

Python/CUDA 라이브러리는 이미 설치된 M1 virtualenv를 재사용할 수 있다. 다만 trainer source checkout과 variant.h, variant.py, C++ DataLoader는 표준 체스용 별도 디렉터리에서 새로 만든다. 따라서 M1의 18-type schema는 변경되지 않는다.

## 표준 체스 schema

generator의 trainer_config chess 명령으로 schema를 생성하고 다음 계약을 검사한다.

~~~text
FILES = 8
RANKS = 8
PIECE_TYPES = 6
PIECE_COUNT = 32
POCKETS = false
KING_SQUARES = 64
HAS_KING = 1
DATA_SIZE = 512
~~~

M1의 18-type 설정, custom piece definitions, packed-SFEN codec patch, 무작위 M1 layout book은 사용하지 않는다. Variant는 Fairy-Stockfish 기본 chess다.

## 데이터 생성

양쪽 데이터셋 모두 표준 초기 배치에서 시작하는 표준 체스 self-play position이다. Train과 validation은 generator의 별도 seed로 생성한다. 포지션 다양성은 Fairy-Stockfish upstream 예제와 같이 MultiPV 후보 선택 및 초기 ply의 무작위 수 선택으로 확보한다.

~~~text
UCI_Variant = chess
Use NNUE = false
depth = 4
random_multi_pv = 4
random_multi_pv_diff = 100
random_move_count = 8
random_move_max_ply = 20
write_min_ply = 5
eval_limit = 10000
data_format = bin
~~~

데이터 생성 중에는 Classical evaluator가 수를 선택하고 search score를 기록한다. 이 단계에서는 이전 NNUE를 사용하지 않는다. Train과 validation에는 서로 다른 seed를 사용하므로 별도의 생성 trajectory를 갖는다.

Upstream 가이드는 일반적으로 양호한 성능을 위해 최소 100M positions, depth 4–5를 권장한다. 따라서 정식 baseline 기본값은 다음과 같다.

| 항목 | 기본값 |
|---|---:|
| Train | 100,000,000 positions |
| Validation | 5,000,000 positions |
| Search depth | 4 |
| MultiPV | 4 |
| Random candidate score window | 100 |
| Random move count | 8 |
| Random move maximum ply | 20 |

100M 미만 설정은 pipeline smoke나 빠른 오류 진단에만 사용한다. 이 크기의 dataset을 만들기 전에 upstream의 작은 CPU smoke test를 수행한다.

## 학습 목표

이번 baseline에서는 outcome-only 학습을 사용하지 않는다.

Pinned trainer의 기본 objective를 명시적으로 사용한다.

~~~text
lambda = 1.0
features = HalfKAv2^
batch_size = 8192
epoch_size = 20,000,000
validation_size = 1,000,000
epochs = 5
random_fen_skipping = 3
~~~

즉, 목적 함수는 Fairy-Stockfish search score에 대한 fitting이다. M1에서 사용했던 lambda=0.0의 최종 게임 결과 fitting과 다르다. 처음부터 학습하며 M1 network를 초기 가중치로 사용하지 않는다.

Trainer의 5 epochs는 epoch당 20M positions로, 총 100M training positions를 처리하도록 설정했다. Validation loss는 checkpoint 선택에 사용한다.

## Setup 및 실행

저장소 루트에서 컨테이너 내부에서 다음을 실행한다.

~~~bash
git pull --ff-only origin main
bash scripts/setup_orthodox_nnue.sh
bash scripts/run_orthodox_nnue_baseline.sh
~~~

Setup은 다음을 수행한다.

1. Fairy-Stockfish NNUE tools와 trainer를 각각 별도 디렉터리에 고정 commit으로 checkout.
2. 표준 chess variant generator를 빌드.
3. trainer_config chess로 trainer schema 생성.
4. 6 piece types / 32 pieces / 8×8 / 512-bit schema assertion.
5. 해당 schema로 C++ DataLoader를 별도 빌드.
6. Python/CUDA 환경과 고정 revision을 manifest에 기록.

Run script는 다음을 수행한다.

1. CUDA가 실제 사용 가능한지 확인.
2. upstream 제공 cpu_smoke_test.sh로 작은 data generation → CPU training → serialization → engine-load 전체 경로 검사.
3. 독립 seed로 100M train 및 5M validation data 생성.
4. packed file 크기와 SHA-256 기록.
5. 별도 six-type C++ DataLoader로 train/validation 첫 batch를 preflight.
6. lambda=1.0으로 HalfKAv2^ NNUE를 처음부터 학습.
7. TensorBoard validation loss가 가장 낮은 epoch checkpoint 선택.
8. NNUE serialize 및 .nnue → .pt → .nnue byte-identical round-trip 확인.
9. checkpoint와 직렬화된 모델을 search-score target에 평가.
10. Fairy-Stockfish generator/runtime에서 표준 chess position을 검색해 NNUE load와 bestmove 확인.
11. packed data와 대형 model checkpoint를 제외한 진단 archive 생성.

### 정식 규모 실행 명령

~~~bash
git pull --ff-only origin main
bash scripts/setup_orthodox_nnue.sh
bash scripts/run_orthodox_nnue_baseline.sh
~~~

### 빠른 파이프라인 진단

정식 100M 학습 전에 작은 규모로 코드와 환경을 먼저 확인할 때만 다음 설정을 사용한다.

~~~bash
TRAIN_COUNT=1000000 VAL_COUNT=100000 DEPTH=3 \
  bash scripts/run_orthodox_nnue_baseline.sh
~~~

이는 upstream CPU smoke test 이후 실행되는 축소 GPU 학습이다. 이 결과만으로 baseline의 학습 성능이 검증됐다고 판단하지 않는다.

주요 환경변수:

| 변수 | 기본값 | 설명 |
|---|---:|---|
| TRAIN_COUNT | 100M | train position 수 |
| VAL_COUNT | 5M | validation position 수 |
| DEPTH | 4 | generator search depth |
| GENERATOR_THREADS | 8 | CPU data generation threads |
| HASH_MB | 2048 | generator hash size |
| EPOCHS | 5 | training epochs |
| EPOCH_SIZE | 20M | positions per epoch |
| VALIDATION_SIZE | 1M | positions per validation step |
| EVAL_LIMIT | 1M | 별도 checkpoint/serialized target 평가 개수 |
| RUN_UPSTREAM_CPU_SMOKE | 1 | upstream CPU smoke 실행 여부 |
| ORTHODOX_PYTHON | M1 venv Python | CUDA PyTorch 환경 |

각 실행은 timestamp가 포함된 별도 디렉터리를 사용하며 기존 M1 data, checkpoint, network를 덮어쓰지 않는다.

## 결과 해석과 통과 기준

다음 항목을 분리해서 확인한다.

1. Upstream CPU smoke가 data generation, CPU training, serialization, engine loading까지 모두 통과하는가?
2. 정식 GPU 학습이 NaN/Inf 없이 완료되고 validation loss가 유의미하게 감소하는가?
3. Validation objective MSE가 zero-output baseline보다 낮은가?
4. Checkpoint와 serialized NNUE의 평가 결과가 근접하고 serialization round-trip이 byte-identical인가?
5. Fairy-Stockfish가 표준 시작 position에서 NNUE를 실제 활성화하고 depth-8 bestmove를 반환하는가?

이 조건들은 학습 파이프라인과 search-score fitting을 검증한다. 그 자체로 playing strength 향상을 증명하지는 않는다. 최종적인 체스 기력 판단에는 classical evaluator를 상대하는 matched-color engine match가 추가로 필요하다. 이 baseline을 통과한 뒤 같은 방법론을 M1 18-type Variant에 적용한다.

진단 archive orthodox_nnue_<stamp>-diagnostics.tar.gz에는 manifest, generation/training logs, TensorBoard events, metrics, inference log가 포함된다. 용량을 줄이기 위해 packed datasets, checkpoints, .nnue files는 제외한다.

GitHub Actions는 사용하지 않는다. Build, CPU smoke, GPU training은 사용자 Docker/SSH 환경에서 직접 실행한다.

## 실제 실행 결과 — 2026-12-10

실제 Docker/GPU 실행 결과는 다음과 같다.

- Run stamp: `20261210T005244Z-230943`
- AugChess commit: `49cfb8b98eab9cbc1bd9faf371de316cae1ee1e0`
- Train/validation records: 각각 100,000,000 / 5,000,000개 생성 완료
- 실제 파일 크기: 7,200,000,000 / 360,000,000 bytes (72 bytes/record)
- Train/validation SHA-256:
  - train: `c9407a529a03c67a4056150ee372ba67abfdb1de3843b10c9e917d13f715dcbe`
  - validation: `65068cc4a724a2b8d1a672513ae2a06c98b80a00f8d6aa6436795ae469619908`
- Upstream CPU smoke test: PASS
- 6-type C++ DataLoader preflight: train/validation 각각 64 records decode, PASS
- GPU 학습: NVIDIA GeForce RTX 3090, CUDA 활성화, 5 epochs 완료
- 선택 checkpoint: `epoch=4-step=12210.ckpt`
- Serialized network SHA-256: `b7bac4985af791155723f5dcddd3a12c38c020fbe48a45c799b953ac913ee505`
- Serialization round-trip: byte-identical
- Runtime inference: NNUE load 확인 및 depth-8 `bestmove e2e4`, PASS

Target-fit 평가는 각 split에서 1,000,000개 position을 사용했다. 따라서 아래 수치는 100M/5M 전체 레코드의 전수 평가 결과가 아니라 각 데이터셋의 앞부분에서 읽은 1M 표본 결과다.

| 지표 | Train checkpoint | Validation checkpoint | Validation serialized NNUE |
|---|---:|---:|---:|
| Objective MSE | 0.003727 | 0.004194 | 0.004203 |
| Zero-output baseline MSE | 0.067324 | 0.067654 | 0.067654 |
| Baseline 대비 감소 | 94.46% | 93.80% | 93.79% |
| Score MAE | 62.69 cp | 65.34 cp | 65.42 cp |
| Score RMSE | 111.24 cp | 116.06 cp | 116.15 cp |
| Score correlation | 0.9601 | 0.9573 | 0.9573 |

Validation objective MSE는 train보다 약 12.5% 높다. 두 split 모두 zero-output baseline보다 크게 낮으므로 search-score fitting은 성공한 것으로 판정한다. Checkpoint와 serialized NNUE의 validation objective MSE 차이는 약 0.20%로 작다.

**판정 범위:** 표준 chess 6-type schema에 대한 데이터 생성, GPU 학습, search-score target fitting, serialization 및 엔진 inference 경로가 정상 작동함을 확인했다. 이는 playing strength/Elo 향상이나 M1 Variant 성능을 증명하지 않는다. 별도의 matched-color engine match는 아직 수행하지 않았다.

## 다음 단계 — M1 18-type Variant

표준 체스 baseline이 통과했으므로 M1 전용 파이프라인으로 진행한다. 표준 chess network를 M1에 재사용하지 않는다.

현재 저장소의 `variants/augmentchess_m1_nnue.ini`는 표준 6종과 M1 추가 12종(총 18 piece types)의 이동 규칙 및 piece values를 정의한다. M1 data generator는 이 Variant를 로드하고 `Use NNUE=false`로 실행하므로, 첫 teacher는 orthodox chess 전용 평가가 아니라 **M1 18-type Variant를 인식하는 Fairy-Stockfish Classical search**다. 다만 이 handcrafted evaluator의 M1 전략적 평가가 완전하다고 가정하지 않으며, 첫 NNUE의 bootstrap teacher로만 취급한다.

이미 구현된 `scripts/run_m1_retrain_diverse.sh`는 다음 두 학습 단계를 수행한다.

1. **M1 bootstrap:** M1 Classical search로 데이터를 생성하고 `lambda=1.0`으로 18-type NNUE를 무작위 초기화부터 학습한다.
2. **M1 NNUE self-play outcome:** bootstrap M1 NNUE를 고정해 데이터 생성의 move-selection evaluator로 사용하고, 그 게임의 최종 결과를 `lambda=0.0`으로 bootstrap 가중치에 fine-tune한다.

기본 layout pool은 train/in-domain 256 families와 held-out OOD 64 families다. OOD book은 학습 및 checkpoint 선택에 사용하지 않는다. Outcome 모델은 in-domain validation에서 frozen bootstrap과 constant-mean baseline을 모두 이겨야 하며, OOD 결과와 matched-color engine match를 별도로 확인하기 전에는 승격하지 않는다.

실행 명령은 저장소 루트에서 다음과 같다.

~~~bash
git pull --ff-only origin main
bash scripts/run_m1_retrain_diverse.sh
~~~

이 M1 실험은 현재 INI가 정의한 18-type piece-movement variant 범위다. 카드 선택, 동적 효과 등 전체 AugChess 게임 상태를 NNUE가 입력받는다는 뜻은 아니다. 해당 상태가 평가에 영향을 주는 범위까지 확장하려면 별도 feature/state 설계가 필요하다.
