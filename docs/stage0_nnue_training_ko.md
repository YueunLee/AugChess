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

Stage 0은 Gen0부터 Gen5까지 총 6세대를 순차 학습한다. 모든 세대에서 **lambda=0.5**를 고정한다.

~~~bash
# 전체 Gen0..Gen5 흐름을 소규모로 점검
bash scripts/run_stage0_training_pipeline.sh smoke

# 검증 후 full 실행
bash scripts/run_stage0_training_pipeline.sh full
~~~

| 세대 | 데이터 생성 시 탐색 평가기 | 초기 가중치 | Lambda |
|---|---|---|---:|
| Gen0 | NNUE 비활성화, classical search | scratch | **0.5** |
| Gen1 | Gen0 NNUE | Gen0 NNUE | **0.5** |
| Gen2 | Gen1 NNUE | Gen1 NNUE | **0.5** |
| Gen3 | Gen2 NNUE | Gen2 NNUE | **0.5** |
| Gen4 | Gen3 NNUE | Gen3 NNUE | **0.5** |
| Gen5 | Gen4 NNUE | Gen4 NNUE | **0.5** |

### 시작 레이아웃 분포

이전의 고정 8/6/2 배치 및 진영별 각 기물 1개 제약을 제거했다. 새로운 레이아웃 생성기는 각 진영에 대해 다음 조건을 사용한다.

- King은 정확히 1개이며 back rank에 둔다.
- Pawn은 2~8개이며 각 진영의 home pawn rank에 둔다.
- 진영별 전체 기물 수는 King을 포함해 12~16개다.
- 나머지 비왕·비폰 기물은 14개 타입에서 복원추출하므로 같은 타입이 여러 개 존재할 수 있다.
- 나머지 기물은 각 진영의 4개 home rank 안에서 무작위 배치한다.
- 양측 합계는 최대 32개이므로 Stage 0 NNUE의 max_pieces=32를 넘지 않는다.

각 레이아웃 family는 원래 배치/좌우 반전 × White/Black 선공으로 4개 시작 FEN을 제공한다. 좌우 반전은 새로운 레이아웃 family로 세지 않는다.

Full 기본값은 세대별 Train 256개 layout family(1,024 FEN)와 run 전체에서 고정하는 Validation 64개 family(256 FEN)다. Train layout은 세대마다 새 난수 seed로 생성한다. Validation layout은 한 번 생성한 뒤 Gen0–Gen5에서 동일하게 재사용한다. Train과 Validation의 family 중복은 좌우 반전 및 색상/상하 대칭까지 정규화하여 검사한다.

EPD book은 generator 시작 시 한 번 메모리에 읽어 섞고, 게임 시작마다 다음 FEN을 순환해서 선택한다. 각 FEN은 여러 게임의 시작점으로 재사용된다. 따라서 500만 개 데이터는 FEN별로 균등하게 나눈 데이터가 아니라, book을 순환하면서 생성된 게임들에서 저장 조건을 통과한 포지션을 누적한 것이다.

### Train 및 Validation 데이터

| 구분 | Gen0 | Gen1–Gen5 |
|---|---:|---:|
| Train positions | 2,000,000 | 5,000,000 |
| Validation positions | 200,000 | 500,000 |
| Search depth | 8 (smoke는 4) | 8 (smoke는 4) |
| Generator threads | 20 기본값, 40 비교 | 20 기본값, 40 비교 |
| Generator Hash | 1GB 기본값 | 1GB 기본값 |
| Random move count | 최대 8 | 최대 8 |
| Random MultiPV count | 4 | 4 |
| Random MultiPV depth | teacher depth와 동일한 기본값; 별도 sweep 가능 | teacher depth와 동일한 기본값; 별도 sweep 가능 |
| MultiPV 후보 허용 차이 | 100 cp | 100 cp |

Train은 해당 세대에서 새로 생성한 Train book으로 생성한다. Validation은 고정된 별도 Validation book으로 생성한다. 데이터 생성 seed는 세대별로 분리하며, 각 포지션에는 탐색 점수와 게임 종료 결과가 저장된다.

LAYOUT_SPLIT_MODE=disjoint 검사를 통해 두 book에 동일한 시작 레이아웃 family가 없음을 확인한 뒤 generator를 실행한다. Validation은 optimizer의 gradient update에 사용하지 않는다.

