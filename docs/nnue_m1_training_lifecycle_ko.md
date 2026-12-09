# M1 NNUE 학습·검증·개선 전체 운영 계획

이 문서는 M1 18종 기물 Variant용 NNUE를 단순히 한 번 학습시키는 것이 아니라, **데이터의 타당성 확인 → 학습 → 일반화 검증 → 엔진 통합 검증 → 실제 대국 강도 평가 → 원인 분석 → 다음 실험 설계**까지 닫힌 반복 과정으로 운영하기 위한 기준 문서다.

이 문서의 단계가 끝나지 않았으면 M1 NNUE를 "학습 완료" 또는 "성능 검증 완료"라고 부르지 않는다. 특히 training loss 감소, validation loss 감소, classical search와의 best-move 일치율 중 어느 하나만으로 실전 강도를 판정하지 않는다.

## 1. 현재 모델과 실험의 기준선

### 1.1 모델 범위

- 표준 체스 6종 + M1 추가 기물 12종, 총 18 piece types.
- 8×8 M1 Variant: `augmentchess-m1`.
- 현재 network의 feature ordering과 크기는 이 Variant에 고정된다. 다른 Variant나 M2/M3 기물을 추가한 규칙 집합에 그대로 호환된다고 가정하지 않는다.
- Trainer feature set은 `HalfKAv2^`, serialized runtime network는 coalesced `HalfKAv2`.
- Engine은 `largeboards=yes`로 빌드하지만 M1 실제 보드는 8×8이다.

### 1.2 Teacher와 학습 target

현재 M1 bootstrap 데이터의 teacher는 **NNUE를 끈 Classical Fairy-Stockfish의 fixed-depth search**다. 각 학습 record의 score는 정적 Classical evaluation이 아니라 generator가 실행한 `Search::search(pos, depth, 1, ...)`의 `search_value`다. 현재 실험의 `DEPTH=6`은 depth-6 Classical search score를 target으로 사용했다는 뜻이다.

Pinned trainer의 기본 `lambda=1.0`에서는 다음의 sigmoid probability-space objective를 최소화한다.

