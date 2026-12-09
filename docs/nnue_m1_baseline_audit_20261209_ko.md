# M1 NNUE baseline 전체 target-fit 감사 — 2026-12-09

## 1. 감사 대상과 범위

- Run: training_data/m1/logs/20261209-150546-full-89872
- Checkpoint: lightning_logs/version_0/checkpoints/last.ckpt
- Runtime network: training_data/m1/augmentchess-m1.nnue
- Train: 1,000,000 records 전체
- Validation: 100,000 records 전체
- 평가 장치: CUDA
- Checkpoint feature set: HalfKAv2^
- Serialized network feature set: HalfKAv2
- 데이터 target: NNUE를 끈 Classical Fairy-Stockfish depth-6 search score
- 진단 시 random_fen_skipping=0으로 파일에 저장된 record를 순서대로 평가했다.

이것은 실제 packed dataset의 teacher-target fitting 감사다. Elo나 실제 대국 강도를 측정한 결과는 아니다.

## 2. 전체 결과

### 2.1 Checkpoint

| 지표 | Train 1M | Validation 100k |
|---|---:|---:|
| Objective MSE | 0.001942 | 0.027832 |
| Zero-score baseline MSE | 0.186737 | 0.077600 |
| Baseline 대비 개선 | 98.96% | 64.13% |
| Score MAE | 142.9 cp | 178.8 cp |
| Score RMSE | 217.5 cp | 235.4 cp |
| Absolute error p95 | 427.3 cp | 455.9 cp |
| Signed bias | +12.1 cp | +7.7 cp |
| Correlation | 0.9721 | 0.8797 |
| Target mean | +1.9 cp | -3.4 cp |
| Target std | 925.6 cp | 441.8 cp |
| Prediction std | 890.3 cp | 494.6 cp |

Validation objective MSE는 Train보다 약 14.33배 크다. Score MAE는 142.9 cp에서 178.8 cp로 약 25.1% 증가한다. 이는 Train 첫 100k만 사용했던 초기 진단에서도 나타난 격차가 전체 1M을 사용해도 유지된다는 뜻이다.

다만 Train score 분산과 Validation score 분산 자체가 크게 다르므로 objective MSE 비율만으로 모델의 일반화 정도를 해석하면 안 된다. 두 split의 target 분포를 함께 보아야 한다.

### 2.2 Teacher target 분포

| 통계 | Train 1M | Validation 100k |
|---|---:|---:|
| Mean | +1.9 cp | -3.4 cp |
| Std | 925.6 cp | 441.8 cp |
| 5% quantile | -1446 cp | -708 cp |
| 25% quantile | -700 cp | -183 cp |
| Median | 0 cp | 0 cp |
| 75% quantile | +692 cp | +172 cp |
| 95% quantile | +1457 cp | +708 cp |

두 집합의 평균은 모두 0 근처지만 Train의 표준편차가 Validation의 약 2.10배다. 중앙 50% 구간은 Train에서 [-700, 692] cp, Validation에서 [-183, 172] cp다.

Teacher score가 [-200, 200] cp인 record의 비율은 Train 11.82%, Validation 53.76%다. 제공된 score-bin 중 절댓값이 대략 500 cp 이상인 네 개 tail bin의 비율은 Train 69.50%, Validation 16.93%다.

따라서 Validation은 훨씬 더 많은 균형·중립 포지션을 포함하고, Train은 큰 우세 또는 열세를 보이는 포지션 비율이 높다. 평균 score의 차이가 원인인 것은 아니다. 분포의 폭과 모양이 다르다.

## 3. Score 구간별 오차

아래 MSE는 trainer와 같은 sigmoid probability-space objective이며, cp MAE는 sigmoid 역변환으로 얻은 score-equivalent 보조 지표다.

| Teacher target 구간 | Train n | Train objective MSE | Train MAE | Validation n | Validation objective MSE | Validation MAE |
|---|---:|---:|---:|---:|---:|---:|
| < -1000 cp | 131,741 | 0.000142 | 250.1 cp | 2,174 | 0.001645 | 309.9 cp |
| [-1000, -500) | 215,333 | 0.000620 | 119.3 cp | 6,333 | 0.010102 | 215.8 cp |
| [-500, -200) | 90,504 | 0.003244 | 78.8 cp | 14,889 | 0.021938 | 175.8 cp |
| [-200, 200] | 118,245 | 0.007747 | 54.3 cp | 53,759 | 0.037506 | 158.7 cp |
| (200, 500] | 96,280 | 0.003540 | 88.9 cp | 14,427 | 0.020812 | 181.8 cp |
| (500, 1000] | 215,364 | 0.000875 | 130.2 cp | 6,198 | 0.010332 | 219.6 cp |
| > 1000 cp | 132,533 | 0.000387 | 257.3 cp | 2,220 | 0.003774 | 320.4 cp |

Validation objective MSE는 모든 score 구간에서 Train보다 높다. 따라서 Train/Validation의 target 분포 차이만으로 전체 격차가 설명되지는 않는다. 특히 Validation 중앙 [-200, 200] cp 구간의 objective MSE는 0.037506이고 MAE는 158.7 cp다. Train의 동일 구간은 각각 0.007747 및 54.3 cp다.

