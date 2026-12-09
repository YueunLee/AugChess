# M1 NNUE Outcome 재학습 감사 — 2026-12-09

## 1. 판정

**현재 outcome fine-tuned network는 승격하지 않는다.**

이번 파이프라인은 데이터 생성, packed record 무결성, 학습, checkpoint serialization, runtime NNUE load/search까지 정상 완료했다. 실패한 부분은 held-out validation 데이터에 대한 outcome 예측 일반화다.

Run stamp: `20261209T120237Z-201447`

- Bootstrap data: `training_data/m1/retrain_20261209T120237Z-201447_bootstrap`
- Outcome data: `training_data/m1/retrain_20261209T120237Z-201447_outcome`
- Bootstrap training run: `logs/20261209-213645-full-201525`
- Outcome training run: `logs/20261209-215851-full-202199`
- Repository commit used: `d0e69241dcb7b0c0a33f2332e100fd0dc47c7bf0`
- Engine: `4779441312a5ddfbee5e340ce46a6b95d23cd421`
- NNUE tools: `f638781c68c532180a791aa61f384721e9f00d19`
- NNUE trainer: `bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6`

## 2. Outcome validation 성능

동일한 outcome `validation.bin` 100,000 positions에서 비교한 결과다.

| Model / baseline | Result MSE |
|---|---:|
| Frozen bootstrap network | 0.120366 |
| Outcome fine-tuned checkpoint | **0.091154** |
| Outcome serialized NNUE | 0.091362 |
| Constant-mean baseline | **0.040491** |
| Draw-only baseline | 0.040505 |

Outcome fine-tuning은 frozen bootstrap 대비 MSE를 약 24.3% 줄였다. 따라서 fine-tuning이 전혀 유효하지 않았던 것은 아니다. 그러나 validation MSE는 constant-mean baseline의 약 2.25배이므로 승격 기준을 만족하지 않는다.

평가 스크립트의 `constant_mean_baseline`은 평가 대상 split 자체의 관측 평균을 예측하는 최적 상수 기준선이다. 이는 train에서 추정한 평균을 적용하는 운영 기준선은 아니다. 다만 train expected-score 평균은 0.5173이고 validation 평균은 0.5038로 차이가 0.0135에 불과하므로, train mean을 적용해도 결론은 바뀌지 않는다.

학습/검증 결과 분포는 다음과 같다. 이 비율은 게임 수가 아니라 **packed position record의 label 비율**이다.

| Label | Train 1,000,000 | Validation 100,000 |
|---|---:|---:|
| Loss | 21.7% | 7.7% |
| Draw | 53.1% | 83.8% |
| Win | 25.2% | 8.5% |
| Mean expected score | 0.5173 | 0.5038 |

Validation prediction은 실제 결과 분포에 비해 지나치게 극단적이다. 예를 들어 예측 구간 [0, 0.1)의 평균 예측은 0.0427이지만 해당 구간의 관측 평균 결과는 0.3630이다. [0.9, 1.0] 구간은 평균 예측 0.9567, 관측 평균 0.6493이다. 대부분의 검증 구간에서 prediction이 0.5 쪽으로 크게 수축되어야 한다.

Train result MSE는 0.044459이며 train constant-mean baseline은 0.117074다. 학습 데이터에는 적합하지만 다른 layout family의 validation으로 일반화하지 못하는 양상이다.

## 3. EPD layout split의 실제 범위

EPD split checker는 대칭·색상 변환을 정규화한 뒤 train/validation 간 layout family 중복이 없다고 판정했다. 이 검사는 정상이다. 다만 실제 EPD는 다음과 같이 각 split이 **독립 layout family 하나씩만** 포함한다.

- `data/m1_train.epd`: 4 lines → canonical train layout family 1개
- `data/m1_validation.epd`: 4 lines → canonical validation layout family 1개
- Split checker: `PASS: 1 train layout family(ies), 1 validation layout family(ies), no overlap.`

