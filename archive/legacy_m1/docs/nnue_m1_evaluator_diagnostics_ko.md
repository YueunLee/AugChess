# M1 Classical evaluator / NNUE 진단

> 진단 결과의 해석, 통과 조건 및 다음 실험 결정은 [M1 NNUE 학습·검증·개선 전체 운영 계획](nnue_m1_training_lifecycle_ko.md)을 따른다.

## 실행

M1 engine과 학습된 network가 준비된 저장소 루트에서 실행한다.

    python3 scripts/compare_m1_evaluators.py --depth 6

기본 실행은 다음을 수행한다.

1. data/m1_train.epd와 data/m1_validation.epd의 모든 시작 FEN을 읽는다.
2. 각 시작 FEN에서 seed 20261209로 uniform-random legal-move walkout을 한 번 생성한다.
3. 각 walkout의 12 ply와 24 ply position을 추가한다. 게임이 그 전에 끝나면 가능한 position까지만 추가한다.
4. NNUE를 켠 동일한 engine의 eval trace에서 Classical static evaluation과 NNUE static evaluation을 같은 position에 대해 읽는다.
5. Classical 전용 engine과 NNUE engine을 별도 process로 실행해 같은 position을 depth-limited search한다.
6. 각 position 사이에 ucinewgame을 보내 Transposition Table을 비우고, 두 engine 모두 1 thread를 사용한다.
7. 결과를 training_data/m1/evaluator_comparison_<timestamp>.csv에 저장한다.

옵션 예시:

    python3 scripts/compare_m1_evaluators.py --depth 8
    python3 scripts/compare_m1_evaluators.py --depth 6 --walkouts 0
    python3 scripts/compare_m1_evaluators.py --depth 6 --walkouts 2 --walkout-plies 8,16,24
    python3 scripts/compare_m1_evaluators.py --depth 6 --timeout 300

--walkouts 0은 8개 book FEN만 비교한다. --walkout-plies의 수는 시작 FEN부터 진행한 half-move 수다.

## 결과 해석 및 단위

Fairy-Stockfish Eval::trace의 수치 출력은 v / PawnValueEg이며 pawn 단위다. UCI centipawn은 100 * v / PawnValueEg이므로 trace 수치에 100을 곱해야 cp가 된다. 스크립트는 원래 trace 값도 *_pawns 필드로 보존하고, 환산한 값을 *_cp 필드로 기록한다.

CSV의 정적 평가 필드는 다음과 같다.

- classical_static_white_pawns / classical_static_white_cp: Classical 정적 평가.
- nnue_raw_static_white_pawns / nnue_raw_static_white_cp: NNUE::evaluate(pos, false)의 raw 네트워크 출력.
- nnue_applied_static_white_pawns / nnue_applied_static_white_cp: Eval::trace의 Final evaluation. M1 검색이 실제 사용하는 scaled/adjusted NNUE 정적 평가다.

nnue_raw_minus_classical_static_cp는 raw 네트워크와 Classical 정적 평가의 차이다. 이것은 참고용 비교이지, 이 학습의 직접적인 teacher-target 오차가 아니다.

## 학습 target과 더 직접적인 비교

Pinned variant-nnue-tools의 generate_training_data는 각 position에서 Search::search(pos, depth, 1, ...)를 실행하고 반환된 search_value를 packed record의 score에 저장한다. 현재 데이터 생성은 DEPTH=6이므로 학습 target은 Classical static evaluation이 아니라 **NNUE를 끈 Classical engine의 depth-6 search score**다. Trainer는 이 score를 sigmoid probability space에서 근사한다.

따라서 스크립트는 Classical depth-limited search score를 side-to-move 관점에서 White 관점으로 변환한 뒤, nnue_applied_static_white_cp와의 차이도 기록한다.

- classical_search_white_cp: Classical depth-6 search score를 White 관점으로 변환한 값.
- nnue_applied_static_minus_classical_depth_search_cp: NNUE engine의 실제 적용 정적 평가와 Classical depth-6 search target 간 signed residual.
- absolute_teacher_target_residual_cp: 위 residual의 절댓값.
- absolute_search_gap_cp: Classical engine과 NNUE engine이 각각 depth 6으로 탐색한 최종 UCI score 간 차이. 이는 탐색 경로 차이를 포함하므로 teacher-target fitting error와는 다른 지표다.

정적 NNUE 대 Classical static 차이만으로 학습 성공 여부를 판단하지 않는다. 또한 depth-search target residual 역시 소규모 probe에서의 근사 지표이며, trainer가 계산하는 sigmoid loss와 동일하지 않다.

## 포지션 분포의 한계

기본 walkout은 모든 합법 수 중 uniform random으로 선택하는 coverage probe다. 반면 현재 training-data generator는 random_move_count=8, random_multi_pv=4, random_multi_pv_diff=100, random_move_min_ply=1, random_move_max_ply=32를 사용한다. 즉, 대부분의 진행은 Classical search의 최선 수를 따르고 일부만 상위 4개 후보 중 최선 수에서 100 cp 이내의 수로 무작위 선택한다.

또한 write_min_ply=5이므로 EPD book의 시작 포지션 자체는 training record로 저장되지 않는다. 따라서 기본 24개 비교 포지션은 .bin에서 추출한 held-out validation sample이 아니며, 실제 학습 분포에 대한 일반화 성능을 확정하지 못한다. 그 목적에는 동일 generator 설정으로 독립적인 seed/book에서 생성한 별도 test corpus 또는 실제 .bin의 target-score를 이용한 평가가 필요하다.