OOD 데이터셋은 별도로 생성하지 않는다. 기존 OOD 역할을 Validation이 맡되, Validation이 Train과 다른 시작 레이아웃에서 생성되도록 바뀌었다. OOD Train 1개 및 OOD Validation 50만 개를 별도 생성하던 중복 작업은 제거했다.

### Checkpoint 및 Validation 평가

각 세대는 5 epochs 학습한다. Checkpoint 선택은 validation loss 최솟값이 아니라 **마지막 epoch checkpoint**를 사용한다.

학습 중에는 Lightning의 Validation loop를 비활성화하여 5 epochs 동안 같은 50만 개 Validation 데이터를 반복해서 읽지 않는다. 학습 완료 후 직렬화된 최종 NNUE를 고정된 Validation 데이터에 한 번 평가하고, 결과를 heldout_validation_metrics.log에 저장한다.

이 평가에는 score MAE/RMSE, score correlation, result MSE, outcome MAE/log loss, calibration 및 piece-type/bucket별 진단이 포함된다. 이 결과는 진단 전용이다. 모델의 gradient, checkpoint 선택, 세대 승격 및 조기 종료에는 영향을 주지 않는다. 따라서 모든 정상 완료 세대는 다음 세대의 teacher와 초기 가중치로 전달된다.

### 데이터 생성 profiling 및 최적화

Generator 설정은 다음 환경변수로 제어한다.

| 환경변수 | 기본값 | 설명 |
|---|---:|---|
| `GENERATOR_THREADS` | 20 | worker 수. 사용자 환경은 물리 코어 20개 / SMT 논리 CPU 40개이므로 20과 40을 비교한다. |
| `GENERATOR_HASH_MB` | 1024 | Fairy-Stockfish transposition table 크기(MB). |
| `RANDOM_MULTIPV_DEPTH` | `DEPTH` | 무작위 수 후보를 검색하는 깊이. Teacher depth보다 낮게 설정할 수 있다. |
| `RANDOM_MULTIPV_COUNT` | 4 | 무작위 후보 수 |
| `RANDOM_MULTIPV_DIFF` | 100 | 최선 후보와 허용할 점수 차이(cp) |
| `RANDOM_MOVE_COUNT` | 8 | 게임에서 무작위 후보 선택을 적용할 ply 수 |

새로운 설정을 반영한 run은 pipeline schema 3을 사용한다. Generator threads, Hash, teacher depth, Random MultiPV depth/count/diff가 summary 및 세대 manifest에 기록된다. 기존 schema 2 run은 schema 3 파이프라인에서 재개하지 않고 새 run ID를 사용한다.

실험 간 데이터 분포를 통제하려면 서로 다른 run에 동일한 `STAGE0_EXPERIMENT_SEED_TAG`를 지정한다. 그러면 Train/Validation layout seed와 generation별 generator seed를 맞출 수 있다. 각 run의 데이터와 모델 출력 경로는 분리된다. Search depth나 worker 수가 달라지는 경우 게임 trajectory가 완전히 동일해지는 것은 아니지만, 시작 레이아웃 차이로 인한 비교 오차를 줄인다.

#### Generator benchmark

**이 benchmark는 Gen0–Gen5 학습 파이프라인을 실행하지 않는다.** 독립적으로 `generate_training_data` 명령만 실행하며, NNUE 학습·validation 학습·세대 전달은 수행하지 않는다.

기본 실행은 10,000개 포지션을 한 번 생성하는 smoke benchmark다.

~~~bash
export BENCH_BOOK="$(find training_data/stage0/layout_books -type f -path '*/gen*/train.epd' | head -n 1)"
test -n "$BENCH_BOOK" || { echo "No existing Stage0 train EPD book found." >&2; exit 1; }
BENCH_BOOK="$BENCH_BOOK" BENCH_COUNT=10000 bash scripts/benchmark_stage0_generator.sh smoke
~~~

위 명령은 `layout_books` 아래에서 기존 Train EPD book을 하나 찾아 `BENCH_BOOK`으로 export한다. 원하는 book을 명시하려면 `export BENCH_BOOK=<실제 EPD 경로>`로 바꾸면 된다. 실행 결과는 `training_data/stage0/benchmarks/<run_id>/`에 저장되며, `resource_info.txt`, `results.tsv`, trial별 `generator.log`, 생성된 packed positions 파일을 포함한다.

Smoke가 정상 완료된 뒤에만 짧은 resource 비교를 실행한다. 기본값은 총 4회, 각 10,000개 포지션이다.

~~~bash
# 20 worker / 1GB Hash 기준 smoke
BENCH_COUNT=10000 bash scripts/benchmark_stage0_generator.sh smoke