극단 score 구간은 sigmoid가 포화되므로 objective MSE가 작게 보일 수 있다. 하지만 Validation의 절대 cp 오차는 양쪽 tail에서 약 310–320 cp다. 그러므로 tail 구간은 objective MSE만 보면 안 되고 MAE/RMSE도 함께 보아야 한다.

## 4. 기물 수 bucket별 오차

Pinned trainer의 C++ DataLoader가 실제로 사용하는 공식은 다음과 같다.

    bucket = clamp((pieceCount - 1) * 8 / MAX_PIECES, 0, 7)

M1의 MAX_PIECES는 36이고, pieceCount는 보드 위 기물 수다. M1에는 pocket이 없으므로 현재 데이터에서 다음 범위로 해석된다.

| Bucket | 보드 위 기물 수 | Train n | Train objective MSE | Train MAE | Validation n | Validation objective MSE | Validation MAE |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 2–5 | 37,141 | 0.002159 | 153.2 cp | 8,066 | 0.023470 | 166.3 cp |
| 1 | 6–9 | 162,210 | 0.001462 | 144.6 cp | 26,586 | 0.022950 | 185.3 cp |
| 2 | 10–14 | 204,374 | 0.001083 | 144.5 cp | 21,860 | 0.020828 | 177.3 cp |
| 3 | 15–18 | 147,011 | 0.001392 | 159.9 cp | 11,438 | 0.020802 | 166.7 cp |
| 4 | 19–23 | 154,584 | 0.002245 | 157.9 cp | 11,425 | 0.028119 | 175.9 cp |
| 5 | 24–27 | 117,197 | 0.003044 | 142.7 cp | 8,375 | 0.036734 | 179.2 cp |
| 6 | 28–32 | 158,251 | 0.002903 | 112.3 cp | 9,054 | 0.054610 | 197.4 cp |
| 7 | 33–36 | 19,232 | 0.001880 | 95.0 cp | 3,196 | 0.052286 | 167.3 cp |

이 bucket은 막연한 체스 game phase가 아니라 정확한 board-piece-count 구간이다. bucket 6과 7에서 Validation objective MSE가 특히 높으며, bucket 7은 Train 대비 약 27.8배다. 따라서 높은 기물 수가 유지된 포지션, 즉 현재 생성 설정에서 주로 게임 초반 구간의 일반화가 중요한 조사 대상이다. 다만 piece count는 game ply와 동일하지 않으며, bucket만으로 초반 전략의 원인을 확정해서는 안 된다.

## 5. 직렬화 영향

| 데이터 | Checkpoint objective MSE | Serialized NNUE objective MSE | Checkpoint MAE | Serialized MAE |
|---|---:|---:|---:|---:|
| Train | 0.001942 | 0.001953 | 142.9 cp | 143.2 cp |
| Validation | 0.027832 | 0.027773 | 178.8 cp | 178.9 cp |

Checkpoint와 serialized network 결과는 사실상 같다. Train objective 차이는 0.000011이고 Validation objective 차이는 0.000059다. 현재 관측된 일반화 격차의 주원인을 serialization 또는 quantization으로 볼 근거는 없다. 단, 실제 Fairy-Stockfish runtime과 Python 출력의 position-by-position 수치 비교는 별도의 Gate로 남아 있다.

## 6. 현재 데이터 생성 설계에서 확인된 한계

현재 저장소의 M1 EPD는 split마다 네 줄이다. 두 줄은 하나의 기본 배치와 그 수평 반사 배치이고, 나머지 두 줄은 같은 두 배치의 반대 side-to-move다. 즉, Train에는 하나의 기본 layout family, Validation에는 별도의 기본 layout family가 사실상 사용된다. Validation은 Train에 없는 배치 계열을 테스트한다는 장점이 있지만, 각각 한 계열뿐이어서 다양한 M1 초기 배치에 대한 일반화를 결론 내리기에는 부족하다.

현재 generator shell 설정은 Train/Validation에 동일한 search 및 move-generation 조건을 사용하고 다른 book과 seed를 지정한다.

- Use NNUE=false
- fixed depth 6
- random_move_min_ply=1, random_move_max_ply=32, random_move_count=8
- random_multi_pv=4, random_multi_pv_diff=100
- random_multi_pv_depth는 기본값으로 search_depth_max를 따르므로 현재 depth 6
- write_min_ply=5, write_max_ply=200
- eval_limit=10000

Pinned generator는 각 ply에서 Classical evaluator / qsearch / fixed-depth search를 실행하고, 저장 target에는 fixed-depth Search::search의 search_value를 쓴다. 지정된 random ply에서는 상위 MultiPV 후보 중 최고 점수와 100 cp 이내의 후보 중 하나를 선택하며, 그 외 ply에서는 최선 PV 수를 사용한다. 따라서 데이터는 무작위 legal-move walkout이 아니라 search-guided trajectory에 일부 제한된 탐색 다양성을 섞은 분포다.