Elo/playing strength는 별도의 matched engine match로 측정해야 한다. eval trace가 해당 position을 check 또는 immediate variant end로 판단하면 정적 평가값이 비어 있을 수 있으며, mate search score는 cp residual 집계에서 제외한다.



## 실제 train.bin / validation.bin target 적합도 평가

앞의 UCI 비교는 고정된 소수 포지션에서 엔진 행동을 비교하는 probe다. 학습 자체가 teacher target을 얼마나 근사하는지는 실제 packed dataset의 score와 모델 출력으로 직접 측정하는 편이 더 적절하다.

이번 run의 checkpoint와 직렬화된 .nnue를 모두 평가하려면 다음을 실행한다.

    RUN=training_data/m1/logs/20261209-150546-full-89872
    PYTHON=build/variant-nnue-pytorch/env/bin/python
    "$PYTHON" scripts/evaluate_m1_nnue_targets.py \
      --run-dir "$RUN" \
      --train-limit 1000000 \
      --validation-limit 100000 \
      --model checkpoint

스크립트는 다음 네 결과를 출력한다.

- checkpoint on train.bin
- serialized_nnue on train.bin
- checkpoint on validation.bin
- serialized_nnue on validation.bin

Checkpoint는 training feature set HalfKAv2^로, 직렬화된 .nnue는 coalesced real features인 HalfKAv2로 각각 DataLoader를 구성한다. 따라서 두 모델에 서로 다른 feature index layout을 잘못 전달하지 않는다.

--model checkpoint는 checkpoint만 평가해 중복된 serialized NNUE forward pass를 생략한다. 직렬화 차이까지 다시 확인하려면 --model both를 사용한다.

이 진단에서는 random_fen_skipping=0을 기본으로 사용한다. C++ DataLoader의 random skipping은 std::random_device로 seed되므로, skip을 켜면 checkpoint와 serialized NNUE가 서로 다른 표본을 볼 수 있다. skip을 끄면 두 모델이 동일한 파일 순서의 동일한 position을 평가한다. 기본 filtered 설정은 trainer와 동일하게 유지한다.

출력 지표:

- objective_mse: trainer의 lambda=1 loss와 동일한 sigmoid probability-space MSE.
- zero_prediction_baseline_mse: 항상 score 0, 즉 q=0.5를 예측하는 기준선.
- objective_reduction_pct: 기준선 대비 objective MSE 감소율.
- score_MAE/RMSE/bias 및 p95: sigmoid를 역변환해 teacher score scale로 복원한 뒤 UCI centipawn으로 환산한 오차.
- score_correlation: 복원한 예측 score와 target score의 상관계수.

이 결과는 실제 .bin의 target fit을 직접 측정한다. 특히 validation의 objective_mse가 zero-prediction baseline보다 얼마나 낮은지, train과 validation 사이의 격차가 얼마나 큰지, checkpoint와 serialized_nnue 사이에 양자화로 인한 차이가 있는지를 확인한다. 이것은 Elo 측정은 아니지만, 무작위 walkout probe보다 학습 일반화 여부를 판단하기에 더 직접적인 진단이다.

train-limit은 계산량을 조절한다. baseline 감사에서는 train 1M과 validation 100k 전체를 평가했다. 최신 버전은 추가로 HalfKAv2 real feature index를 해석해 18개 기물 유형 각각에 대해 출현 record 수/비율, 출현 시 평균 개수, 해당 유형이 있는 position subset의 objective MSE와 score MAE를 출력한다. 이 유형별 strata는 중첩되므로 인과적 piece value 지표는 아니다.

Pinned C++ DataLoader의 정확한 PSQT/layer-stack bucket 계산은 clamp((pieceCount - 1) * 8 / 36, 0, 7)이다. M1에는 pocket이 없으므로 bucket 0..7은 각각 보드 위 기물 2–5, 6–9, 10–14, 15–18, 19–23, 24–27, 28–32, 33–36개에 해당한다. 업데이트된 스크립트는 복원한 18개 유형의 개수를 합산한 뒤 이 공식으로 bucket을 재계산하고, DataLoader가 제공한 bucket과 모든 record에서 일치하는지 확인한다. 일치하지 않으면 feature layout decode 오류로 중단한다.

## Trainer loss의 단위

Pinned variant-nnue-pytorch trainer는 raw centipawn MSE를 계산하지 않는다. model.py의 step_()에서

    p = sigmoid(score / 410)
    q = sigmoid(nnue_output * 600 / 361)
    loss_eval = mean((p - q)^2)
    loss_result = mean((q - outcome)^2)
    loss = lambda * loss_eval + (1 - lambda) * loss_result

를 사용한다. 기본 lambda=1.0이면 loss=loss_eval이므로 검색 평가 target을 sigmoid probability space에서 근사한다. 따라서 val_loss=0.0279를 centipawn 오차로 직접 변환하거나, train loss와 validation loss만으로 Elo 또는 playing strength를 추론해서는 안 된다.

이번 M1 run에서 train / validation draw-rate 차이는 lambda=1.0일 때 draw outcome을 loss에 직접 섞는다는 뜻이 아니다. 다만 각 book에서 생성된 position 분포가 서로 다를 수 있다는 진단 신호이므로, 평가 비교 결과와 함께 해석한다.