# worker 8/20/40을 각각 1GB Hash로 비교하고,
# 20 worker에서 16MB Hash와도 한 번 비교
BENCH_COUNT=10000 bash scripts/benchmark_stage0_generator.sh resources
~~~

필요하면 `BENCH_THREADS`, `BENCH_HASH_MB`, `BENCH_COMPARE_HASH_MB`, `BENCH_SELECTED_THREADS`로 실험값을 바꾼다. 예를 들어 20 worker / 1GB Hash만 확인하려면 smoke 명령만 실행하면 된다. 첫 실행부터 2GB Hash를 할당하지 않는다.

`results.tsv`에는 positions/sec, wall time, peak RSS, CPU utilization, trial seed가 저장된다. `resource_info.txt`에는 CPU affinity, cgroup v1/v2 CPU quota/cpuset 및 memory limit이 기록된다. 필요할 때만 `BENCH_NUMA_MODE=interleave`로 별도 비교한다.

#### Random MultiPV 후보 수 4 대 2 비교

현재 resource benchmark 결과를 바탕으로 다음 실험은 Random MultiPV 후보 수만 4와 2로 바꾼다. 아래 값은 모두 고정한다.

| 설정 | 값 |
|---|---:|
| Teacher depth | 8 |
| Random MultiPV depth | 8 (teacher depth와 동일) |
| Threads | 20 |
| Hash | 1,024 MB |
| Random move count | 8 |
| MultiPV score window | 100 cp |
| Positions per trial | 20,000 |
| Paired repetitions | 3 |

MultiPV depth를 teacher depth와 같게 유지하는 이유는 별도 MultiPV search를 추가하지 않고 teacher Root search에 통합된 MultiPV를 재사용하기 위해서다. 이 조건이 깨지면 후보 수 차이 외에 추가 탐색 비용까지 달라져 비교가 공정하지 않다.

다음 명령은 후보 수 4와 2를 각각 세 번 측정한다. 전체 6회, 총 120,000 positions이며 Gen0–Gen5 학습은 하지 않는다. 실행 순서는 4→2, 2→4, 4→2로 교차시켜 순서 효과를 줄인다. 각 pair 내에서는 동일 seed를 사용하고, pair가 바뀔 때 seed를 바꾼다.

~~~bash
# BENCH_BOOK은 위에서 지정한 실제 Stage0 Train EPD book을 그대로 사용한다.
BENCH_COUNT=20000 BENCH_MULTIPV_REPEATS=3 \
  bash scripts/benchmark_stage0_generator.sh multipv
~~~

결과는 동일한 benchmark run directory의 `results.tsv`와 `multipv_pair*_n*/generator.log`에 저장된다. `results.tsv`의 `random_multipv_count`와 `seed`로 pair를 맞춰 비교한다. 각 로그에서는 `root_search_integrated_multipv_detail`의 시간과 호출 수, `multipv_reused_calls`를 확인한다.

##### 2026-12-14 측정 결과

실제 3회 paired benchmark(각 20,000 positions, classical evaluator) 결과는 다음과 같다.

| Pair | MultiPV 4 (positions/s) | MultiPV 2 (positions/s) | MultiPV 2 개선 |
|---|---:|---:|---:|
| 1 | 444.05 | 521.78 | +17.50% |
| 2 | 438.12 | 531.63 | +21.34% |
| 3 | 444.84 | 550.21 | +23.69% |
| 평균 | 442.34 | 534.54 | +20.84% |

평균 wall time은 MultiPV 4에서 45.22초, MultiPV 2에서 37.43초였다. 통합 MultiPV Root search의 호출당 평균 worker time은 228.52 ms에서 112.59 ms로 약 50.73% 감소했다. 반면 일반 Root search의 호출당 시간은 거의 동일했고, 별도 MultiPV search는 양쪽 모두 0회였다. 따라서 처리량 향상은 integrated MultiPV search 비용 감소와 일치한다.

각 pair 내에서 MultiPV 4/2의 PRNG seed는 동일했고, 생성된 72-byte record 파일의 크기는 모두 정확히 20,000 × 72 bytes였다. 최대 RSS는 약 2.68 GB로 두 후보 설정 간 사실상 같았다.

이 실험은 generator 처리량만 비교한다. 후보 수를 4에서 2로 낮추면 random move 선택지가 줄어들어 trajectory 및 position 분포가 달라진다. 따라서 이 측정만으로 production 기본값을 2로 변경하지 않는다. 현재 기본값은 4로 유지하고, 후보 수 2를 채택하려면 별도의 position/move diversity 및 held-out validation 비교가 필요하다.

