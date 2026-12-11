# M1 NNUE 반복 개선 파이프라인

## 목적과 종료 조건

Gen0/Gen1에서 멈추지 않고, 승격된 champion NNUE가 다음 세대 self-play 데이터를 생성하고, 그 데이터로 다음 모델을 학습하는 과정을 반복한다. **최대 10회 추가 반복**을 기본으로 하며, 개선이 대국으로 확인되지 않는 첫 세대에서 즉시 중단한다.

`MAX_ROUNDS=10`은 Gen2부터 Gen11까지의 추가 학습을 뜻한다. `MAX_ROUNDS`는 0–10 범위에서 조정할 수 있다. 기본값 10은 Gen2–Gen11까지 추가 생성하는 상한이다.

## 파이프라인

1. 기존 Gen0 Bootstrap과 Gen1 `lambda=0.50`, `lambda=0.75` 후보를 사용한다.
2. 두 후보를 Gen0와 각각 matched-colour 대국시킨다. 후보가 둘 다 Gen0를 통과하면 둘 사이의 직접 대국으로 champion을 정한다. 직접 대국이 불명확하면 사전 지정 tie-break로 λ=0.50을 선택한다. 이는 기존 OOD calibration MSE를 참고한 tie-break이지, strength 우위 주장이 아니다.
3. 초기 champion을 사용해 새로운 Train/OOD layout book을 생성하고 self-play 데이터를 만든다. Train과 in-domain Validation은 Train layout families에서 독립 seed로 생성한다. OOD Validation은 별도의 layout families에서 생성하며 학습에 사용하지 않는다.
4. champion의 가중치에서 출발해 `lambda=0.50`으로 fine-tune하여 다음 세대 후보를 만든다.
5. train-only calibration은 보조 진단으로만 수행한다. 새 OOD layout을 사용한 matched-colour 대국에서 후보가 incumbent보다 강하다는 근거가 있을 때만 승격한다.
6. 승격되면 새 후보가 다음 generation의 self-play 엔진이 된다. 승격되지 않으면 incumbent를 유지하고 반복을 종료한다.

## 대국 및 승격 검정

- 각 layout family의 네 FEN을 모두 사용하고, 각 FEN에서 후보 A가 백/흑을 각각 한 번씩 맡는다. 한 family당 8게임이다.
- 기본은 64 families, 게임당 5,000 nodes/move, 1 thread, 최대 400 plies다. 한 match는 기본 512게임이다. `MATCH_NODES`, `MATCH_THREADS`, `MATCH_MAX_PLIES`, `MATCH_FAMILIES`로 조정할 수 있다.
- 게임 결과(승 1, 무 0.5, 패 0)를 family 단위로 먼저 평균한다. Bootstrap은 position이나 game이 아니라 layout family cluster를 재표집한다.
- 승격 검정은 최대 두 번의 Gen1-vs-Gen0 비교와 세대별 incumbent-vs-candidate 비교다. 두 초기 후보가 모두 Gen0를 통과한 경우의 후보 간 직접 대국은 champion 선택을 위한 사전 지정 tie-break다.
- 기본 family-wise alpha는 0.05이며, 최대 승격 검정 수 `2 + MAX_ROUNDS`에 Bonferroni 보정한다. 승격은 candidate 점수 CI의 하한이 0.5보다 클 때만 허용한다. 불확실한 결과는 승격 실패로 처리한다.
- Fixed-node match는 동일 탐색 자원에서의 비교이지, wall-clock Elo나 실제 서비스 속도와 같지 않다. 최종 champion에는 별도 fixed-time 대국도 권장된다.

## 대국 신뢰구간 보고

대국 결과에는 두 가지 신뢰구간을 구분해 기록한다. `candidate_a_elo_ci95`는 descriptive nominal 95% cluster-bootstrap Elo interval이며, `candidate_a_elo_ci_adjusted`는 승격 규칙에 사용되는 Bonferroni-adjusted interval이다. 후자의 신뢰수준은 `candidate_a_elo_ci_adjusted_confidence_level`에 기록한다. 승격 여부는 nominal 95% interval이 아니라 adjusted score interval의 하한이 0.5보다 큰지로 결정한다. 따라서 nominal 95% 구간이 0 Elo를 제외하더라도 adjusted interval이 0.5를 포함하면 승격하지 않을 수 있다.

## 기본 학습 규모

