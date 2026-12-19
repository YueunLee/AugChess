# Stage 0 기물 구현 및 NNUE 학습

## 구현 범위

Stage 0은 표준 체스 기물 6종에 아래 10종을 추가한 16종 variant다. 모든 Stage 0 기물은 정적 이동 기하만 사용한다.

| 기물 | FEN/UCI 문자 | Fairy-Stockfish 이동 표현 |
|---|---:|---|
| 광신도 (Fanatic) | Y/y | `fR2`: 전방 직선 최대 2칸 |
| 알필 (Alfil) | A/a | `A`: 대각선 2칸 도약 |
| 알리바바 (Alibaba, 구 Eagle) | X/x | `AD`: 대각선/직선 2칸 도약 |
| 낙타 (Camel) | M/m | `L`: (3,1) 도약 |
| 그래스호퍼 (Grasshopper) | G/g | `gRgB`: 직선/대각선 장애물 하나를 넘고 바로 다음 칸 착지 |
| 만 (Man) | U/u | `K`: 킹과 같은 한 칸 이동, 비왕 기물 |
| 아치비숍 (Archbishop) | H/h | `BN`: 비숍 + 나이트 |
| 챈슬러 (Chancellor) | C/c | `RN`: 룩 + 나이트 |
| 아마존 (Amazon) | Z/z | `QN`: 퀸 + 나이트 |
| 랍스터 (Lobster) | L/l | `fWfsF`: 전방 직선 1칸 또는 전방 대각선 1칸 |

Alibaba는 기존 Eagle과 같은 기물이다. Bat, Monster, Crown, Beacon, Dark Wizard, Wizard, Giant, Omega Chesstron, Big Rook, Big Bishop은 Stage 0에 포함하지 않는다.

## 엔진 및 NNUE 구조

공유 variant 설정은 `variants/augmentchess_stage0_nnue.ini`다. 데이터 생성기와 추론 엔진은 동일한 설정 파일 및 AugChess에 vendoring된 Fairy-Stockfish 소스를 사용한다.

- 기물 타입 16종, 색상별 최대 16개, 양측 합계 최대 32개
- NNUE king을 제외한 packed piece type 15종
- 8×8 보드, 512-bit packed-SFEN, 72 bytes/position
- HalfKAv2 feature 수: 64 × 31 × 64 = 126,976
- Generator와 inference engine은 `largeboards=yes`로 빌드한다. `largedata=yes`는 필요하지 않다.

variant의 `pieceValueMg/Eg`는 초기 teacher search용 내부 material prior다. 게임 규칙의 piece-point table을 NNUE target으로 사용하지 않는다. NNUE는 search score와 게임 종료 결과를 이용해 학습한다.

## 빌드 및 준비

저장소 루트에서 실행한다.

```bash
git pull --ff-only

# Fairy-Stockfish source is tracked directly under engine/; no submodule step is needed.

# Pinned generator/trainer 및 Stage 0 inference engine 준비
bash scripts/setup_stage0_nnue.sh

# Pinned trainer의 Python/CUDA 환경 준비
NNUE_TRAINER_DIR=build/variant-nnue-pytorch bash scripts/setup_stage0_nnue_python.sh
```

Setup은 Stage 0 기물 roster/layout, packed-SFEN codec, generator schema, PieceType enum ordering, 두 엔진의 variant parsing 및 주요 기물 perft를 확인한다. 생성기의 MultiPV 재사용·profiling과 packed-SFEN writer/reader·크기 계산은 `YueunLee/variant-nnue-tools` fork의 고정 커밋에 소스 통합되어 있으며 빌드 중 patch하지 않는다. Stage 0은 King을 제외한 15개 기물 유형만 packed-SFEN에 기록하므로 trainer의 기존 16-entry 고정 코드 테이블로 처리할 수 있어 DataLoader codec patch는 적용하지 않는다. 단, `variant-nnue-pytorch`의 `train.py`에는 validation cadence와 FP32 matmul precision을 제어하기 위한 runtime 설정 patch가 여전히 적용된다. Stage 1의 23개 non-King 유형을 사용하려면 trainer DataLoader에도 가변 폭 decoder를 통합해야 한다.