#### 최종 통합 benchmark: 한 번의 실행으로 남은 항목 측정

Gen0은 이전 세대 NNUE가 없으므로 Classical evaluator를 사용하고, Gen1은 Gen0 NNUE, Gen2는 Gen1 NNUE처럼 각 세대가 직전 세대의 네트워크를 사용한다. 따라서 Gen0 NNUE 한 개로 MultiPV 4/2를 다시 비교하는 실험은 하지 않는다.

나머지 최종 측정은 아래 단일 명령으로 수행한다.

~~~bash
# 최신 최적화 branch 반영
git fetch origin stage0-generator-optimization-20261214
git switch stage0-generator-optimization-20261214 2>/dev/null \
  || git switch -c stage0-generator-optimization-20261214 --track origin/stage0-generator-optimization-20261214
git pull --ff-only origin stage0-generator-optimization-20261214

# 23개 Stage 0 테스트가 모두 통과하는지 확인
git rev-parse HEAD
# 위 출력이 최종 benchmark branch HEAD와 일치하는지 확인한 뒤 진행한다.
python3 -m unittest discover -s tests/nnue -p 'test_stage0_*.py' -v

# 남은 최종 benchmark를 한 번에 실행
bash scripts/benchmark_stage0_final.sh
~~~

스크립트는 Train EPD book과 그 book의 generation에서 실제 사용되는 부모 세대 NNUE를 자동으로 찾는다. 예를 들어 `gen5/train.epd`를 선택하면 같은 run의 `gen4-data/augmentchess-stage0.nnue`를 우선 사용한다. 대응 네트워크가 없으면 같은 run의 가장 가까운 이전 네트워크, 전체에서 가장 최신인 부모 네트워크, canonical network 순서로 fallback하며 실제 선택한 세대·선택 방식(`nnue_evaluator_match`)·SHA-256을 기록한다. 자동 탐색이 불가능하면 다음처럼 네트워크 경로만 명시한다.

~~~bash
STAGE0_FINAL_BENCH_EVAL_NET=training_data/stage0/iterative/<run_id>/gen0-data/augmentchess-stage0.nnue \
bash scripts/benchmark_stage0_final.sh
~~~

실험 내용은 다음과 같다.

| 단계 | evaluator | 비교 | 반복 |
|---|---|---|---:|
| Worker/Hash | 선택된 부모 generation의 NNUE | 20/1GB 기준, 40/1GB, 20/16MB | 3회 |
| Teacher depth 처리량 | Classical (Gen0) | depth 8 대 6, MultiPV depth도 동일 | 각 3 pair |
| Teacher depth 처리량 | 선택된 부모 generation의 NNUE | depth 8 대 6, MultiPV depth도 동일 | 각 3 pair |
| Fixed-SFEN teacher fidelity | Classical 및 Gen0 NNUE | 64개 FEN × MultiPV 1/4 × depth 8/6 | 512 searches |
| MultiPV 데이터 품질 | 기존 MultiPV 4/2 산출물 | 중복률, 기물 수/타입, score, W/D/L 분포, 공통 position의 bestmove/score/result 일치율 | 기존 6개 파일 재사용 |

Generator 처리량 비교는 20,000 positions/trial 기준 총 15회(300,000 positions)다. MultiPV 4/2 데이터가 기존 benchmark 경로에 없을 때만 데이터 품질 분석용 6회(추가 120,000 positions)를 먼저 생성한다.

Teacher depth 비교에서는 Random MultiPV depth를 해당 teacher depth와 동일하게 설정한다. 따라서 depth 8에서는 MultiPV 8, depth 6에서는 MultiPV 6이 Root search에 통합되며, 별도 MultiPV search가 추가되지 않는다. Depth 8/6의 generator 처리량은 Classical(Gen0)와 선택된 부모 generation NNUE를 따로 비교한다. Fixed-SFEN fidelity는 동일한 64개 보드 상태 각각에 대해 MultiPV 1과 4를 따로 설정하고, 두 depth의 score MAE/RMSE, correlation, best-move agreement를 계산한다. 두 MultiPV 모드 및 두 evaluator를 합쳐 총 512회 검색한다.