| 설정 | 기본값 |
|---|---:|
| Train / OOD layout families | 256 / 64 |
| Train / in-domain validation | 1,000,000 / 100,000 |
| OOD auxiliary train / validation | 1 / 100,000 |
| Data generation search depth | 6 |
| Batch size / epochs | 2,048 / 5 |
| Fine-tuning lambda | 0.50 |
| Additional rounds | 10 (Gen2–Gen11) |

OOD auxiliary train은 승격 판정에 사용하지 않으므로 1 record만 생성해 낭비를 줄인다. OOD validation만 지정한 전체 수량으로 생성한다.


## Epoch 설정과 조기 종료

세대별 기본 epoch은 현재 5로 유지한다. 기존 고정-corpus 실험에서는 train result MSE가 constant-mean baseline보다 낮았지만 독립 trajectory validation MSE는 baseline보다 높았다. 이 패턴은 단순한 under-training보다 trajectory generalization gap 및 overfitting 가능성을 우선 조사해야 함을 뜻하므로, epoch 수를 일괄적으로 늘리는 것은 기본 조치로 삼지 않는다.

실행 시 `EPOCHS` 환경변수로 epoch 수를 바꿀 수 있다. 다만 현재 반복 스크립트의 자동 승격 기준은 대국 결과이며, 학습 중 validation early stopping과 best-checkpoint 선택은 trainer가 실제로 수행하는 동작에 의존한다. 5 epoch 시점의 validation loss가 계속 개선되는지 확인한 뒤에만 8–10 epoch 실험을 별도로 수행한다. Validation이 악화되면 추가 epoch을 진행하지 않고 기존 best checkpoint를 사용한다. 향후 trainer에 epoch별 validation 기록과 patience 기반 early stopping을 명시적으로 추가하는 것이 바람직하다.

## 실행

기존 diverse retraining 및 lambda ablation을 완료한 Docker 저장소 루트에서 실행한다.

```bash
git pull --ff-only origin main
bash scripts/run_m1_iterative_loop.sh 20261210T062418Z-409647
```

선택적으로 설정을 바꿀 수 있다.

```bash
MAX_ROUNDS=3 MATCH_FAMILIES=48 MATCH_NODES=8000 \
ITER_TRAIN_COUNT=2000000 ITER_VALIDATION_COUNT=200000 ITER_OOD_COUNT=200000 \
bash scripts/run_m1_iterative_loop.sh 20261210T062418Z-409647
```

필수 초기 네트워크는 다음 세 개다.

- `training_data/m1/retrain_<STAMP>-bootstrap/augmentchess-m1.nnue`
- `training_data/m1/retrain_<STAMP>-lambda-ablation/lambda_0p5/augmentchess-m1.nnue`
- `training_data/m1/retrain_<STAMP>-lambda-ablation/lambda_0p75/augmentchess-m1.nnue`

초기 Gen1 대국용 OOD layout book은 새 seed로 자동 생성한다. 각 추가 세대의 데이터·학습 파일은 `training_data/m1/iterative/<RUN_ID>/`, 새 layout book은 `training_data/m1/layout_books/<RUN_ID>-genN/` 아래에 보존한다. 대국 로그와 결과는 `training_data/m1/iterative_runs/<RUN_ID>/`의 `games.csv`, `summary.json`, `history.tsv`, `iterative_loop.log`에 저장한다. 최종 승격 모델 경로는 `summary.json`의 `final_champion_network` 필드에서 확인한다.

## 검증 범위와 제한

- UCI runner는 양쪽 engine process에서 M1 variant와 해당 `EvalFile`을 설정하고 NNUE 로드를 확인한다. NNUE 로드 확인이 안 되면 대국을 실패 처리한다.
- FEN 보조 추적기는 coordinate move 및 표준 castling/en-passant/promotion, repetition, 50-move counter, max-ply draw를 지원한다. 다른 notation을 쓰는 기물이 추가되면 함께 확장해야 한다.
- Calibration MSE는 promotion gate가 아니다. 사후 output 보정 결과와 실제 대국 실력을 혼동하지 않는다.
- 이 환경에서는 실제 Docker M1 binary/GPU 대국과 재학습을 실행할 수 없다. 정적 검사와 mock UCI regression만 확인했으며, 첫 실제 실행에서 나온 전체 로그를 기준으로 runtime 호환성을 확인해야 한다.
- GitHub Actions는 사용하지 않는다.
