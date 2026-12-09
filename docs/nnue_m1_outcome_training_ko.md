# M1 결과 기반 NNUE 학습 및 self-play 절차

## 1. 목표와 Fairy-Stockfish 학습 구조

M1 네트워크는 18-type \`augmentchess-m1\` Variant의 **value evaluator**다. 네트워크가 다음 수를 직접 출력하는 policy head는 없다. Fairy-Stockfish의 search가 합법적인 수를 탐색하고 NNUE가 leaf/static position의 value를 평가한다.

Pinned \`variant-nnue-pytorch\` revision \`bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6\`의 \`model.py\`는 다음 loss를 구현한다.

\`\`\`python
q = sigmoid(nnue_output * 600 / 361)
p = sigmoid(search_score / 410)
loss_eval = (p - q) ** 2
loss_result = (q - outcome) ** 2
loss = lambda_ * loss_eval + (1 - lambda_) * loss_result
\`\`\`

- \`lambda=1.0\`: search-score fitting.
- \`lambda=0.0\`: game-result fitting only.
- \`0 < lambda < 1\`: 두 loss의 가중합.

Fairy-Stockfish의 \`docs/nnue.md\`는 WDL-space에서 evaluation과 game result를 보간할 수 있고, 그 보간을 prediction target 또는 loss에 적용할 수 있다고 설명한다. 고정 trainer 구현은 **두 loss의 interpolation**을 사용한다. 어느 방식이 더 나은지는 상황에 따라 다르다고 upstream 문서도 명시한다. 따라서 \`lambda=0.0\`은 현재 M1의 결과 기반 학습을 확인하기 위한 첫 실험이지, 모든 상황에서 search score가 불필요하다는 일반적 결론은 아니다.

DataLoader는 packed game result \(r\in\{-1,0,1\}\)를
\[
y=(r+1)/2\in\{0,0.5,1\}
\]
로 바꾼다. 이 값은 해당 position의 **side-to-move 관점**에서의 패/무/승 기대점수다. M1은 승패 결과를 학습하지만, NNUE 출력은 여전히 value다. 직접 수 선택 policy나 policy-gradient를 학습하는 것이 아니다.

## 2. 데이터 생성기의 실제 동작

Pinned \`variant-nnue-tools\` revision \`f638781c68c532180a791aa61f384721e9f00d19\`의 \`TrainingDataGenerator\`는 한 게임의 각 ply에서 다음을 수행한다.

1. 정적 evaluation 및 quiescence search를 실행한다.
2. 지정한 depth의 \`Search::search\`로 해당 position의 score와 PV를 구한다.
3. 보통은 PV의 첫 수를 다음 수로 선택한다.
4. 지정된 random ply에서는 MultiPV 후보 중 1등과 score 차이가 \`random_multi_pv_diff\` 이내인 수 하나를 무작위로 선택한다.
5. 게임이 끝나면 해당 게임에서 저장한 모든 position에 최종 결과를 부여한다.

마지막 단계의 \`commit_psv\`는 각 packed position의 side-to-move를 읽고, 최종 게임 결과와 관점이 같으면 \(+1/-1/0\), 반대면 부호를 뒤집어 \`game_result\`에 기록한다. Pinned trainer의 C++ DataLoader는 \`outcome=(result+1)/2\`로 변환한다. 즉, 게임의 마지막 position에만 label을 붙이는 것이 아니라, **그 게임에서 저장한 모든 position에 최종 결과 label을 역전파**한다.

### 2.1 두 개의 서로 다른 설정: move policy와 training target

다음 두 설정은 서로 다른 역할을 한다.

**고정 engine revision 주의:** 이 프로젝트가 pin한 Fairy-Stockfish commit `4779441312a5ddfbee5e340ce46a6b95d23cd421`의 `src/ucioption.cpp`는 `Use NNUE`를 boolean Check 옵션으로 선언하고, `src/evaluate.cpp`는 true/false로 읽는다. 따라서 이 빌드에서는 `true` 또는 `false`를 써야 한다. 일부 최신 upstream wiki에 나온 `Use NNUE=pure`는 현재 pinned engine의 허용값이 아니다. `true`일 때 엔진 로그의 `NNUE evaluation using ... enabled`를 확인한다.

| 설정 | 결정하는 것 |
|---|---|
| Generator의 \`Use NNUE=false\` | Classical evaluator로 search하여 게임에서 수를 선택 |
| Generator의 \`Use NNUE=true\` + \`EvalFile\` | 지정한 M1 NNUE로 search 평가하여 게임에서 수를 선택 |
| Trainer의 \`lambda=0.0\` | score label을 loss에서 제외하고 game-result label만 학습 |
| Trainer의 \`lambda=1.0\` | game-result label을 loss에서 제외하고 search-score만 학습 |

따라서 \`Use NNUE=false\`와 \`lambda=0.0\`을 함께 사용하면 Classical M1 search가 게임을 진행하지만, 모델은 그 게임의 결과만 학습한다. 이는 첫 outcome bootstrap으로 사용할 수 있다. 다음 iteration에서는 새 M1 NNUE를 generator의 \`EvalFile\`로 고정해 **그 NNUE가 수 선택에 영향을 주는 M1 self-play 데이터**를 생성한다.

현재 generator는 양쪽 side 모두 같은 엔진 설정으로 게임을 진행한다. \`random_move_count\` 및 MultiPV 무작위 선택은 rollout을 다양화하지만, 서로 다른 정책/상대의 league 학습과 같지는 않다. 같은 정책의 self-play 결과로 value를 학습하는 것만으로 policy 자체가 직접 개선되는 것은 아니다. 매 iteration마다 대국으로 playing strength가 실제로 개선되었는지 확인하고, 개선이 정체되면 opponent/policy 다양성을 별도 실험으로 추가해야 한다.

### 2.2 game result에 포함되는 종료 판정

Generator의 result는 항상 checkmate만을 뜻하지 않는다. 소스에서 확인되는 종료 방식은 다음과 같다.

- Fairy-Stockfish의 일반 게임 종료 판정 및 합법 수가 없는 경우의 checkmate/stalemate.
- \`eval_limit\`에 따른 연속 resign 판정 또는 \`VALUE_KNOWN_WIN\`에 따른 known-win adjudication.
- \`write_max_ply\`에 도달하면 draw.
- 옵션으로 활성화되는 연속 저평가 draw adjudication.
- 옵션으로 활성화되는 insufficient-material draw adjudication.

M1의 비표준 기물에 대한 insufficient-material 판정은 별도로 검증되지 않았으므로 새 결과 기반 데이터의 기본값은 이를 끈다. 점수 연속값이 0에 가깝다는 이유만으로 무승부 처리하는 옵션도 끈다. draw는 보존하고 capture position도 포함한다.

| Generator 설정 | 결과 학습 기본값 | 이유 |
|---|---:|---|
| \`keep_draws\` | 1 | 무승부 position 보존 |
| \`write_max_ply\` | 400 | 이전 200-ply horizon보다 확대. 400-ply는 여전히 artificial draw |
| \`adjudicate_draws_by_score\` | 0 | score pattern을 실제 draw로 간주하지 않음 |
| \`adjudicate_draws_by_insufficient_material\` | 0 | M1 material semantics 검증 전 비활성화 |
| \`filter_captures\` | 0 | capture/tactical position을 결과 학습에서 제외하지 않음 |
| \`write_min_ply\` | 5 | 시작 position 중복 과다 방지 |
| \`eval_limit\` | 10000 | upstream resignation/known-win 판정 유지 |

따라서 현재 outcome label에도 horizon draw와 engine adjudication이 포함될 수 있다. 이것은 종료 원인별 label 감사가 필요한 이유다. 현 packed record에는 termination reason field가 없으므로, 우선 generator log의 draw rate 및 평가 로그를 보존하고, 종료 원인별 계측이 필요해지면 upstream generator에 별도 metadata를 추가해야 한다. 현재 결과를 모두 순수한 실제 체크메이트/규칙 종료 결과라고 표현하지 않는다.

## 3. 실행 전 파일 복구 및 smoke test

이 round는 기존 M1 NNUE 파일이 **실제로 engine에서 로드되는지** 확인한 뒤에만 데이터 생성을 시작해야 한다. 단순히 \`-s\` 파일 존재 검사만 통과하는 것은 network compatibility를 증명하지 않는다.

### 3.1 기존 network 복구

이전 full run의 validation-best checkpoint가 남아 있다면 \`.nnue\`를 재학습 없이 복구할 수 있다.

\`\`\`bash
bash scripts/restore_m1_nnue_from_run.sh \\
  training_data/m1/logs/20261209-150546-full-89872 \\
  training_data/m1/augmentchess-m1.nnue

bash scripts/verify_m1_nnue_file.sh training_data/m1/augmentchess-m1.nnue
\`\`\`

복구 스크립트는 TensorBoard \`val_loss\` 최저 epoch checkpoint를 선택하고, pinned trainer의 serializer로 \`.nnue\`를 생성한 뒤 serialization round-trip까지 확인한다. Verify 스크립트는 pinned M1 generator에 M1 시작 FEN depth-1 search를 실행시켜 NNUE load 메시지와 \`bestmove\`를 모두 확인한다.

### 3.2 전체 smoke workflow

위 두 단계를 수동으로 분리하지 않고 실행하려면:

\`\`\`bash
bash scripts/run_m1_outcome_smoke.sh
\`\`\`

이 스크립트는 다음을 순서대로 수행한다.

1. 기존 \`.nnue\`를 generator로 preflight한다.
2. load에 실패하면 기존 baseline checkpoint에서 \`.nnue\`를 재생성하고 다시 preflight한다.
3. M1 NNUE self-play train/validation \`.bin\`을 생성한다.
4. 두 packed file을 C++ DataLoader로 preflight하고 \`lambda=0.0\` outcome-only smoke training을 실행한다.
5. 실제로 생성된 run directory를 찾아 inspect 및 checkpoint/serialized target evaluation을 수행한다.

중간 단계가 실패하면 즉시 종료한다. 빈 \`RUN_SMOKE\`를 \`--run-dir ""\`로 넘겨 저장소 전체를 run directory로 오인하는 동작은 허용하지 않는다.

## 4. 실험 순서

### Stage 0 — 기존 packed data의 outcome label 감사

기존 run은 \`lambda=1.0\` search-score fitting 모델이다. 다만 packed data에는 game-result field도 기록되어 있으므로, 수정된 \`scripts/evaluate_m1_nnue_targets.py\`로 다음을 진단한다.

- loss/draw/win label 개수와 비율.
- 현재 checkpoint의 scalar result MSE 및 constant-mean / draw-only baseline.
- prediction calibration.
- 각 piece type 존재 여부에 따른 scalar result MSE.
- 기존 score-target fitting metrics.

이는 기존 모델을 결과 학습 모델로 취급하는 절차가 아니다. 기존 packed label의 상태를 확인하는 감사다.

### Stage 1 — M1 NNUE-driven outcome fine-tuning

첫 결과 기반 round부터 기존 18-type M1 NNUE를 **게임 진행 정책**으로 사용한다. 기존 모델은 과거에 Classical search score를 학습한 checkpoint에서 나온 것이지만, 이번 round에서는 Classical score를 학습 target으로 사용하지 않는다. 해당 NNUE가 실제 \`augmentchess-m1\` 게임을 진행하고, 저장된 모든 position에는 그 게임의 최종 result가 부여된다. 새 training objective는 \`lambda=0.0\`이므로 loss에는 game-result label만 들어간다. 기존 NNUE weight도 초기값으로 불러와 결과 신호로 fine-tune한다.

Train/validation은 같은 opening book을 사용하고 다른 random seed로 독립 게임을 생성한다. 다른 시작 layout은 같은 validation에 섞지 않고 별도의 OOD test로 남긴다.

\`\`\`bash
M1_DATA_DIR=training_data/m1/outcome_r1 \\
DATASET_SEED_TAG=m1-outcome-r1 \\
TRAIN_BOOK=data/m1_train.epd \\
VALIDATION_BOOK=data/m1_train.epd \\
TRAIN_COUNT=1000000 VAL_COUNT=100000 DEPTH=6 \\
SEARCH_USE_NNUE=true \\
SEARCH_EVAL_FILE=training_data/m1/augmentchess-m1.nnue \\
bash scripts/generate_m1_nnue_data.sh

M1_DATA_DIR=training_data/m1/outcome_r1 \\
LAMBDA=0.0 RANDOM_FEN_SKIP=0 \\
RESUME_FROM_NET=training_data/m1/augmentchess-m1.nnue \\
BATCH_SIZE=2048 EPOCH_SIZE=1000000 \\
VALIDATION_SIZE=100000 EPOCHS=5 \\
bash scripts/train_m1_nnue.sh full
\`\`\`

이 규모는 결과 기반 data/loss/serialization/runtime pipeline을 검증하는 첫 실험이다. 최종 모델로 간주하지 않는다. Validation scalar result MSE와 constant-mean baseline, label balance, calibration을 확인한다.

### Stage 2 — M1 NNUE-driven self-play

Stage 1의 모델이 runtime 검증을 통과하면, 해당 네트워크를 고정하여 다음 게임을 생성한다. Train과 validation generation은 같은 frozen network hash를 사용하고 random seed만 분리한다.

\`\`\`bash
M1_DATA_DIR=training_data/m1/outcome_r2 \\
DATASET_SEED_TAG=m1-outcome-r2 \\
TRAIN_BOOK=data/m1_train.epd \\
VALIDATION_BOOK=data/m1_train.epd \\
TRAIN_COUNT=5000000 VAL_COUNT=500000 DEPTH=8 \\
SEARCH_USE_NNUE=true \\
SEARCH_EVAL_FILE=training_data/m1/outcome_r1/augmentchess-m1.nnue \\
bash scripts/generate_m1_nnue_data.sh

M1_DATA_DIR=training_data/m1/outcome_r2 \\
LAMBDA=0.0 RANDOM_FEN_SKIP=0 \\
RESUME_FROM_NET=training_data/m1/outcome_r1/augmentchess-m1.nnue \\
BATCH_SIZE=8192 EPOCH_SIZE=5000000 \\
VALIDATION_SIZE=500000 EPOCHS=5 \\
bash scripts/train_m1_nnue.sh full
\`\`\`

\`RESUME_FROM_NET\`은 이전 .nnue를 pinned serializer의 \`HalfKAv2\` reader로 읽어 trainer \`.pt\` 모델로 변환하고, \`train.py --resume-from-model\`로 초기 weight를 불러온다. \`set_feature_set\`을 통해 \`HalfKAv2\`에서 학습용 \`HalfKAv2^\`로 factorized feature block을 확장한다. 이는 upstream trainer가 지원하는 warm-start 방식이다.

각 round마다 generator가 사용한 NNUE file은 학습이 끝날 때까지 바꾸지 않는다. Train/validation generation 모두 같은 SHA-256의 model을 사용한다. 매 iteration의 .bin, manifest, log, checkpoint, NNUE를 별도 directory에 보존한다.

현재 pinned trainer의 stream은 train/validation 각각 단일 filename을 받는다. 서로 다른 round의 .bin을 임의로 \`cat\`하지 않는다. 장기 replay가 필요하면 여러 파일을 명시적으로 읽는 DataLoader 지원이나 검증된 merge 도구를 별도로 구현한다.

## 5. 결과 검증 기준

Outcome-only run에서 search-score MAE가 낮아지는 것은 주 성공 기준이 아니다. Result metric은 `q ∈ [0,1]`이 scalar expected score `y ∈ {0, 0.5, 1}`를 예측하는 squared error이며, 3-class W/D/L probability를 출력하는 표준 3-class Brier score와는 다르다.

1. Train/validation 양쪽의 loss/draw/win label이 유효하고, 한 결과 class에 과도하게 몰리지 않는가?
2. Validation scalar result MSE가 validation label의 constant-mean predictor보다 낮은가?
3. Calibration bin에서 predicted expected score와 observed expected score가 대체로 일치하는가?
4. 특정 M1 piece type이 포함된 position에서 outcome prediction error가 유난히 큰가?
5. Train/validation이 같은 시작-position distribution 및 같은 frozen generation policy로 생성되었는가?
6. 동일 M1 opening suite에서 Classical baseline 및 이전 NNUE를 상대로 실제 대국 점수/Elo confidence interval이 개선되는가?

result MSE가 낮다는 것은 현재 rollout distribution에서 value prediction이 개선되었다는 뜻이지 Elo 상승을 증명하지 않는다. 모델 승격은 독립 대국 결과를 기준으로 결정한다.

## 6. 파일 및 provenance

각 round는 서로 다른 \`M1_DATA_DIR\`을 사용한다. 예: \`training_data/m1/outcome_r1\`, \`outcome_r2\`.

- Dataset: \`train.bin\`, \`validation.bin\`, \`dataset.sha256\`, \`manifest.txt\`.
- Generation: \`generate_train.log\`, \`generate_validation.log\`.
- Training: \`logs/<run>/run_manifest.txt\`, \`environment.txt\`, \`train.log\`, checkpoint, \`.nnue\`.
- Manifest: generator policy, search network SHA-256, seed tag, opening book, ply/adjudication options.

Git에는 코드·문서·작은 EPD만 저장하고 packed datasets와 checkpoint는 저장하지 않는다. GPU training 및 generator build는 사용자 Docker environment에서 실행하며 GitHub Actions는 사용하지 않는다.



## 7. NNUE 파일 구조 검증

A clean exit from a UCI test that only sends `isready` does **not** prove that the network was loaded. In the pinned engine, `NNUE::verify()` is called when evaluation/search begins, and that is where a failed load is reported. The diagnostic's `nnue_load_only` case is therefore only an initialization probe; its exit status alone is not a pass.

Before investigating allocator behavior further, compare the serialized file's hashes and exact expected byte length against the pinned M1 trainer/engine contract:

```bash
build/variant-nnue-pytorch/env/bin/python \
  scripts/inspect_m1_nnue_binary.py \
  --network training_data/m1/augmentchess-m1.nnue