Worker/Hash 실험은 선택한 EPD book과 generation이 일치하는 부모 네트워크를 사용한다. 예를 들어 Gen5 book이면 Gen4 NNUE를 사용한다. 다른 세대의 개별 네트워크마다 처리량을 다시 측정하지는 않으므로, 이 결과는 해당 부모 네트워크를 사용한 대표 측정으로 해석한다.

최종 실행은 데이터 생성 및 탐색 benchmark만 수행한다. Gen0–Gen5 NNUE 학습, checkpoint 생성, validation 학습 또는 세대 전달은 하지 않는다.

모든 결과는 `training_data/stage0/final_benchmarks/<run_id>/` 아래에 모인다.

- `data_quality/data_quality.json`: MultiPV 4/2의 기존 데이터 품질 비교
- `fixed_depth/fixed_depth_summary.json`: 동일 FEN의 depth 6/8 teacher fidelity
- `generator/nnue-resources/results.tsv`: NNUE evaluator worker/hash 비교
- `generator/depth-classical/results.tsv`: Gen0 Classical depth 비교
- `generator/depth-nnue/results.tsv`: Gen1-like NNUE depth 비교
- `final_benchmark.log`, `run_manifest.txt`: 실행 로그 및 선택한 evaluator/book의 hash 정보


Pinned variant-nnue-tools의 MultiPV 1 Root search는 비최선 루트 후보 대부분에 대해 `RootMove::score`를 `-VALUE_INFINITE`로 둔다. 따라서 이를 상위 후보 점수로 바로 재활용하는 방식은 올바르지 않으며 적용하지 않는다. 후보 집합을 정확히 얻으려면 별도의 MultiPV search가 필요하다.

Pinned variant-nnue-tools에 Stage 0 patch를 적용한다. Stage 0 설정에서 무작위 수를 선택하는 ply의 random_multi_pv_depth와 target search depth가 같으면, root search를 MultiPV 4로 한 번 수행하고 그 rootMoves를 target score와 random move 선택에 함께 사용한다. 기존 구현처럼 같은 포지션에서 MultiPV 1 탐색 후 MultiPV 4 탐색을 중복 수행하지 않는다. 이때 해당 ply의 탐색 타깃은 기존 MultiPV 1 결과가 아니라 MultiPV 4 탐색의 최선 PV 점수가 된다. 탐색 비용을 줄이는 대신 이들 포지션의 teacher score가 기존 생성 방식과 조금 달라질 수 있는 의도적인 변경이다.

Generator는 eval probe, qsearch, root search, fallback MultiPV 및 SFEN 출력에 소요된 aggregate worker-thread time과 호출 횟수를 [stage0-profile] 로그로 출력한다. Root search 시간은 일반 MultiPV 1 검색과 Root search에 통합된 MultiPV 검색의 하위 집계도 별도로 출력한다. Worker 여러 개의 시간을 합산하므로 이 시간 합계는 실제 wall-clock 시간보다 클 수 있다. 파일 flush 시간은 별도의 wall-clock 값으로 출력한다. 또한 중복·체크·NNUE 미지원 포지션을 제외한 뒤 eval/qsearch 차이 필터까지 도달한 포지션 수와, 그중 eval_diff_limit에서 거부된 포지션 수를 기록한다. 이를 통해 eval_diff_limit=64000 필터가 실질적으로 데이터를 얼마나 제거하는지 확인할 수 있다. 측정 범위 밖의 게임 제어 비용도 있으므로 비율은 전체 wall time의 완전한 분해가 아니라 계측된 구간 사이의 상대 비중이다.

무작위 수를 선택하는 ply에서는 MultiPV 4 탐색의 최선 PV 점수를 데이터 타깃으로 사용한다. 따라서 이 포지션의 teacher score는 기존 MultiPV 1 탐색 점수와 조금 달라질 수 있다. 이는 동일 포지션의 MultiPV 1 + MultiPV 4 중복 탐색을 없애기 위한 의도적인 trade-off다. 실제 전체 성능 향상률은 사용자 환경에서 새 generator를 실행해 기존 처리량과 비교해야 한다.

### 실행 결과 보존 및 재개

각 run은 별도 디렉터리에 보존한다.

~~~text
training_data/stage0/iterative_runs/<run_id>/
training_data/stage0/iterative/<run_id>/gen0-data/ ... gen5-data/
training_data/stage0/layout_books/<run_id>/validation/
training_data/stage0/layout_books/<run_id>/gen0/ ... gen5/
~~~

