# Stage 0 기물 구현 및 NNUE 학습

## 구현 범위

Stage 0은 표준 체스 기물 6종에 아래 10종을 추가한 16종 variant다. 모든 Stage 0 기물은 제공된 규칙의 정적 이동 기하만 사용한다. 별도의 turn event, aura, 자원, 숨은 상태, multi-action 또는 multi-cell 처리는 포함하지 않는다.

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

Alibaba는 기존 Eagle과 같은 기물이며 별도의 Eagle 타입을 만들지 않았다. 제외 대상으로 지정한 Bat, Monster, Crown, Beacon, Dark Wizard, Wizard, Giant, Omega Chesstron, Big Rook, Big Bishop은 Stage 0 variant와 시작 포지션에 포함하지 않았다.

## 엔진 및 NNUE 구조

공유 variant 설정은 `variants/augmentchess_stage0_nnue.ini`다. 학습 데이터 생성기와 추론 엔진이 동일한 설정 파일 및 동일한 Fairy-Stockfish submodule revision을 사용한다. Stage 0은 upstream Betza 표현으로 정확히 정의할 수 있으므로 G0–G5 V19 특수 규칙 패치를 적용하지 않는다.

- 총 기물 타입: 16 (표준 6 + Stage 0 10)
- 색상별 최대 기물 수: 16, 양측 합계 32
- NNUE king을 제외한 packed piece types: 15
- Packed-SFEN: 5-bit type code 유지, 512-bit record
- HalfKAv2 real feature 수: 64 × 31 × 64 = 126,976
- 작은 보드 빌드의 정적 capacity보다 크므로 generator와 inference engine 모두 `largeboards=yes`로 빌드한다.
- `largedata=yes`는 필요하지 않다. 데이터 레코드는 72 bytes/position이다.

variant의 `pieceValueMg/Eg`에 설정한 custom piece 값은 초기 teacher search용 내부 material prior다. 이는 게임 규칙 문서의 piece-point table이 아니며, 그 점수표를 NNUE 평가값으로 사용하지 않는다. NNUE는 search/game outcome target에서 별도로 학습한다.

## 빌드 및 준비

저장소 루트에서 실행한다.

~~~bash
git pull --ff-only
git submodule update --init --recursive

# Pinned generator/trainer를 준비하고 Stage 0 inference engine을 빌드한다.
bash scripts/setup_stage0_nnue.sh

# Stage 0의 pinned trainer checkout에 Python/CUDA 환경을 설치한다.
NNUE_TRAINER_DIR=build/variant-nnue-pytorch bash scripts/setup_stage0_nnue_python.sh
~~~

Setup script는 다음을 검증한다.

1. Stage 0 기물 roster와 randomized layout generator 단위 테스트
2. Generator/trainer의 packed-SFEN type codec patch 및 self-test
3. Generator schema가 8×8, 16 types, 32 max pieces, 512 bits인지
4. Generator와 runtime의 PieceType enum ordering 일치
5. 두 엔진의 Stage 0 variant 파싱 및 10개 기물의 perft 이동 결과 일치

## 학습 실행

Stage 0은 **Gen0부터 Gen5까지 총 6세대**를 순차 학습한다. 모든 세대의 학습에서 `lambda=0.5`를 고정한다.

```bash
# 전체 Gen0..Gen5 흐름을 소규모로 점검
bash scripts/run_stage0_training_pipeline.sh smoke

# 문제가 없으면 기본 full 설정으로 실행
bash scripts/run_stage0_training_pipeline.sh full
```

| 세대 | 데이터 생성 시 탐색 평가기 | 초기 가중치 | 학습 lambda |
|---|---|---|---:|
| Gen0 | NNUE 비활성화, classical search | scratch | **0.5** |
| Gen1 | Gen0 NNUE | Gen0 NNUE | **0.5** |
| Gen2 | Gen1 NNUE | Gen1 NNUE | **0.5** |
| Gen3 | Gen2 NNUE | Gen2 NNUE | **0.5** |
| Gen4 | Gen3 NNUE | Gen3 NNUE | **0.5** |
| Gen5 | Gen4 NNUE | Gen4 NNUE | **0.5** |

