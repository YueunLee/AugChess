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

- Run: `training_data/m1/logs/20261209-150546-full-89872`
- Train records: 1,000,000
- Validation records: 100,000
- 생성 depth: 6
- Batch size: 2,048
- Epochs: 5
- GPU: RTX 3090, PyTorch 2.7.1+cu118
- Checkpoint: `lightning_logs/version_0/checkpoints/last.ckpt`
- Serialized network: `training_data/m1/augmentchess-m1.nnue`

실제 packed target 직접 비교 결과(Train은 첫 100k만, Validation은 100k 전체):

| 지표 | Train 첫 100k | Validation 100k |
|---|---:|---:|
| Checkpoint objective MSE | 0.001828 | 0.027832 |
| Zero-score baseline MSE | 0.187741 | 0.077600 |
| Baseline 대비 감소 | 99.0% | 64.1% |
| Score MAE | 141.2 cp | 178.8 cp |
| Score bias | +11.5 cp | +7.7 cp |
| Score correlation | 0.9717 | 0.8797 |

이 결과는 모델이 validation target에도 zero-score 기준선보다 유의미하게 잘 맞지만, train과 validation 사이의 큰 격차가 관측되었음을 뜻한다. 다만 train은 전체 1M 중 첫 100k만 평가했으므로 위 수치로 최종 generalization gap을 확정하면 안 된다. Train baseline MSE와 validation baseline MSE도 상당히 다르므로, target 분포 차이를 함께 분석해야 한다.

Checkpoint와 serialized NNUE의 objective 차이는 이 표본에서 매우 작았다. 따라서 현재 관측된 train-validation 격차의 주원인이 직렬화/양자화라고 볼 근거는 없다.

이전에 사용한 24-position random legal-move walkout 비교는 학습 데이터 분포를 대표하지 않으므로 보조 smoke/probe로만 취급한다. 그 결과를 근거로 재학습 여부나 Elo를 판단하지 않는다.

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

## 3. 현재 즉시 실행할 다음 작업

현재 실행은 Train 1M 중 첫 100k만 direct audit했고 Validation 100k는 전부 audit했다. 그러므로 새로운 모델을 바로 학습시키지 않는다. 먼저 동일 모델과 동일 data의 **전체 train 1M 대 validation 100k audit**를 완료한다.

사용자 Docker/SSH 환경의 저장소에서:

\`\`\`bash
cd /data1/yueunlee/tmp/AugChess
git pull --ff-only origin main

RUN="training_data/m1/logs/20261209-150546-full-89872"
PYTHON="build/variant-nnue-pytorch/env/bin/python"

"$PYTHON" scripts/evaluate_m1_nnue_targets.py \
    --run-dir "$RUN" \
    --train-limit 1000000 \
    --validation-limit 100000 \
    --batch-size 2048
\`\`\`

이 출력에서 다음을 한 번에 판단한다.

1. 첫 100k에서 관측한 train 수치가 전체 1M에서도 유지되는지.
2. Train/validation target quantile 및 표준편차가 얼마나 다른지.
3. Validation 오차가 특정 piece-count bucket 또는 target-score bin에 집중되는지.
4. checkpoint와 serialized network의 오차 차이가 계속 무시할 만한 수준인지.

그 결과에 따라 다음 작업을 결정한다.

- 분포 차이가 주원인이면: 더 많은 train layout과 독립적인 validation/test layout을 설계하고, 데이터 생성 설정을 고정한 새 dataset을 만든다.
- 모든 strata에서 일관되게 train-validation 격차가 크면: 데이터 중복·게임 분할·target consistency를 먼저 감사하고, 그 다음 capacity/regularization/optimizer ablation을 한다.
- 특정 strata에 문제가 집중되면: 해당 strata coverage를 보강하는 targeted dataset 실험을 한다.
- direct target fit은 안정적인데 runtime 차이가 발견되면: 재학습보다 feature/serialization/runtime 통합을 먼저 수정한다.
- target fit과 runtime 통합이 통과하면: Classical 및 이전 NNUE와 matched-color engine match를 실행해 실제 강도를 측정한다.

전체 audit 전에는 새 training run을 무작정 시작하지 않는다. 기존 run과 data는 baseline으로 보존한다.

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