각 세대의 manifest에는 부모 네트워크 경로와 SHA-256, 데이터 생성 시 사용한 evaluator와 hash, Train/Validation book 경로와 hash, 데이터 수, 최종 네트워크 hash를 기록한다. Validation book은 해당 run 전체에서 고정되고, Train book은 세대별로 새로 생성된다.

Gen5 완료 후 최종 네트워크를 training_data/stage0/augmentchess-stage0.nnue에 복사한다. 이전 pipeline schema로 시작한 run은 새로운 schema로 재개할 수 없으므로, 개선된 파이프라인에는 새 run ID를 사용한다.

~~~bash
# 새 기준 run: 물리 코어 20 worker / 1GB Hash / teacher 및 MultiPV depth 8
GENERATOR_THREADS=20 GENERATOR_HASH_MB=1024 bash scripts/run_stage0_training_pipeline.sh full

# Teacher depth 8과 6 비교: 동일한 paired seed를 사용
STAGE0_RUN_STAMP=depth8 STAGE0_EXPERIMENT_SEED_TAG=depth-ab DEPTH=8 bash scripts/run_stage0_training_pipeline.sh full
STAGE0_RUN_STAMP=depth6 STAGE0_EXPERIMENT_SEED_TAG=depth-ab DEPTH=6 bash scripts/run_stage0_training_pipeline.sh full

# Train 5M과 2M 비교: Gen0 및 Gen1–Gen5의 epoch size도 train count와 일치시킴
STAGE0_RUN_STAMP=data5m STAGE0_EXPERIMENT_SEED_TAG=data-ab GEN0_TRAIN_COUNT=5000000 GEN0_EPOCH_SIZE=5000000 GEN_TRAIN_COUNT=5000000 GEN_EPOCH_SIZE=5000000 bash scripts/run_stage0_training_pipeline.sh full
STAGE0_RUN_STAMP=data2m STAGE0_EXPERIMENT_SEED_TAG=data-ab GEN0_TRAIN_COUNT=2000000 GEN0_EPOCH_SIZE=2000000 GEN_TRAIN_COUNT=2000000 GEN_EPOCH_SIZE=2000000 bash scripts/run_stage0_training_pipeline.sh full

# Validation 200k vs 500k 비교는 Train 규모를 고정하고 Validation 수만 변경
STAGE0_RUN_STAMP=val500k STAGE0_EXPERIMENT_SEED_TAG=val-ab GEN0_VAL_COUNT=500000 GEN_VAL_COUNT=500000 bash scripts/run_stage0_training_pipeline.sh full
STAGE0_RUN_STAMP=val200k STAGE0_EXPERIMENT_SEED_TAG=val-ab GEN0_VAL_COUNT=200000 GEN_VAL_COUNT=200000 bash scripts/run_stage0_training_pipeline.sh full

# Random MultiPV만 depth 4로 낮추는 별도 paired run
STAGE0_RUN_STAMP=multipv4 STAGE0_EXPERIMENT_SEED_TAG=multipv-ab RANDOM_MULTIPV_DEPTH=4 bash scripts/run_stage0_training_pipeline.sh full

# schema 3 run 재개: 원래 사용한 동일한 설정 및 experiment seed tag를 지정
STAGE0_ITERATIVE_RUN_ID=<run_id> GENERATOR_THREADS=20 GENERATOR_HASH_MB=1024 bash scripts/run_stage0_training_pipeline.sh full
~~~


## 학습 후 추가 fine-tuning

학습 결과를 다시 학습할 때는 Stage 0 전용 data/training script를 사용한다. 현재 network를 teacher evaluator로 사용하려면:

~~~bash
STAGE0_DATA_DIR=training_data/stage0/retrain_data TRAIN_BOOK=training_data/stage0/layout_books/<run_id>/gen5/train.epd VALIDATION_BOOK=training_data/stage0/layout_books/<run_id>/validation/validation.epd LAYOUT_SPLIT_MODE=disjoint SEARCH_USE_NNUE=true SEARCH_EVAL_FILE=training_data/stage0/augmentchess-stage0.nnue bash scripts/generate_stage0_nnue_data.sh

STAGE0_DATA_DIR=training_data/stage0/retrain_data LAMBDA=0.5 RESUME_FROM_NET=training_data/stage0/augmentchess-stage0.nnue bash scripts/train_stage0_nnue.sh full
~~~

재학습 결과는 지정한 `STAGE0_DATA_DIR`에 별도로 생성되며, 성공적으로 검증한 뒤 canonical network 경로에 배치한다. M1 config와 M1 roster는 변경하지 않는다.