\`\`\`text
p = sigmoid(score / 410)
q = sigmoid(nnue_output * 600 / 361)
loss = mean((p - q)^2)
\`\`\`

따라서 TensorBoard의 loss 또는 진단 스크립트의 `objective_mse`를 centipawn MSE로 읽으면 안 된다. 역 sigmoid 후의 score MAE/RMSE도 tail clipping의 영향을 받는 보조 지표다. 이 teacher-target fitting은 evaluator의 품질을 검사하지만, 그 자체가 Elo나 실전 승률을 뜻하지 않는다.

### 1.3 현재 baseline run

사용자가 실행한 기준 run:

- Run: training_data/m1/logs/20261209-150546-full-89872
- Train records: 1,000,000 전체 감사 완료
- Validation records: 100,000 전체 감사 완료
- 생성 depth: 6
- Batch size: 2,048
- Epochs: 5
- GPU: RTX 3090, PyTorch 2.7.1+cu118
- Checkpoint: lightning_logs/version_0/checkpoints/last.ckpt
- Serialized network: training_data/m1/augmentchess-m1.nnue

전체 target-fit 결과 및 구간별 표는 [2026-12-09 baseline 감사 보고서](nnue_m1_baseline_audit_20261209_ko.md)에 기록했다.

Checkpoint 기준 요약:

| 지표 | Train 1M | Validation 100k |
|---|---:|---:|
| Objective MSE | 0.001942 | 0.027832 |
| Zero-score baseline MSE | 0.186737 | 0.077600 |
| Baseline 대비 개선 | 98.96% | 64.13% |
| Score MAE | 142.9 cp | 178.8 cp |
| Score RMSE | 217.5 cp | 235.4 cp |
| Score correlation | 0.9721 | 0.8797 |
| Target score std | 925.6 cp | 441.8 cp |

Validation objective MSE는 Train의 약 14.33배다. Train과 Validation target 평균은 모두 0 근처지만 표준편차는 약 2.10배 차이난다. [-200, 200] cp target 비율도 Train 11.82%, Validation 53.76%로 다르다. 그러나 모든 score bin에서 Validation objective error가 Train보다 높으므로 단순한 score 분포 폭 차이만으로 일반화 격차가 설명되지는 않는다.

Pinned DataLoader 구현을 확인한 결과 piece bucket은 정확히 clamp((pieceCount - 1) * 8 / 36, 0, 7)이다. Validation bucket 6(28–32개)과 bucket 7(33–36개)에서 objective MSE가 특히 높았다. Checkpoint와 serialized NNUE 간 차이는 매우 작아서 현재 주원인을 serialization/quantization으로 볼 근거는 없다.

현재 Train과 Validation EPD는 각각 하나의 기본 배치와 그 수평 반사 배치, 양쪽 side-to-move를 사용한다. 따라서 독립 배치 family 일반화를 일부 확인할 수는 있지만 split마다 layout family가 하나뿐이다. 서로 다른 book과 seed가 동시에 바뀌었으므로 layout과 trajectory seed 효과는 아직 분리되지 않았다.

## 2. 운영 단계 및 통과 조건

### Gate 0 — 실험 식별·재현성 고정

각 실험 시작 시 다음을 기록한다.

- Git commit, Fairy-Stockfish 및 NNUE-tools/trainer의 pinned revision.
- M1 Variant INI, 기물 type ordering, compiler/build flags.
- GPU, CUDA, PyTorch, driver, trainer config, random seed.
- Train/validation/test EPD 및 packed data 파일의 SHA-256, record 수.
- Teacher mode(`Use NNUE=false`), search depth, nodes/time 설정, generator의 random-move 설정.
- 모델 architecture, optimizer, learning rate schedule, batch size, epoch, loss lambda.
- checkpoint 및 serialized network 경로와 SHA-256.

기존 run의 데이터/모델 파일을 덮어쓰지 않는다. 실험마다 고유한 run directory를 사용한다. Git에는 코드·설정·문서·작은 EPD만 넣고 대용량 bin/checkpoint/network는 넣지 않는다.

향후 `scripts/train_m1_nnue.sh`는 run directory마다 `run_manifest.txt`, `environment.txt`, `train.log`, `artifacts.sha256`를 저장하고 해당 run의 serialized `.nnue`도 복사한다. `scripts/inspect_m1_training_run.py`는 이 정보와 TensorBoard validation history 및 checkpoint 목록을 함께 출력한다. 이 기능은 이후 생성되는 run에 적용되며, 과거 run에 존재하지 않는 metadata를 소급해서 만들어내지는 않는다.

**통과 조건:** 결과를 만든 코드·설정·데이터·모델 버전을 역으로 식별할 수 있어야 한다.

### Gate 1 — 데이터 생성과 target 품질

학습 전에 다음을 확인한다.

1. 모든 FEN이 M1 Variant에서 정상적으로 로드되고 합법적인 position인지 확인한다.
2. 양쪽 색에서 18개 type이 의도한 초기 layout에 존재하는지, 진행 중 어떤 type이 실제로 관측되는지 확인한다.
3. Train/validation/test는 position 단위 무작위 분할이 아니라 **게임 또는 시작 EPD 그룹 단위**로 분리한다. 같은 게임의 인접 position이 서로 다른 split에 들어가서는 안 된다.
4. 중복 FEN, 중복 게임, 동일 시작 EPD의 과도한 재사용 여부를 측정한다.
5. Teacher가 매 record에서 동일한 Classical mode와 명시한 search depth를 사용했는지 확인한다. mate/terminal score, score clipping, side-to-move 부호 처리, pawn-value 환산을 별도로 검사한다.
6. Target score의 평균·표준편차·quantile 및 양/음 score 비율을 split별로 비교한다.
7. Position 단계/기물 수/재료 구성/각 M1 기물의 존재 여부에 따른 분포를 확인한다. 현재 evaluator 진단의 PSQT bucket은 기물 수 기반 proxy이지, 체스의 game phase를 완전히 나타내는 값은 아니다.

Train/validation book이 각각 두 개 layout만 갖는 현재 설정은 초기 bootstrap으로는 쓸 수 있지만, 그 자체로 폭넓은 M1 배치 일반화를 보장하지 않는다. 별도의 **holdout test EPD book**을 추가하고, 학습 중 hyperparameter 선택에는 사용하지 않는다. 이후 train book은 여러 합법적이고 다양한 layout으로 넓히되 validation과 test layout은 고정·분리한다.

**통과 조건:** target 생성 규칙이 고정되어 있고, split leakage가 없으며, 데이터 분포의 한계가 수치로 보고되어야 한다. target 분포가 비정상적이면 모델 학습보다 generator/teacher부터 수정한다.

### Gate 2 — 학습 과정 자체의 정상성

각 run에서 단순히 마지막 loss만 보지 않고 epoch/batch 단위 train 및 validation 곡선을 보존한다.

- loss가 finite인지, NaN/Inf나 gradient 폭주가 없는지 확인한다.
- train loss와 validation loss의 변화 시점 및 최저 validation checkpoint를 확인한다.
- learning rate, optimizer state, 실제 처리 record/batch 수, epoch 완료 여부를 기록한다.
- `last.ckpt`만 무조건 최종 모델로 간주하지 않는다. validation 기준 best checkpoint가 별도로 있다면 이를 선택하고, 선택 근거를 기록한다.
- checkpoint가 의도한 feature set(`HalfKAv2^`)으로 로드되는지 확인한다.

Train 성능만 좋아지고 validation이 나빠지면 epoch를 무작정 늘리지 않는다. 데이터 분포·중복·split·표본 난이도부터 진단한다.

**통과 조건:** run이 설정한 학습량을 실제로 완료했고, 유효한 checkpoint와 재현 가능한 학습 곡선이 있어야 한다.

### Gate 3 — 실제 packed dataset target fit 및 일반화 진단

현재 스크립트 `scripts/evaluate_m1_nnue_targets.py`로 checkpoint와 serialized network를 실제 `.bin` target에 직접 비교한다.

기본 지표:

- trainer와 동일한 sigmoid objective MSE.
- 항상 (q=0.5)를 예측하는 zero-score baseline과 그 대비 감소율.
- score-equivalent MAE/RMSE, bias, p95 absolute error, correlation.
- target/prediction의 평균·표준편차·quantile.
- piece-count-derived PSQT bucket별 objective 및 score MAE.
- teacher target score bin별 objective 및 score MAE.

최초 전체 audit은 train 전체와 validation 전체를 사용한다. 부분 `--train-limit` 결과를 전체 train 지표라고 부르지 않는다.

추가 진단이 필요한 경우, 현재 스크립트가 가진 feature index/packed record 정보로 실제 piece-type presence, material composition, side-to-move, game ply 등의 strata를 추출하는 분석기를 추가한다. 원본 record에 정보가 없으면 그 한계를 명시하고 data generator에서 metadata를 함께 출력하도록 개선한다. 기물 수 bucket 하나만으로 모든 기물별 학습 품질을 판정하지 않는다.

**통과 조건:** 전체 train/validation 결과 및 분포별 오차가 보고되어야 하며, validation이 zero-score baseline보다 낫다는 사실만으로 충분하다고 판정하지 않는다. 고오차 구간과 표본이 부족한 구간이 무엇인지 식별해야 한다.

### Gate 4 — 직렬화 및 엔진 통합

Trainer checkpoint와 serialized network를 분리해 다음을 검사한다.

1. `HalfKAv2^` checkpoint와 `HalfKAv2` runtime network의 feature layout이 올바른지 확인한다.
2. .nnue serialize → read/serialize round-trip 및 byte equality를 검사한다.
3. M1 engine이 정확한 Variant와 network를 로드하는지 확인한다.
4. 동일한 고정 FEN 집합에서 Python checkpoint 출력, Python serialized-reader 출력, Fairy-Stockfish runtime의 raw/applied NNUE 평가를 비교한다.
5. 양쪽 색, 다양한 기물 조합, 포획 후 sparse position, terminal 근처의 position을 포함한다.
6. 기준 허용 오차를 사전에 정의하고 그 안에서 일치하는지 보고한다.

현재까지 checkpoint와 serialized NNUE의 직접 target-fit 차이가 작고 serialization round-trip도 통과했지만, 이것만으로 Python과 실제 엔진 평가의 position-by-position 수치 동등성이 전부 검증된 것은 아니다.

**통과 조건:** network load 및 M1 search가 성공하고, 동일 position에서 trainer/runtime 평가 차이가 명시한 허용 범위 안에 있어야 한다.

### Gate 5 — 실제 대국 강도 평가

실제 playing strength는 별도 match test로 측정한다. 최소 비교군:

- Classical evaluator baseline (`Use NNUE=false`).
- 현재 M1 NNUE.
- 이전 승인된 M1 NNUE가 있으면 이전 모델.

통제 조건:

- 동일한 Fairy-Stockfish commit, M1 Variant, search option, Hash, thread 설정.
- 동일한 시작 position 집합을 양 색으로 교차 플레이.
- 여러 layout 및 다양한 합법적 position에서 대국.
- 게임별 결과, 색상, opening/layout ID, 종료 원인을 저장.
- 승률/점수와 Elo 차이의 confidence interval을 보고한다. 표본이 작아 interval이 넓으면 더 많은 대국을 수행한다.
- 시간 제한 대국과 node-limited 비교는 서로 다른 질문이므로 섞어 해석하지 않는다. node-limited는 재현성/검색 품질 probe, time-controlled match는 실제 사용 조건의 강도 평가에 사용한다.

Best-move match rate, depth-search score gap, static evaluation residual은 진단 변수이지 Elo 대체 지표가 아니다.

**통과 조건:** 사전에 정의한 baseline 대비 strength 결과와 불확실성 범위를 보고해야 한다. Elo를 측정하지 않았다면 실전 강도는 미검증으로 남긴다.

### Gate 6 — 원인에 근거한 디버깅과 다음 실험

결과 패턴별로 원인을 분리해 한 번에 하나의 주요 요인을 바꾼다.

| 관측 결과 | 우선 조사할 원인 | 다음 조치 |
|---|---|---|
| Train은 매우 좋고 validation이 나쁨 | 시작 layout/게임 분포 shift, 중복, split, 표본 난이도 | train layout과 게임 다양성 확장, 독립 test 유지, game-level split 재점검 |
| Train·validation 모두 baseline 대비 개선이 작음 | label/feature mapping, optimization, 모델 용량, 학습률 | packed decoding과 feature를 먼저 검증한 뒤 learning-rate/architecture ablation |
| 중앙 score bin은 좋지만 큰 양·음 score에서 나쁨 | extreme target의 희소성, sigmoid saturation, clipping | tail sample 수와 score 생성 규칙 검토, 균형 sampling/가중 loss를 별도 실험으로 비교 |
| 특정 piece-count bucket만 나쁨 | 해당 기물 수 구간 데이터 부족 또는 feature stack 편향 | 해당 구간 데이터 보강 후 동일 test set 재평가 |
| 특정 M1 type이 포함된 position에서만 나쁨 | 해당 type의 데이터 coverage 또는 type ordering/feature 처리 | type별 coverage 및 FEN/feature mapping 추적, 최소 재현 position 추가 |
| checkpoint는 괜찮고 serialized/runtime만 다름 | feature coalescing, quantization, serialization, runtime build | 동일 FEN에서 단계별 tensor/output 비교; 학습을 다시 하기 전에 통합 결함 수정 |
| target fit은 좋은데 대국 강도가 낮음 | teacher target과 search utility의 차이, eval scaling, search interaction, teacher 약점 | engine match와 search trace 분석; data target/scale/self-play를 분리 실험 |
| Classical baseline 자체가 M1에서 불안정 | M1 material/PSQT 초기값 또는 piece move semantics | NNUE 재학습 전에 Classical evaluator와 Variant 구현의 합법성/가치 설정 검토 |

각 수정 실험에서는 변경한 가설, 변경 파일, 고정한 조건, 결과, 다음 결정 근거를 남긴다. 단순히 epoch나 데이터 양을 늘리는 것을 기본 해법으로 삼지 않는다.

## 3. 현재 진행 단계와 다음 작업

### 완료된 작업

1. Train 1,000,000개와 Validation 100,000개 전체에 대한 direct target-fit 평가.
2. Score 분포, score-bin별 오차, piece-count bucket별 오차 감사.
3. Pinned C++ DataLoader의 piece bucket 계산식 확인.
4. Checkpoint와 serialized NNUE의 target-fit 결과가 거의 같다는 점 확인.
5. Train/Validation EPD가 각각 하나의 기본 layout family에 의존한다는 점 확인.

전체 결과는 [baseline 감사 보고서](nnue_m1_baseline_audit_20261209_ko.md)에 남겼다.

### 다음 작업 A — 18개 기물별 coverage / conditional error

업데이트된 scripts/evaluate_m1_nnue_targets.py는 HalfKAv2 real feature indices를 통해 각 record에 존재하는 18개 기물 유형을 복원하고, 유형별 출현 비율과 조건부 target-fit 지표를 출력한다. 현재 데이터에서 특정 M1 기물의 coverage가 부족하거나 그 기물이 등장하는 포지션에서 오차가 커지는지 확인한다. 이 통계는 여러 기물이 함께 존재하는 포지션을 공유하므로 인과적 기물 가치 추정으로 해석하지 않는다.

### 다음 작업 B — 기존 run의 학습 과정 복원

scripts/inspect_m1_training_run.py로 checkpoint 목록, epoch/global_step, optimizer learning rate, TensorBoard train/validation scalar 추이를 확인한다. 아울러 training_data/m1/manifest.txt와 generate_train.log / generate_validation.log를 확인해 실제 데이터 생성 설정을 확정한다. 특히 train_m1_nnue.sh 실행 당시 RANDOM_FEN_SKIP 등 환경변수 override는 현재 제공된 target-fit 결과만으로 확인되지 않았다.

이 단계에서 validation loss가 어느 epoch에서 최저였는지 확인하고, last.ckpt 외에 더 나은 epoch checkpoint가 저장되어 있는지 판단한다. 필요하면 해당 checkpoint를 --checkpoint로 지정해 동일한 full target audit를 수행한다.

### 다음 작업 C — layout 효과와 seed 효과 분리

새로운 모델을 바로 재학습하지 않는다. 현재는 Train과 Validation 각각 사실상 하나의 layout family뿐이고, layout과 seed가 동시에 바뀌어 일반화 격차의 원인을 분리할 수 없다.

후속 dataset은 다음을 별도로 구성한다.

- Train: 여러 고유 layout family와 각 layout의 독립 seed/game.
- Validation-seen-layout: Train과 같은 layout family지만 다른 seed 및 독립 game.
- Validation-unseen-layout: Train에서 사용하지 않은 layout family.
- Locked Test: 학습 및 hyperparameter 선택에 사용하지 않을 추가 layout family와 seed.

수평 반사 배치는 독립 layout으로 나누지 않고 동일 layout family로 묶는다. 가능한 경우 layout family마다 packed file을 분리 생성하여 원본 layout과 seed lineage를 보존한다. 여러 packed file을 합쳐 학습할 때에는 fixed-record 형식과 DataLoader가 올바르게 읽는지 preflight를 통과시킨다.

첫 후속 학습에서는 네트워크 구조, loss, optimizer, depth-6 Classical Teacher 및 move-generation policy를 고정하고 layout/seed coverage만 바꾼다. 그래야 데이터 다양성의 효과를 모델 변경 효과와 혼동하지 않는다. 그 다음에만 필요에 따라 학습률, regularization, capacity, score-tail weighting ablation을 수행한다.

### 다음 작업 D — 엔진 통합과 실제 playing strength

18개 기물별 coverage와 학습 곡선 감사 후, 동일 FEN에서 Python checkpoint / serialized reader / Fairy-Stockfish runtime output을 대조한다. 이 검증이 통과하면 Classical evaluator와 matched-color engine match를 수행하고 Elo 및 confidence interval을 추정한다. 아직 Elo 측정 결과는 없으므로 현재 M1 AI의 실전 강도는 미검증이다.

## 4. 작업 수행 및 보고 규칙

이후 M1 NNUE 관련 작업은 매번 다음 순서로 진행한다.

1. 저장소와 기존 실험 로그를 확인해 직전 단계에서 확정된 사실/미해결 항목을 이어받는다.
2. 당장 필요한 작은 조치만이 아니라 전체 lifecycle에서 어느 Gate를 해결하는지 먼저 명확히 한다.
3. 코드 변경이 필요하면 진단 결과로 확인된 원인에 연결하고 regression test를 추가한다.
4. 사용자의 Docker/GPU에 직접 접근할 수 없는 작업은 실행한 척하지 않는다. 사용자 환경에서 꼭 필요한 실행은 가능한 한 묶어서 한 번의 통합 명령으로 제공한다.
5. 결과를 받으면 수치·분포·실패 로그를 분석해 원인을 좁히고, 수정/재학습/대국 평가 중 다음 행동을 스스로 선택한다. 매번 사용자에게 다음 분석 항목을 고르게 하지 않는다.
6. 각 작업 종료 시 코드·실험 프로토콜·재현 명령을 GitHub `main`에 동기화하고 commit SHA 및 변경 내용을 보고한다. GitHub Actions는 사용하지 않는다.
7. 보고서는 **수행 완료**, **사용자 환경 실행 대기**, **검증 통과**, **미검증/실패**를 구분한다. 로그가 없는 단계는 통과로 표시하지 않는다.

이 운영의 최종 목표는 "loss가 줄어든 네트워크 파일"이 아니라, M1 18종 기물 Variant에서 재현 가능하게 학습되고, 독립 position에서 검증되며, 실제 Fairy-Stockfish 대국으로 강도가 측정된 evaluator를 확보하는 것이다.