## 학습 실행

Stage 0 iterative training은 Gen0부터 Gen5까지 총 6세대를 순차 학습한다. 권장 학습 설정은 다음과 같이 고정한다.

| 항목 | 설정 |
|---|---:|
| Generator threads | **20** |
| Generator Hash | **1,024 MB** |
| Teacher search depth | **6** |
| Random MultiPV 후보 수 | **4** |
| Random MultiPV search depth | **6** (teacher depth와 동일) |
| Random move count | 8 |
| MultiPV score window | 100 cp |
| PyTorch FP32 matmul precision | **high** (Tensor Core 지원 GPU) |
| Training lambda | **0.5 고정** |

`full` 모드의 기본값이 위 설정을 사용한다. 환경변수로 명시적으로 덮어쓰지 않는 한 별도 인자 없이 실행하면 된다. Random MultiPV depth를 teacher depth와 같게 유지하여 같은 Root search의 MultiPV 결과를 재사용한다. NNUE 학습은 기본적으로 `torch.set_float32_matmul_precision("high")`를 사용해 지원되는 GPU에서 FP32 행렬곱의 Tensor Core 경로를 활용할 수 있게 한다.

먼저 smoke로 설치와 전체 흐름을 점검한 다음 full 학습을 실행한다.

```bash
# 소규모 기능 점검: smoke 전용 depth 4, 1 epoch
bash scripts/run_stage0_training_pipeline.sh smoke

# 실제 학습: Gen0 -> Gen5, teacher depth 6
bash scripts/run_stage0_training_pipeline.sh full
```

Gen0는 아직 이전 세대 네트워크가 없으므로 Classical evaluator와 scratch initialization을 사용한다. Gen1 이후에는 직전 세대 네트워크를 데이터 생성 evaluator와 초기 가중치 양쪽에 사용한다.

| 세대 | 데이터 생성 evaluator | 초기 가중치 | Lambda |
|---|---|---|---:|
| Gen0 | Classical (NNUE 비활성화) | Scratch | **0.5** |
| Gen1 | Gen0 NNUE | Gen0 NNUE | **0.5** |
| Gen2 | Gen1 NNUE | Gen1 NNUE | **0.5** |
| Gen3 | Gen2 NNUE | Gen2 NNUE | **0.5** |
| Gen4 | Gen3 NNUE | Gen3 NNUE | **0.5** |
| Gen5 | Gen4 NNUE | Gen4 NNUE | **0.5** |

Iterative runner가 다음을 자동으로 수행한다.

1. run 전체에서 고정된 Validation layout book을 생성한다.
2. 각 세대마다 새로운 Train layout book을 생성하고 Validation과의 layout-family 중복을 검사한다.
3. Gen0는 Classical, Gen1–Gen5는 직전 세대 NNUE로 Train/Validation 포지션을 생성한다.
4. 각 세대 NNUE를 학습하고 직렬화 및 inference를 검증한다.
5. 마지막 epoch checkpoint만 선택하고, 학습 종료 후 고정 Validation set에서 한 번 평가한다.
6. 성공한 모델을 다음 세대의 evaluator 및 initialization으로 전달한다.

## 데이터 및 학습량

`full` 기본값은 다음과 같다.

| 항목 | Gen0 | Gen1–Gen5 |
|---|---:|---:|
| Train positions | 2,000,000 | 5,000,000 |
| Validation positions | 200,000 | 500,000 |
| Train layout families / generation | 256 | 256 |
| Validation layout families / run | 64 | 64 |
| Epochs | 5 | 5 |
| Epoch size | 2,000,000 | 5,000,000 |
| Batch size | 2,048 | 2,048 |

