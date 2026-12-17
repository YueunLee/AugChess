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

### 1.2 이전 baseline과 현재 학습 target

이전 M1 baseline은 **NNUE를 끈 Classical Fairy-Stockfish search**로 게임 수를 선택하고, 각 저장 position의 depth-search \`search_value\`를 \`lambda=1.0\`으로 모방한 모델이었다. 그 score는 정적 Classical evaluation이 아니라 generator의 \`Search::search(pos, depth, 1, ...)\` 결과다.

현재 결과 기반 실험은 pinned trainer의 loss

\`\`\`text
q = sigmoid(nnue_output * 600 / 361)
p = sigmoid(search_score / 410)
loss = lambda * mean((p - q)^2) + (1-lambda) * mean((outcome - q)^2)
\`\`\`

에서 \`lambda=0.0\`을 사용한다. \`outcome\`은 generator가 게임이 끝난 뒤 해당 게임에서 저장한 각 position에 역으로 부여한 결과이며, side-to-move 관점의 0=패, 0.5=무, 1=승으로 DataLoader가 변환한다. 따라서 depth-search score는 packed record에 계속 저장되지만 결과 기반 loss에는 기여하지 않는다.

Generator의 \`Use NNUE\` 옵션은 **게임을 진행할 때의 move-selection policy**를 정한다. \`false\`는 Classical M1 search bootstrap, \`true\`와 M1 EvalFile은 M1 NNUE-driven self-play다. Trainer의 \`lambda\`는 **학습 target**을 정하므로 둘은 별개다. 현재 고정한 engine revision에서 \`Use NNUE\`는 boolean Check 옵션(true/false)이며, 다른 revision 문서의 \`pure\` 문자열을 이 엔진에 전달하지 않는다.

결과 기반 학습은 value learning이지 policy head 또는 policy-gradient RL이 아니다. 동일 정책 self-play만으로 playing strength 개선을 보장하지 않으므로 매 iteration을 독립 engine match로 검증한다.

### 1.3 현재 baseline run

사용자가 실행한 기준 run:

- Run: training_data/m1/logs/20261209-150546-full-89872
- Train records: 1,000,000개. 이전 search-score target-fit은 전체 감사 완료
- Validation records: 100,000개. 이전 search-score target-fit은 전체 감사 완료
- 기존 run에는 run_manifest / train.log / hyperparameters가 없어 모든 CLI override를 소급 복원할 수 없음
- TensorBoard validation loss 최저는 epoch 2, step 1466이며, last.ckpt가 validation 최선 checkpoint는 아니었음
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

위 baseline 및 2026-12-09 outcome run은 Train/Validation 각각 하나의 canonical layout family만 사용한 과거 실험이다. 해당 OOD 결과는 여러 M1 배치에 대한 일반화를 평가하기에 충분하지 않았다. 이를 수정하기 위해 현재 full retraining entry point인 `scripts/run_m1_retrain_diverse.sh`는 매 실행에서 Train/in-domain validation용 256개 layout families와 완전히 분리된 OOD용 64개 layout families를 생성한다. Train과 in-domain validation은 같은 256-family book을 쓰되 독립 seed의 게임을 사용하며, OOD는 checkpoint 선택이 끝난 후에만 평가한다.

> **학습 목표 업데이트 (2026-12-09):** 이전 baseline은 `lambda=1.0` Classical search-score distillation이다. 새 M1 outcome experiment는 Fairy-Stockfish trainer의 `lambda=0.0` game-result loss를 사용하고, bootstrap 이후 학습된 M1 NNUE로 self-play 데이터를 생성한다. 단, 이 방식은 value learning이며 policy-gradient 학습이 아니므로 실제 대국 검증을 별도로 거친다. 상세 절차: [M1 결과 기반 NNUE 학습](nnue_m1_outcome_training_ko.md).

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
5. 각 게임에서 어느 evaluator가 수를 선택했는지(`Use NNUE=false/true`), generator search depth, random MultiPV policy, opening book/seed를 기록한다.
6. Outcome label의 loss/draw/win 분포, side-to-move 부호, generator의 종료/adjudication 원인을 감사한다. score 기반 `eval_limit` resignation과 `write_max_ply` draw는 순수한 규칙 종료 결과와 구분한다.
7. Search-score target을 함께 사용하는 실험(`lambda>0`)이면 score clipping, side-to-move 부호, pawn-value scaling도 확인한다.
7. Position 단계/기물 수/재료 구성/각 M1 기물의 존재 여부에 따른 분포를 확인한다. 현재 evaluator 진단의 PSQT bucket은 기물 수 기반 proxy이지, 체스의 game phase를 완전히 나타내는 값은 아니다.

현재 정식 retraining은 `run_m1_retrain_diverse.sh`로 layout book을 생성한다. 기본 Train/in-domain validation은 256 canonical families, OOD는 64개의 unseen families다. 각 candidate는 양쪽 side-to-move에서 generator/runtime 두 엔진의 King-check 및 perft(1) 검사를 통과해야 한다. 네 EPD line(기본/좌우 반사 × White/Black to move)은 한 family로 계산한다. Train과 in-domain validation은 동일 book을 서로 다른 seed로 생성하며, OOD family는 학습과 checkpoint 선택에 사용하지 않는다. Layout book SHA-256 및 seed는 manifest로 기록한다.

**통과 조건:** target 생성 규칙이 고정되어 있고, split leakage가 없으며, 데이터 분포의 한계가 수치로 보고되어야 한다. target 분포가 비정상적이면 모델 학습보다 generator/teacher부터 수정한다.

### Gate 2 — 학습 과정 자체의 정상성

각 run에서 단순히 마지막 loss만 보지 않고 epoch/batch 단위 train 및 validation 곡선을 보존한다.

- loss가 finite인지, NaN/Inf나 gradient 폭주가 없는지 확인한다.
- train loss와 validation loss의 변화 시점 및 최저 validation checkpoint를 확인한다.
- 결과 기반 `lambda=0` run에서는 validation loss가 scalar expected-score 결과 MSE다. Calibration도 함께 본다.
- learning rate, optimizer state, 실제 처리 record/batch 수, epoch 완료 여부를 기록한다.
- `last.ckpt`를 자동 채택하지 않는다. `scripts/select_m1_best_checkpoint.py`가 validation loss가 가장 낮은 epoch checkpoint를 선택해 serialize한다.
- checkpoint가 의도한 feature set(`HalfKAv2^`)으로 로드되는지 확인한다.

Train 성능만 좋아지고 validation이 나빠지면 epoch를 무작정 늘리지 않는다. 데이터 분포·중복·split·표본 난이도부터 진단한다.

**통과 조건:** run이 설정한 학습량을 실제로 완료했고, 유효한 checkpoint와 재현 가능한 학습 곡선이 있어야 한다.

### Gate 3 — 실제 packed dataset target fit 및 일반화 진단

현재 스크립트 \`scripts/evaluate_m1_nnue_targets.py\`로 checkpoint와 serialized network를 실제 \`.bin\` record에 직접 비교한다.

결과 기반 run의 기본 지표:

- 각 position의 game-result label loss/draw/win 비율.
- Scalar expected-score 결과 MSE: prediction \(q\)와 label \(y\in\{0,0.5,1\}\)의 squared error.
- 항상 validation label 평균만 예측하는 constant-mean baseline과 draw-only \(q=0.5\) baseline.
- Predicted expected score와 observed result 평균의 calibration.
- M1 piece type별 presence strata의 결과 오차.

Search-score diagnostics (score target이 저장된 경우):

- trainer와 동일한 sigmoid score objective MSE.
- zero-score baseline과 그 대비 감소율.
- score-equivalent MAE/RMSE, bias, p95 absolute error, correlation 및 target/prediction 분포.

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

### 완료된 분석

1. 기존 M1 classical-score baseline의 train/validation target-fit을 전체 1M/100k positions에서 감사했다.
2. 기존 단일-layout outcome run의 packed labels, train/validation 분포, calibration, checkpoint/serialized NNUE를 비교했다.
3. 기존 outcome fine-tuning은 frozen bootstrap보다 validation MSE를 약 24.3% 줄였지만, constant-mean baseline보다 약 2.25배 나빠 모델 승격은 거부했다.
4. 기존 EPD가 각각 하나의 canonical layout family에 불과하다는 점을 확인했다. 상세 수치 및 근거는 [outcome audit](nnue_m1_outcome_audit_20261209_ko.md)에 남겼다.

### 구현 완료 — diverse-layout retraining pipeline

- `scripts/generate_m1_layout_books.py`: 18개 type의 개별 출현, Pawn/Squire 홈 rank, 8×8 FEN, 좌우 대칭 및 side-to-move book 구성을 생성한다.
- Layout 후보는 generator와 runtime 엔진에서 양쪽 side-to-move의 King-check와 legal move를 확인한 경우만 채택한다.
- 기본 256 train/in-domain validation families와 64 unseen OOD families를 생성한다.
- `scripts/run_m1_retrain_pipeline.sh`: clean bootstrap, diverse outcome generation, `lambda=0.0` fine-tuning, in-domain 평가, OOD 데이터 생성 및 평가까지 수행한다.
- `scripts/run_m1_retrain_diverse.sh`: 위 단계를 한 명령으로 실행하고 diagnostic archive까지 생성한다.
- `scripts/package_m1_retrain_diagnostics.sh`: packed data와 재현 로그를 묶고 checkpoint 및 network binary는 제외한다.

### 다음 실행 — 사용자의 Docker/GPU 환경

저장소 루트에서 다음 명령을 실행한다.

```bash
git pull --ff-only origin main
bash scripts/run_m1_retrain_diverse.sh
```

기본 실행은 1M/100k bootstrap, 1M/100k outcome, 10k/100k OOD records 및 5 epochs를 사용한다. 완료되면 `m1_retrain_<stamp>-diagnostics.tar.gz` 하나를 분석에 사용한다.

### 승격 기준

1. In-domain validation result MSE가 frozen bootstrap 및 constant-mean baseline 모두보다 낮아야 한다.
2. OOD layout validation 결과를 별도로 보고한다. OOD 수치가 나쁘면 일반화 실패로 판단하고, in-domain 숫자만으로 승격하지 않는다.
3. Packed target label 비율, calibration, epoch history, per-layout book coverage 및 generator manifests에 이상이 없어야 한다.
4. 위 기준을 만족한 뒤 Classical baseline 및 이전 승인 network와 matched-color engine match를 실행한다. MSE 개선만으로 playing strength가 올랐다고 결론 내리지 않는다.


## 3.1 실제 실행 결과 — Diverse M1 retraining (2026-12-10)

실행 stamp는 `20261210T062418Z-409647`이며, 실행 코드 commit은 `eb671976d1fb3cf0d768f999642c8f687f17b511`이다. Engine, NNUE tools, trainer는 각각 `4779441312a5ddfbee5e340ce46a6b95d23cd421`, `f638781c68c532180a791aa61f384721e9f00d19`, `bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6`을 사용했다.

### 실행 및 layout 검증

- 18-type `augmentchess-m1`, 8×8, 최대 36 pieces, 512-bit packed SFEN schema로 실행했다.
- Layout 생성은 416개 후보 중 23개를 거부하고 320개 family를 채택했다. Train/in-domain 256 families, held-out OOD 64 families이며 각 family는 원본/좌우 반사와 White/Black to move의 4개 FEN을 가진다.
- 각 layout은 양쪽 색에 18개 piece type을 하나씩 두고, King은 back rank, Pawn/Squire는 home pawn rank에 둔다. Generator와 runtime 양쪽에서 양측 check 상태 및 legal move를 확인했다.
- Bootstrap과 outcome은 각각 train 1,000,000 / validation 100,000 records, depth 6을 사용했다. OOD train/validation은 각각 100,000 records다.
- Bootstrap은 `Use NNUE=false`, `lambda=1.0`; outcome/OOD 생성은 동일 bootstrap NNUE를 `Use NNUE=true`로 사용했다. Outcome 학습은 `lambda=0.0`, bootstrap 가중치에서 fine-tune했다.
- 두 학습 모두 RTX 3090 CUDA에서 5 epochs 완료했다. checkpoint 선택, `.nnue` 직렬화 round-trip, M1 engine network load와 `bestmove` 검사가 통과했다.

### Bootstrap search-score fit

Bootstrap validation 100k에서 objective MSE는 `0.022283`, zero-output baseline은 `0.098777`이며 baseline 대비 77.4% 감소했다. Score correlation은 `0.9103`이다. 따라서 M1 Classical-search score를 18-type NNUE로 근사하는 첫 단계는 정상적으로 동작했다.

### Outcome-only 성능 및 승격 판정

`lambda=0.0` outcome model의 train result MSE는 `0.032207`로 train constant-mean baseline `0.044791`보다 낮았다. 그러나 validation 및 OOD에서는 baseline을 이기지 못했다.

| 평가 split | Frozen bootstrap result MSE | Outcome model result MSE | Constant-mean baseline | Outcome / baseline |
|---|---:|---:|---:|---:|
| In-domain validation (100k) | 0.102024 | 0.058087 | 0.046507 | 1.249× |
| OOD validation (100k) | 0.094428 | 0.051489 | 0.045604 | 1.129× |

Outcome model은 frozen bootstrap 대비 in-domain에서 43.1%, OOD에서 45.5% 개선됐지만, 각각의 constant-mean baseline보다 24.9%, 12.9% 나쁘다. 따라서 outcome NNUE는 승격하지 않는다. Matched-color 대국도 아직 실행하지 않았다.

Outcome validation에서 예측값이 `[0, 0.1)`인 표본의 예측 평균은 `0.0340`인데 관측 결과 평균은 `0.2769`였다. `[0.9, 1.0]` 구간에서는 예측 평균 `0.9641`, 관측 평균 `0.7583`이었다. 양 끝단에서 과신하는 calibration 문제가 관찰된다.

Outcome-only 학습 후 search-score objective MSE도 in-domain validation에서 frozen bootstrap `0.016539`에서 `0.045208`로, OOD validation에서 `0.017140`에서 `0.041799`로 증가했다. 이는 `lambda=0`이 search-score fitting loss를 학습 목표에서 제거한 결과와 일치한다.

### Outcome label과 gamePly 분포

Packed records의 position-level label 비율은 다음과 같다. 이 비율은 게임 수 기준 승률이 아니라 **각 게임 결과를 그 게임에서 저장된 모든 포지션에 부여한 뒤 계산한 position-weighted 비율**이다.

| Dataset | Loss | Draw | Win | gamePly median |
|---|---:|---:|---:|---:|
| Classical bootstrap validation | 23.19% | 52.15% | 24.65% | 78 |
| NNUE outcome train | 8.43% | 82.07% | 9.50% | 116 |
| NNUE outcome validation | 8.73% | 81.38% | 9.88% | 117 |
| NNUE OOD validation | 8.64% | 81.75% | 9.61% | 117 |

Validation records의 `gamePly` 구간별 draw label 비율은 다음과 같다.

| 저장 position의 gamePly | Bootstrap validation | Outcome validation |
|---|---:|---:|
| 0–49 | 35.61% | 61.80% |
| 50–99 | 41.56% | 72.46% |
| 100–199 | 64.52% | 89.05% |
| 200–299 | 91.60% | 97.11% |
| 300–389 | 98.72% | 96.95% |
| 390–399 | 100.00% | 100.00% |

이 값들은 해당 ply에서 게임이 종료됐다는 뜻이 아니다. 게임 종료 후 최종 결과가 이전 포지션에 소급 부여되므로, 예를 들어 5 ply position도 나중에 무승부로 끝난 게임에 속하면 draw label을 갖는다.

**종료 원인은 현재 자료만으로 분리할 수 없다.** Pinned generator는 `pos.is_game_end`(반복/50-move 관련 종료 포함), legal move 부재, `write_max_ply=400`에 의한 draw 등을 처리하지만, packed record에는 game ID와 termination reason이 없다. 특히 390–399 ply의 position 비율만으로 400-ply cutoff가 원인인지 배제할 수 없다. 400 ply에 도달한 게임은 앞서 저장한 모든 position도 draw label을 받기 때문이다. 따라서 현재 확인된 사실은 NNUE self-play corpus의 draw label 비중이 bootstrap corpus보다 크게 높다는 것이며, 그 차이를 특정 종료 규칙의 탓으로 단정하지 않는다.

## 3.2 다음 실험 — 고정 corpus에서 loss interpolation ablation

새 게임을 생성하면 policy 및 trajectory 분포가 바뀌어 loss 비중의 효과를 분리하기 어렵다. 다음 실험은 이번 run에서 만든 outcome/OOD packed data와 frozen bootstrap을 그대로 재사용하고, trainer의

`L_λ = λ L_search + (1−λ) L_outcome`

에서 `λ ∈ {0.0, 0.25, 0.5, 0.75}`만 바꾼다. 모든 후보는 동일한 bootstrap network에서 시작하며, 동일한 train/validation/OOD corpus로 학습·평가한다. `random_fen_skipping=0`으로 고정한다. 이는 현재 outcome run의 `run_manifest.txt` 값과도 일치하며, ablation 후보가 서로 다른 random subset을 보지 않게 한다.

실행:

~~~bash
git pull --ff-only origin main
bash scripts/run_m1_outcome_lambda_ablation.sh 20261210T062418Z-409647
~~~

기본값은 batch 2,048, 5 epochs, 8 Torch threads다. 이 스크립트는 bootstrap SHA-256, 데이터셋이 동일 bootstrap으로 생성됐는지, M1 18-type schema 및 72-byte record size를 사전 검사한다. 후보별 in-domain/OOD result MSE, constant-mean baseline, search-score fitting 지표를 로그에 남기고 diagnostics archive를 생성한다.

승격 조건은 in-domain 및 OOD validation result MSE가 **각각의 constant-mean baseline보다 모두 낮은 것**이다. 통과하지 못하면 outcome-only 학습을 기본 방법으로 채택하지 않고, 그 다음에 generator termination-reason 계측을 추가해 draw가 증가한 경로를 분리한다.


## 3.3 실제 결과 — fixed-corpus loss ablation (2026-12-10)

실행 stamp: `20261210T062418Z-409647`. 후보 4개 모두 RTX 3090 CUDA에서 5 epochs를 완료했고, validation-best checkpoint 선택, `.nnue` 직렬화 및 M1 engine load/search 검사가 통과했다. 모든 후보는 동일한 frozen bootstrap SHA-256 `4ad49afcbeb3a760acd99b53fd9fd89a623bcb426a13362a54dcaaec99f01cfa`에서 시작했고 동일한 outcome/OOD packed corpus를 사용했다. `random_fen_skipping=0`이다.

### Result MSE

| lambda | In-domain validation result MSE | In-domain constant-mean | OOD validation result MSE | OOD constant-mean | In-domain search-score MSE |
|---:|---:|---:|---:|---:|---:|
| 0.00 | **0.057819** | 0.046507 | **0.051291** | 0.045604 | 0.046158 |
| 0.25 | 0.059886 | 0.046507 | 0.053712 | 0.045604 | 0.031340 |
| 0.50 | 0.067422 | 0.046507 | 0.060440 | 0.045604 | 0.019939 |
| 0.75 | 0.076410 | 0.046507 | 0.069528 | 0.045604 | **0.015131** |
| Frozen bootstrap | 0.102024 | — | 0.094428 | — | 0.016539 |

모든 outcome candidate가 frozen bootstrap보다 validation result MSE는 개선했다. 그러나 모든 후보가 in-domain 및 OOD constant-mean baseline보다 나빴다. 가장 좋은 outcome candidate는 lambda=0.0이지만 baseline보다 in-domain 24.3%, OOD 12.5% 나쁘다. 따라서 어느 candidate도 승격하지 않는다.

Search-score fitting과 outcome fitting 사이에는 trade-off가 있다. lambda=0.75가 search-score MSE를 가장 낮췄지만 outcome MSE는 가장 나빴다. lambda=0.0은 outcome MSE가 가장 낮았지만 여전히 constant-mean baseline을 통과하지 못했다.

### Train–validation generalization gap

| lambda | Train result MSE | Train constant-mean | In-domain validation result MSE | In-domain constant-mean |
|---:|---:|---:|---:|---:|
| 0.00 | 0.032369 | 0.044791 | 0.057819 | 0.046507 |
| 0.25 | 0.036608 | 0.044791 | 0.059886 | 0.046507 |
| 0.50 | 0.049251 | 0.044791 | 0.067422 | 0.046507 |
| 0.75 | 0.066779 | 0.044791 | 0.076410 | 0.046507 |

lambda=0.0 및 0.25는 train constant-mean baseline은 이기지만 독립 trajectory validation에서는 이기지 못한다. Train/in-domain validation이 동일한 256 layout families를 사용하므로, 이 격차는 단순히 unseen layout만의 문제로 설명되지 않는다. 다만 position record는 같은 game에서 함께 생성되어 상관되어 있으므로, 표본 수를 독립 게임 수로 해석하지 않는다.

### Calibration 및 해석

lambda=0.0에서 train 결과의 예측 하위 10% bin은 평균 예측 0.0313, 관측 평균 0.1885이며, 상위 10% bin은 0.9688 대 0.8584였다. In-domain validation에서는 하위 bin이 0.0337 대 0.2779, 상위 bin이 0.9645 대 0.7576이다. 따라서 overconfidence는 validation에만 생기는 현상이 아니며, train에서도 관측된다.

현재 로그만으로는 overconfidence가 출력 scale만의 문제인지, representation/trajectory generalization 문제인지 분리할 수 없다. 이를 위해 `scripts/evaluate_m1_outcome_calibration.py`를 추가했다. 이 스크립트는 각 serialized NNUE에 대해 train prediction만 사용해

`q_cal = sigmoid(a * logit(q) + b),  a > 0`

형태의 2-parameter monotone calibrator를 Brier/MSE 기준으로 적합하고, 고정한 동일 parameter를 in-domain validation과 OOD validation에 적용한다. Calibration fit에 validation/OOD label을 사용하지 않는다. 이 절차는 출력 보정 진단일 뿐, raw NNUE의 playing strength 향상이나 모델 승격을 의미하지 않는다.

실행 예시:

~~~bash
PYTHON=build/variant-nnue-pytorch/env/bin/python
STAMP=20261210T062418Z-409647
OUT=training_data/m1/retrain_${STAMP}-outcome
OOD=training_data/m1/retrain_${STAMP}-ood
ABL=training_data/m1/retrain_${STAMP}-lambda-ablation
"$PYTHON" scripts/evaluate_m1_outcome_calibration.py \
  --train-bin "$OUT/train.bin" \
  --validation-bin "$OUT/validation.bin" \
  --ood-validation-bin "$OOD/validation.bin" \
  --candidate bootstrap="training_data/m1/retrain_${STAMP}-bootstrap/augmentchess-m1.nnue" \
  --candidate lambda0="$ABL/lambda_0p0/augmentchess-m1.nnue" \
  --candidate lambda025="$ABL/lambda_0p25/augmentchess-m1.nnue" \
  --candidate lambda05="$ABL/lambda_0p5/augmentchess-m1.nnue" \
  --candidate lambda075="$ABL/lambda_0p75/augmentchess-m1.nnue" \
  --output "$ABL/calibration_metrics.json" \
  | tee "$ABL/calibration.log"
~~~

기본 limit은 train 1M, in-domain validation 100k, OOD validation 100k이며, `--trainer-dir`는 기본으로 `build/variant-nnue-pytorch`를 사용한다. 보정 결과가 두 validation split 모두에서 constant-mean baseline을 이기면 출력 scale/bias 보정의 추가 엔진 통합 시험 후보로만 인정한다. 어느 한 split이라도 실패하면 calibration으로 문제를 덮지 않고 self-play target 및 trajectory 일반화를 다시 조사한다.

### Manifest byte-size metadata 수정

이번 ablation run은 input `.bin`을 candidate data directory에 symlink로 연결했다. `train_m1_nnue.sh`의 `stat -c %s`는 symlink 자체의 길이(95/100 bytes)를 manifest에 기록했다. 실제 데이터 크기는 source manifest 및 SHA-256과 일치했고 학습/DataLoader는 symlink target을 정상적으로 읽었다. 재발 방지를 위해 manifest byte-size 측정을 `stat -Lc %s`로 변경해 symlink target 크기를 기록한다. 기존 archive의 잘못된 byte-count metadata는 소급 변경하지 않는다.

**판정:** loss interpolation ablation은 승격 후보를 찾지 못했다. 다음은 같은 corpus에서 train-only calibration을 통해 단순 출력 과신을 분리 진단하고, 그 결과에 따라 generator/trajectory 다양성 개선 또는 bootstrap 유지 여부를 결정한다. Matched-color playing-strength test는 아직 실행하지 않았다.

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
