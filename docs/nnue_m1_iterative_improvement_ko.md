# M1 NNUE Gen1–Gen20 순차 학습

## 목표와 실행 정책

이번 실험은 대국 승격 검정 없이 `Gen1`부터 `Gen20`까지 학습을 순차적으로 진행한다. 각 세대가 끝날 때 이전 세대와 strength match를 수행하거나, 성능 결과에 따라 세대 진행을 중단하지 않는다. 모델 검증, 데이터 무결성 검사, 학습 및 직렬화가 정상적으로 완료되는 한 다음 세대로 계속 진행한다. 오류나 사용 가능한 파일/메모리 부족 등 기술적 실패가 발생하면 당연히 실행은 중단되며, 마지막 완료 세대와 네트워크를 `summary.json`에 보존한다.

- **Gen1**: 기존 lambda ablation의 `lambda_0p5/augmentchess-m1.nnue`를 사용한다.
- **Gen2–Gen20**: 매 세대마다 직전 세대 NNUE로 새로운 self-play 데이터를 생성하고, 직전 세대 네트워크에서 fine-tune한다.
- **Lambda**: 모든 후속 세대에서 `0.50`으로 고정한다.
- **Epochs**: 기본 5 epochs이며 `EPOCHS` 환경변수로 변경할 수 있다.
- **강도 비교**: 실행 중 이전 세대와의 대국, 후보 승격 판정, strength 기반 조기 종료를 하지 않는다.

이 실험은 학습이 여러 차례 반복될 때 모델과 데이터 분포가 어떻게 변화하는지 관찰하기 위한 것이다. Gen20가 Gen1보다 강하다는 보장은 없으며, 이를 확인하는 대국 검증은 Gen20 학습이 끝난 다음 별도 실험으로 수행한다.

## 세대별 절차

각 `GenN` (N=2,...,20)에 대해 다음 단계를 순서대로 수행한다.

1. 이전 세대의 run-time/generator 엔진에서 유효한 새 M1 layout families를 생성한다. Train 및 OOD layout family는 서로 겹치지 않는다.
2. 직전 세대 NNUE를 `EvalFile`로 사용하여 Train layout에서 self-play train/validation packed data를 독립된 seed로 생성한다.
3. 별도 OOD layout에서 OOD validation data를 생성한다. OOD 데이터는 학습 gradient에 들어가지 않는다.
4. 직전 세대 NNUE를 초기 가중치로 불러와 `lambda=0.50`으로 fine-tune한다. trainer가 validation-best checkpoint를 선택하고 `.nnue`로 직렬화한다.
5. 생성된 네트워크 파일을 M1 엔진에서 검증하고, 단일 모델의 outcome calibration 진단을 기록한다. 이 진단은 이전 세대와의 성능 비교나 승격 기준으로 사용하지 않는다.
6. 정상 완료된 새 네트워크를 무조건 다음 세대의 시작 모델로 지정한다.

기술적 오류가 발생하지 않는 한 Gen20까지 위 절차를 반복한다. 각 세대의 train/validation/OOD 데이터, checkpoint, serialized network, calibration 결과, 생성 로그는 별도 디렉터리에 보존된다.

## 기본 규모

| 설정 | 기본값 |
|---|---:|
| 최종 세대 | Gen20 |
| Train / OOD layout families | 256 / 64 |
| Train / in-domain validation | 1,000,000 / 100,000 |
| OOD auxiliary train / validation | 1 / 100,000 |
| Data generation search depth | 6 |
| Batch size / epochs | 2,048 / 5 |
| Fine-tuning lambda | **0.50 (고정)** |
| 세대별 탐색 정책 | 직전 Gen의 NNUE |
| 대국 비교 / 승격 / 강도 기반 조기 종료 | **없음** |

OOD auxiliary train은 calibration 도구가 train split 파일을 요구하므로 1 record만 생성한다. OOD validation은 전체 지정 수량으로 생성한다.