각 layout family는 원래 배치/좌우 반전 × White/Black 선공으로 4개 시작 FEN을 제공한다. Train layout은 세대마다 새 seed로 생성하고, Validation layout은 한 번 생성해 Gen0–Gen5에서 고정 재사용한다. 두 집합은 좌우 반전 및 색상/상하 대칭을 정규화한 뒤 중복 여부를 검사한다.

EPD book의 FEN은 여러 게임의 시작점으로 재사용된다. 따라서 Train position 수는 FEN 수와 일대일 대응하지 않는다. 게임에서 저장 조건을 통과한 포지션을 누적해 지정한 record 수를 채운다. Validation 데이터는 optimizer의 gradient update에 사용하지 않는다. 별도의 OOD dataset은 만들지 않는다.

## Validation 및 checkpoint

학습 중에는 반복적인 Lightning Validation loop를 비활성화한다. 학습 완료 후 마지막 epoch checkpoint를 선택하고, 직렬화된 NNUE를 고정 Validation 데이터에 한 번 평가한다. 평가는 score MAE/RMSE, correlation, result/outcome loss, calibration 및 piece-type/bucket별 진단을 기록한다.

Validation 결과는 진단 전용이다. 모델의 gradient, checkpoint 선택, 세대 승격 또는 조기 종료에 영향을 주지 않는다. 정상 완료된 모델은 다음 세대로 전달된다.

## 결과 및 재개

주요 산출물은 다음 경로에 저장된다.

```text
training_data/stage0/
  iterative_runs/<run_id>/       # history, summary, 전체 loop log
  layout_books/<run_id>/          # generation별 Train 및 고정 Validation EPD
  iterative/<run_id>/
    gen0-data/                    # Gen0 train/validation binary 및 Gen0 NNUE
    gen1-data/                    # Gen1 train/validation binary 및 Gen1 NNUE
    ...
    gen5-data/
  augmentchess-stage0.nnue        # 최종 Gen5 canonical network
```

각 세대 manifest와 run summary에는 teacher depth, generator threads/Hash, Random MultiPV 설정, lambda, Train/Validation book hash, parent network 경로/hash, dataset hash 및 생성된 network hash가 기록된다.

중단된 run은 원래의 run ID와 동일한 학습 설정으로 재개한다.

```bash
STAGE0_ITERATIVE_RUN_ID=<run_id> \
  bash scripts/run_stage0_training_pipeline.sh full
```

Resume 시 기존 summary의 pipeline schema, 완료 generation, parent network, lambda, teacher depth, MultiPV 설정, threads/Hash 및 Validation book hash를 대조한다. 설정이 달라졌다면 해당 run을 이어서 실행하지 않고 새 run ID로 시작해야 한다.

## 직접 실행하는 개별 단계

일반적인 학습은 iterative entrypoint 하나만 사용하면 된다. 데이터 생성이나 학습 스크립트를 개별적으로 실행하는 경우에는 먼저 Train/Validation EPD book을 준비하고 두 경로를 명시한다.

```bash
STAGE0_DATA_DIR=training_data/stage0/manual \
TRAIN_BOOK=training_data/stage0/layout_books/<run_id>/gen0/train.epd \
VALIDATION_BOOK=training_data/stage0/layout_books/<run_id>/validation/validation.epd \
DEPTH=6 THREADS=20 GENERATOR_HASH_MB=1024 \
RANDOM_MULTIPV_DEPTH=6 RANDOM_MULTIPV_COUNT=4 \
SEARCH_USE_NNUE=false \
bash scripts/generate_stage0_nnue_data.sh
```

Gen1 이상을 개별 생성할 때에는 `SEARCH_USE_NNUE=true`와 `SEARCH_EVAL_FILE=<직전 세대 NNUE 경로>`를 지정해야 한다. Iterative runner를 이용하면 이 연결 및 hash 검증을 자동으로 처리한다.

Stage 0 tests:

```bash
python3 -m unittest discover -s tests/nnue -p 'test_stage0_*.py' -v
```