각 파일의 네 줄은 별개의 네 layout이 아니다. 동일한 기본 배치와 그 대칭/색상 및 side-to-move 변형이다. 따라서 이번 실험은 사실상 한 초기 배치 계열로 학습한 뒤 다른 초기 배치 계열 하나에서 평가한 OOD test다.

두 split의 generator 설정은 같고, 시작 EPD book과 독립 seed가 다르다. 그러므로 layout 변화와 seed에 따른 rollout 표본 변화가 함께 바뀌었다. 현재 실험만으로 둘의 효과를 인과적으로 분리할 수는 없다.

## 4. Packed data trajectory 및 결과 분포

Packed record의 72-byte 형식과 record count가 manifest/hash와 일치한다.

- `train.bin`: 72,000,000 bytes = 1,000,000 records
- `validation.bin`: 7,200,000 bytes = 100,000 records
- Train SHA-256: `8f33be11abb167d29329dc3bea7185042e58120f56212b453f33ccbb5f64e5b7`
- Validation SHA-256: `3a433dc64ba38456f98b1b96fbe4840a3c6efd77b94ac4fc56d9c8c5ba3ac21b`

Packed result 값은 -1, 0, +1만 포함한다. pinned trainer의 C++ DataLoader는 이를 `(result + 1) / 2`로 변환해 0, 0.5, 1을 학습 target으로 사용한다. pinned generator의 `commit_psv`는 최종 게임 결과를 각 저장 position의 side-to-move 관점에 맞춰 부호 변환한다. 따라서 loss/draw/win의 label 방향은 의도한 side-to-move expected-score semantics와 일치한다. 이 감사에서는 label 부호 반전이나 packed file 손상 근거가 발견되지 않았다.

Game ply 분포도 다르다.

| Statistic | Train | Validation |
|---|---:|---:|
| Median game ply | 80 | 121 |
| 25% quantile | 39 | 57 |
| 75% quantile | 168 | 206 |
| 95% quantile | 293 | 310 |

각 ply 구간 안에서 draw label 비율도 validation이 일관되게 높다.

| Saved position game-ply interval | Train draw label | Validation draw label |
|---|---:|---:|
| [5, 20) | 22.7% | 64.9% |
| [20, 40) | 23.6% | 66.6% |
| [40, 60) | 27.4% | 68.8% |
| [60, 80) | 35.5% | 72.1% |
| [80, 100) | 47.1% | 77.5% |
| [100, 150) | 67.1% | 86.2% |
| [150, 200) | 86.6% | 94.8% |
| [200, 300) | 95.8% | 98.3% |
| [300, 400) | 99.0% | 99.6% |

이 차이는 단순히 validation이 더 늦은 ply의 position을 많이 포함하기 때문만은 아니다. 초반 구간에서도 draw label 차이가 크다. 다만 이 비율은 position-weighted statistic이다. 한 게임에서 저장된 여러 position은 모두 같은 최종 결과를 받으므로, 이 수치만으로 게임 단위 draw rate를 뜻한다고 해석하면 안 된다.

Validation에서 Grasshopper 포함 position 비율은 29.4%(train 8.3%)이고, Archbishop은 18.1%(train 37.6%), Chancellor는 8.6%(train 24.0%)다. 동일한 18개 piece type을 사용하더라도 배치와 진행 궤적에 따라 piece-combination/state distribution이 달라진다.

## 5. Outcome label 및 generator 설정 감사

이번 outcome data generation은 train/validation 모두 동일한 frozen bootstrap network를 사용했다.

- Bootstrap NNUE SHA-256: `6d71ba4bbccd7090b61a5ccec881c02ca9853c431e04a57b8776ae48844aedbb`
- Train 및 validation generator에 사용된 EvalFile hash가 일치한다.
- Outcome loss: `lambda=0.0`
- Search depth: 6
- Random move ply range: 1–32
- Random move count: 8
- Random MultiPV: 4
- Random MultiPV score window: 100 cp
- `write_min_ply=5`, `write_max_ply=400`
- `eval_limit=10000`
- `keep_draws=1`
- score-based draw adjudication: disabled
- insufficient-material draw adjudication: disabled
- capture filtering: disabled