```

The inspector checks the NNUE format version, top-level architecture hash, feature-transformer hash, all eight FC stack hashes, and exact serialized length. It derives the feature dimensions from the generated trainer schema. A structural pass does not replace a C++ evaluation test, but it localizes a loader failure before changing the engine or rebuilding it.


## 8. Generator와 runtime의 NNUE feature-transformer 용량

이번 dual-binary 진단에서 원인이 확인되었다. .nnue 파일과 runtime 엔진은 정상이며, **기존 generator가 largeboards=no로 빌드되어 M1 NNUE feature-transformer 배열 용량이 부족했다.**

Pinned Fairy-Stockfish 소스의 src/nnue/nnue_feature_transformer.h는 정적 배열 크기를 FeatureSet::Dimensions로 정한다. src/nnue/features/half_ka_v2_variants.h에서 이는 다음과 같다.

~~~cpp
Dimensions = SQUARE_NB * SQUARE_NB * 19
~~~

반면 로더는 현재 variant에서 계산된 동적 크기 FeatureSet::get_dimensions()만큼 feature-transformer parameter를 읽는다. M1의 동적 크기는 다음과 같다.

~~~text
64 king squares * (2 * 18 piece types - 1 king type) * 64 piece squares
= 143,360 features
~~~

빌드별 정적 용량은 다음과 같다.

| Build setting | SQUARE_NB | Static FeatureSet::Dimensions | M1 적합성 |
|---|---:|---:|---|
| largeboards=no | 64 | 77,824 | 불충분 |
| largeboards=yes | 120 | 273,600 | 충분 |

기존 generator는 77,824개짜리 배열에 143,360개 parameter를 읽으려 했다. 이는 배열 경계를 넘어서는 메모리 쓰기이며, generator의 NNUE load 실패 및 기본 allocator에서 관찰된 arena.c:770 assertion과 일치한다. MALLOC_ARENA_MAX=1로 assertion이 사라져도 배열 용량 부족은 해결되지 않는다.

해결은 **generator와 runtime을 모두 largeboards=yes로 빌드**하는 것이다. 이 설정은 컴파일 타임의 최대 내부 배열 용량을 확장할 뿐, variant의 maxFile과 maxRank 설정을 변경하지 않는다. 따라서 M1 실제 게임판은 계속 8×8이다.

Generator 빌드에는 largedata=no도 명시한다. variant-nnue-tools Makefile에서 largedata는 NNUE 보드 용량과 별개로 packed training record 크기를 결정하므로, 이 설정으로 기존 **512-bit M1 record format**을 유지한다.

수정된 scripts/setup_m1_nnue.sh는 generator를 다음과 같이 빌드한다.

~~~bash
make -C "$TOOLS_DIR/src" -j"$JOBS" \
  ARCH="$ARCH" COMP="$COMP" COMPILER="$COMPILER" \
  largeboards=yes largedata=no build
~~~

재빌드 후에는 다음으로 generator 자체에서 network load와 실제 평가를 확인한다.

~~~bash
bash scripts/verify_m1_nnue_file.sh training_data/m1/augmentchess-m1.nnue
~~~

이 검사는 NNUE evaluation using ... enabled와 bestmove를 모두 확인한다. isready만 성공하는 것은 network load의 증거가 아니다.

dual-binary 진단은 여전히 다음 명령으로 실행할 수 있다.

~~~bash
bash scripts/diagnose_m1_engine_runtime.sh training_data/m1/augmentchess-m1.nnue
~~~

- build/variant-nnue-tools/src/stockfish: 학습 데이터 생성용 generator. 수정 후 largeboards=yes, largedata=no.
- engine/src/stockfish: 학습 후 추론용 runtime engine. largeboards=yes.

두 binary가 모두 NNUE search 단계에서 NNUE evaluation using과 bestmove를 출력해야 M1 generator/runtime 호환성 검증이 완료된다.