각 세대마다 새로운 Train 및 OOD layout family를 생성한다. Gen0은 classical-search teacher로 train/validation 및 OOD 데이터를 생성하고 scratch에서 학습한다. Gen1–Gen5는 직전 세대 NNUE로 새 train/validation 데이터를 생성하고, 같은 직전 세대 네트워크에서 fine-tune한다. OOD 데이터는 gradient 학습에 사용하지 않고 별도 target-fit 진단에만 사용한다.

학습·직렬화·엔진 검증이 정상 완료되면 새 모델을 다음 세대에 무조건 전달한다. 기존 M1 반복 루프와 동일하게 세대 사이의 대국 strength 비교, 후보 승격 gate 및 strength 기반 조기 종료는 수행하지 않는다. 기술적 오류가 발생하면 마지막 완료 generation과 모델을 `summary.json` 및 `history.tsv`에 보존한다.

기본 full 설정은 Gen0에서 train/validation 2,000,000/200,000 positions, Gen1–Gen5에서 각 5,000,000/500,000 positions, 세대별 OOD validation 500,000 positions다. Train/OOD layout family 수는 128/32, 탐색 깊이는 8, batch size는 2,048, epoch은 5다. Smoke는 소규모 데이터로 같은 전체 반복 흐름을 확인한다. 실행 크기는 `TRAIN_LAYOUTS`, `OOD_LAYOUTS`, `GEN0_TRAIN_COUNT`, `GEN_TRAIN_COUNT`, `GEN_VAL_COUNT`, `OOD_VAL_COUNT`, `DEPTH`, `BATCH_SIZE`, `EPOCHS` 등의 환경변수로 조정할 수 있다.

각 세대의 데이터와 모델은 별도 디렉터리에 보존한다.

```text
training_data/stage0/iterative_runs/<run_id>/
training_data/stage0/iterative/<run_id>/gen0-data/ ... gen5-data/
training_data/stage0/iterative/<run_id>/gen0-ood/ ... gen5-ood/
training_data/stage0/layout_books/<run_id>/gen0/ ... gen5/
```

세대별 manifest에는 부모 네트워크 경로와 SHA-256, 데이터 생성 시 실제 사용한 evaluator 및 hash, 학습 lambda, 데이터 디렉터리와 최종 네트워크 hash를 기록한다. Gen5 완료 후 최종 네트워크를 `training_data/stage0/augmentchess-stage0.nnue`에 복사한다.

기술적 오류로 중단된 실행은 로그에 표시된 run ID를 지정하여 마지막 완료 세대 다음부터 재개한다.

```bash
STAGE0_ITERATIVE_RUN_ID=<run_id> bash scripts/run_stage0_training_pipeline.sh full
```

새 실행의 ID는 `STAGE0_RUN_STAMP=<run_id>`로 지정한다. 기존 실행을 이어서 수행할 때는 `STAGE0_ITERATIVE_RUN_ID`를 사용한다.

## 학습 후 추가 fine-tuning

학습 결과를 다시 학습할 때는 Stage 0 전용 data/training script를 사용한다. 현재 network를 teacher evaluator로 사용하려면:

~~~bash
STAGE0_DATA_DIR=training_data/stage0/retrain_data TRAIN_BOOK=training_data/stage0/pipelines/<stamp>/layouts/train.epd VALIDATION_BOOK=training_data/stage0/pipelines/<stamp>/layouts/train.epd LAYOUT_SPLIT_MODE=same_book_independent_games SEARCH_USE_NNUE=true SEARCH_EVAL_FILE=training_data/stage0/augmentchess-stage0.nnue bash scripts/generate_stage0_nnue_data.sh

STAGE0_DATA_DIR=training_data/stage0/retrain_data LAMBDA=0.5 RESUME_FROM_NET=training_data/stage0/augmentchess-stage0.nnue bash scripts/train_stage0_nnue.sh full
~~~

재학습 결과는 지정한 `STAGE0_DATA_DIR`에 별도로 생성되며, 성공적으로 검증한 뒤 canonical network 경로에 배치한다. M1 config와 M1 roster는 변경하지 않는다.