Pinned trainer의 loss는 scalar expected-score 공간에서 평가/결과 loss를 혼합한다. `lambda=0.0`은 game-result loss만 사용한다. Outcome label은 side-to-move 관점의 0, 0.5, 1이다. 이는 3-class W/D/L probability head가 아니라 scalar value regression이다.

Generator에는 `write_max_ply=400`에 따른 draw adjudication이 존재한다. Packed record에는 종료 사유가 별도 필드로 저장되지 않으므로 natural terminal, max-ply draw, 기타 종료 원인을 이 데이터만으로 정확히 분해할 수 없다. 이번 설정에서 score-based 및 insufficient-material draw adjudication은 꺼져 있다. 따라서 모든 draw label을 실제 checkmate/stalemate 외 규칙 종료의 결과라고 단정해서는 안 된다.

## 6. Serialization 및 runtime

- Checkpoint validation result MSE: 0.091154
- Serialized NNUE validation result MSE: 0.091362
- 차이는 0.000208로 작다.
- Serialization round-trip은 byte-identical로 확인됐다.
- Weight clipping 오류는 발견되지 않았다.
- Runtime engine에서 outcome NNUE load 메시지와 start-position search의 bestmove가 확인됐다.

따라서 이번 validation 실패의 주원인을 serialization, packed file count/hash, NNUE load 또는 lambda 설정에서 찾을 근거는 없다.

## 7. 현재 결론 및 다음 실험

가장 강하게 지지되는 진단은 **각 split이 layout family 하나에만 의존하는 상태에서 train과 validation의 state/trajectory/result distribution이 크게 달라졌다는 것**이다. 이 데이터만으로 “layout만이 유일한 원인”이라고 증명할 수는 없다. Book layout과 seed가 함께 달라졌고, packed record에는 game ID 및 terminal reason이 없기 때문이다.

동일한 데이터에서 epoch를 더 늘리거나 network capacity를 먼저 바꾸는 것은 권장하지 않는다. 우선 학습/검증 분포를 정리해야 한다.

### 실제 배치가 고정인 제품 목표인 경우

- Train과 validation은 동일한 canonical start layout family를 사용한다.
- 독립 seed 및 독립 self-play game으로 나눈다.
- 다른 layout family는 checkpoint selection에 섞지 말고 별도의 OOD robustness set으로 둔다.

### 여러 M1 layout에 일반화해야 하는 목표인 경우

- Train에 여러 canonical layout family와 여러 seed를 포함한다.
- 같은 layout의 새 seed에 대한 validation과, train에 없는 layout의 validation을 별도로 둔다.
- 별도의 locked test layout/seed는 model selection에 사용하지 않는다.
- Layout별 metric을 따로 보고하고, 전체 record 수만으로 평균을 내 장기 게임이나 특정 layout이 결과를 지배하지 않는지 확인한다.

### 다음 데이터 파이프라인 개선

- Game-level result/draw rate와 position-level label rate를 별도로 집계한다.
- 각 게임의 종료 원인(checkmate/stalemate, repetition/50-move 등 일반 종료, resign/eval adjudication, max-ply cutoff, 기타)을 별도 metadata/log로 보존한다.
- Dataset에 game ID 또는 동등한 group key를 남겨 game 단위 통계를 계산한다.
- Train/validation 간 label distribution뿐 아니라 game-ply, piece count, piece-type combination 및 layout별 분포를 비교한다.

첫 후속 실험에서는 network architecture, loss, optimizer, teacher depth 및 move policy를 고정하고 layout/seed coverage만 변경한다. 그 결과로 분포 설계의 효과를 확인한 다음에만 학습률, 정규화, capacity 등 모델 측면의 ablation을 진행한다.

**최종 판정:** 이번 실행은 파이프라인 검증으로는 성공했지만, outcome NNUE 성능 검증 및 모델 승격은 실패했다.