## 실행

기존 diverse retraining 및 lambda ablation이 완료된 Docker 저장소 루트에서 실행한다.

```bash
git pull --ff-only origin main
bash scripts/run_m1_iterative_loop.sh 20261210T062418Z-409647
```

필수 시작 네트워크는 다음 하나다.

```text
training_data/m1/retrain_<STAMP>-lambda-ablation/lambda_0p5/augmentchess-m1.nnue
```

학습 규모 및 epoch은 실행 전에 환경변수로 조정할 수 있다.

중간에 기술적 오류로 중단된 경우에는 생성 로그의 RUN_ID를 지정하여 같은 실행을 재개한다. `summary.json`의 마지막 완료 generation 다음부터 이어서 실행하며, 파일 크기와 manifest가 맞는 기존 layout/data는 재사용한다. 예를 들어 RUN_ID가 `20261210T062418Z-409647-gen1_to_gen20-20261211T005029Z-524332`라면 다음과 같다.

```bash
M1_ITERATIVE_RUN_ID=20261210T062418Z-409647-gen1_to_gen20-20261211T005029Z-524332 \
bash scripts/run_m1_iterative_loop.sh 20261210T062418Z-409647
```

이미 생성된 유효한 Gen2 train/OOD 데이터와 layout book은 다시 생성하지 않는다. 직렬화된 후보 네트워크가 존재하고 검증을 통과하면 해당 네트워크와 calibration 결과도 재사용한다. 따라서 실패 지점이 학습 시작 전이었다면 데이터 생성을 반복하지 않고 fine-tuning부터 진행한다.

```bash
EPOCHS=5 \
ITER_TRAIN_COUNT=1000000 ITER_VALIDATION_COUNT=100000 ITER_OOD_COUNT=100000 \
ITER_DEPTH=6 TRAIN_LAYOUTS=256 OOD_LAYOUTS=64 \
bash scripts/run_m1_iterative_loop.sh 20261210T062418Z-409647
```

Lambda와 목표 generation은 요청된 실험을 고정하기 위해 각각 0.50과 Gen20으로 스크립트에 고정되어 있다.

## 산출물

실행별 결과는 `training_data/m1/iterative_runs/<RUN_ID>/`에 저장된다.

- `iterative_loop.log`: 전체 진행 로그
- `history.tsv`: Gen1 시작 모델 및 완료된 각 generation의 network hash, data directory, calibration 결과 경로
- `summary.json`: 목표/완료 generation, lambda, 최종 network, 중단 사유, `strength_comparisons_performed=0`

GenN 학습 데이터와 네트워크는 `training_data/m1/iterative/<RUN_ID>/genN-data/`, 별도 OOD 데이터는 `genN-ood/`, layout book은 `training_data/m1/layout_books/<RUN_ID>-genN/`에 둔다. 완료된 세대마다 `summary.json`이 갱신되므로 기술적 오류로 중단되더라도 마지막 완료 모델 경로를 확인할 수 있다.

최종 로그에는 `Final generation: Gen20`과 `Final network`가 출력된다. Gen20 이후 모델 간 strength 비교는 이 스크립트의 일부가 아니며, 전체 순차 학습이 완료된 다음 별도로 수행한다.

## 검증 범위와 제한

- generator와 runtime binary의 M1 layout legal-move 결과는 layout 생성 단계에서 확인한다.
- 새 packed dataset은 pinned C++ DataLoader로 검증한 뒤 학습한다.
- 각 생성 네트워크는 M1 `.nnue` 파일 검증과 inference smoke test를 통과해야 한다.
- calibration 결과는 outcome prediction의 진단일 뿐, strength 또는 Elo 측정이 아니다.
- 이 실행환경에서는 실제 Docker M1 binary/GPU 20-generation 학습을 수행하지 않는다. GitHub에 반영된 코드의 shell syntax 및 정적 regression tests만 검증한다.
- GitHub Actions는 사용하지 않는다.
