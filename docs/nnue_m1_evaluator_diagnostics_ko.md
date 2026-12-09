# M1 Classical evaluator / NNUE 진단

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

## 결과 해석

CSV에는 두 종류의 비교가 별도로 기록된다.

- classical_static_white_cp, nnue_static_white_cp: NNUE 활성화 상태의 Fairy-Stockfish eval trace가 한 position에서 직접 출력한 두 정적 평가값이다. 둘 다 White 관점 centipawn이다. nnue_minus_classical_static_cp가 정적 평가 함수 자체의 차이다.
- classical_score, nnue_score: 각각 별도 process에서 수행한 depth-limited search의 UCI score다. 같은 FEN의 side-to-move 관점 centipawn이며, nnue_minus_classical_search_cp가 탐색 결과 차이다.

정적 평가 차이가 NNUE가 Classical evaluator를 얼마나 직접적으로 근사하는지 확인하는 데 더 적절하다. Search score와 best move는 평가 함수 차이가 탐색 경로에 미치는 영향을 보여주지만, 이것만으로 strength를 판정할 수는 없다.

Random walkout positions는 합법 수로 만든 재현 가능한 coverage probes다. train.bin 또는 validation.bin에서 실제 추출한 샘플이라고 간주하면 안 된다. 실력 비교(Elo)는 별도의 matched engine match로 수행해야 한다.

eval trace가 해당 position을 check 또는 immediate variant end로 판단하면 정적 평가값이 비어 있을 수 있다.

## Trainer loss의 단위

Pinned variant-nnue-pytorch trainer는 raw centipawn MSE를 계산하지 않는다. model.py의 step_()에서

    p = sigmoid(score / 410)
    q = sigmoid(nnue_output * 600 / 361)
    loss_eval = mean((p - q)^2)
    loss_result = mean((q - outcome)^2)
    loss = lambda * loss_eval + (1 - lambda) * loss_result

를 사용한다. 기본 lambda=1.0이면 loss=loss_eval이므로 검색 평가 target을 sigmoid probability space에서 근사한다. 따라서 val_loss=0.0279를 centipawn 오차로 직접 변환하거나, train loss와 validation loss만으로 Elo 또는 playing strength를 추론해서는 안 된다.

이번 M1 run에서 train / validation draw-rate 차이는 lambda=1.0일 때 draw outcome을 loss에 직접 섞는다는 뜻이 아니다. 다만 각 book에서 생성된 position 분포가 서로 다를 수 있다는 진단 신호이므로, 평가 비교 결과와 함께 해석한다.