현재 Train book과 Validation book은 서로 다른 layout family뿐 아니라 서로 다른 seed를 사용한다. 따라서 이번 target 분포 차이가 layout 때문인지, seed에 따른 trajectory 표본 차이 때문인지, 둘의 상호작용인지 현재 데이터만으로 분리할 수 없다. 또한 packed record에는 game ply가 저장되지만 pinned Python DataLoader batch에는 game ply가 노출되지 않아, 이번 진단만으로 ply별 분포를 직접 집계하지 못했다.

## 7. 원인에 대한 현재 판단

현재까지 근거가 지지하는 결론:

1. 모델은 Train target을 매우 잘 근사한다.
2. Validation은 zero-score baseline보다 나아 분명한 학습 신호는 얻었지만, Train에 비해 큰 일반화 격차가 존재한다.
3. 격차는 모든 Teacher score 구간과 모든 piece-count bucket에서 관측된다. 따라서 단순히 Validation target 표준편차가 작기 때문만은 아니다.
4. 기물 수 28–36개 구간에서 Validation objective error가 특히 커진다.
5. Checkpoint와 serialized network 차이는 무시할 수준이므로 현재 문제는 직렬화보다 data distribution / generalization 쪽을 우선 조사해야 한다.
6. 현재 Train/Validation 각각 사실상 하나의 layout family라서, "다양한 M1 layout에 일반화하는지"라는 목표를 제대로 측정할 독립 test가 없다.

아직 입증되지 않은 주장:

- 과적합의 주원인이 오직 layout인지.
- 특정 M1 기물 하나가 성능 저하의 원인인지.
- 더 큰 네트워크나 더 많은 epoch가 개선을 주는지.
- 현재 NNUE가 Classical baseline보다 실제 대국에서 강한지.

## 8. 다음 실험 계획

새로운 모델을 바로 재학습하지 않는다. 다음 순서로 원인을 분리한다.

### Step A — 현재 run의 학습 곡선과 실제 설정 복원

scripts/inspect_m1_training_run.py로 모든 checkpoint, checkpoint epoch/global_step, optimizer LR, TensorBoard train/validation scalar history 및 hparams를 출력한다. generation manifest와 generate_train.log / generate_validation.log를 확인해 실제 generator options를 복원한다. 특히 RANDOM_FEN_SKIP 등 학습 시 환경변수 override를 확인한다.

### Step B — 기물별 coverage 감사

업데이트된 scripts/evaluate_m1_nnue_targets.py는 HalfKAv2 real feature index를 디코딩하여 18개 기물 각각에 대해 다음을 출력한다.

- 해당 기물이 하나 이상 존재하는 record 수와 비율.
- 해당 기물이 존재할 때의 평균 기물 개수.
- 해당 기물이 존재하는 포지션의 objective MSE 및 score MAE.

이 조건부 통계는 서로 겹치는 strata이며 인과적 기물 가치 측정은 아니다. 다만 특정 기물의 데이터 coverage 부족이나 관련 포지션에서의 일반화 문제를 찾는 첫 단계다.

### Step C — layout과 seed를 분리하는 데이터 구성

다음 dataset은 최소한 다음 세 평가 축을 분리한다.

- Train: 여러 고유 layout family와 여러 독립 seed의 search-guided games.
- Validation-seen-layout: Train과 같은 layout family이지만 새로운 seed와 독립 생성 game. 같은 game이나 인접 position은 공유하지 않는다.
- Validation-unseen-layout: Train에 없는 layout family로 생성한 game.
- Locked Test: 학습과 모델 선택에 사용하지 않을 별도 layout family와 seed.

수평 반사 배치는 독립 layout family 두 개로 나누지 않고 같은 family로 묶는다. 가능하면 각 layout별 packed file을 따로 생성해 lineage와 per-layout target distribution을 보존한다. 여러 파일을 합쳐 학습할 때는 fixed-record binary format 및 DataLoader compatibility를 확인하는 preflight를 먼저 수행한다.

Train layout 수는 임의의 최소 기준을 정하고 끝내지 않는다. 최초 실험에서는 layout family coverage를 충분히 넓힌 뒤, 새 layout을 추가했을 때 held-out validation 성능이 얼마나 개선되는지 학습 곡선으로 판단한다. 독립 Test는 모든 설정 선택이 끝날 때까지 열지 않는다.

### Step D — 같은 모델 조건으로 재평가

첫 번째 후속 run은 네트워크 구조, loss, optimizer, depth-6 Teacher, 데이터 생성 move policy를 고정하고 layout/seed coverage만 바꾸는 실험으로 한다. 이를 통해 데이터 분포 개선 효과를 모델 변경 효과와 혼동하지 않는다. 그 후에도 문제가 남으면 learning rate, regularization, capacity, score-tail weighting을 각각 독립 ablation으로 비교한다.

### Step E — 엔진 통합 및 대국 평가

데이터 target generalization과 position-by-position runtime parity가 통과한 뒤 Classical baseline과 matched-color node-limited/time-controlled match를 분리 수행한다. 최종적으로 승률과 Elo confidence interval을 보고한다.

