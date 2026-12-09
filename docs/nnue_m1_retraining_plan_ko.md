# M1 NNUE 재학습 프로토콜

## 기존 모델 판정

기존 네트워크는 표준 체스용 네트워크가 아니라 augmentchess-m1의 8x8 보드와 18개 piece type에 맞는 feature layout으로 M1 position에서 학습한 M1 전용 네트워크다. 다만 기존 objective는 게임 결과가 아니라 Use NNUE=false인 Classical Fairy-Stockfish depth-6 search score를 모방하는 lambda=1.0 distillation이었다. 그러므로 M1 전용 모델이지만 M1 NNUE self-play outcome 학습 모델은 아니다.

기존 baseline run은 run_manifest와 전체 실행 설정이 없어 재현 가능한 lineage가 불완전하다. 이전 outcome smoke는 train/validation에 동일 opening book이 사용되어 layout leakage가 있었고, 20,000개 train 중 4,096개만 학습하며 5,000개 validation 중 1,024개만 평가했다. smoke는 실행 및 serialization 확인으로만 간주하고 모델 성능 근거에서 제외한다.

## 고정 모델

- Variant: augmentchess-m1, 8x8.
- Piece types: 표준 6종 + M1 추가 12종 = 18종.
- Trainer feature: HalfKAv2^; runtime: HalfKAv2.
- Feature dimension: 143,360 real + 2,304 virtual.
- Architecture: L1=512, L2=16, L3=32, PSQT buckets=8.
- Pinned engine/tools/trainer revisions 및 512-bit packed record.
- Generator/runtime build: largeboards=yes, largedata=no.

## 재학습 절차

한 번의 실행으로 다음 두 단계를 수행한다.

### Stage 1: M1 bootstrap from random initialization

1. data/m1_train.epd에서 Use NNUE=false인 Classical M1 search로 train records를 생성한다.
2. Stage 1 내부 validation은 data/m1_train.epd의 같은 layout family에서 별도 seed로 생성한다. 최종 held-out book은 이 단계에서 사용하지 않는다.
3. Stage 1 내부 train/validation은 같은 family임을 manifest에 명시한다. 최종 held-out book은 Stage 1 checkpoint 선택에 사용하지 않는다.
4. RESUME_FROM_NET 없이 무작위 초기화에서 lambda=1.0으로 학습한다.
5. validation-best checkpoint를 serialize하고 M1 runtime engine load/search를 검사한다.

기본값은 train 1,000,000 / validation 100,000 records, depth 6, batch 2,048, 5 epochs다. Epoch size와 validation size는 각 split 전체 크기로 설정한다.

### Stage 2: M1-NNUE self-play outcome training

1. Stage 1 bootstrap network를 고정하고 SHA-256을 기록한다.
2. train과 validation 데이터 생성에 정확히 같은 bootstrap EvalFile과 Use NNUE=true를 사용한다.
3. Train/validation은 서로 다른 layout family의 EPD book 및 독립 seed tag를 사용한다. 이 held-out layout은 Stage 1의 데이터 생성과 checkpoint 선택에서 제외된다.
4. 학습 전 bootstrap 모델을 새 outcome train/validation 데이터 전체에서 평가한다.
5. 동일 bootstrap weight에서 lambda=0.0으로 fine-tune한다. 이 objective는 game-result label만 사용한다.
6. candidate checkpoint 및 serialized network를 동일한 전체 validation.bin에서 bootstrap 및 constant-mean baseline과 비교한다.

기본값은 outcome train 1,000,000 / validation 100,000 records, depth 6, batch 2,048, 5 epochs다.

## 승격 기준

Outcome model은 validation outcome MSE가 동일한 held-out records에서 측정한 frozen bootstrap baseline 및 constant-mean baseline보다 모두 낮을 때만 후보로 인정한다. Checkpoint/serialized network/runtime load가 통과한 다음 Classical baseline과 matched-color engine match를 진행한다. Elo 및 confidence interval을 측정하기 전에는 실전 강도를 검증했다고 하지 않는다.

현재 EPD는 train 및 validation 각각 하나의 layout family만 대표하므로 validation 결론은 그 held-out family에 한정한다. 임의의 모든 M1 layout으로의 일반화를 주장하지 않는다.

## 실행

기존 setup_m1_nnue.sh 빌드가 완료된 Docker 환경에서 GitHub main을 pull한 뒤 다음을 한 번 실행한다.

    bash scripts/run_m1_retrain_pipeline.sh

대용량 data/checkpoint/network는 timestamp가 붙은 training_data/m1/retrain_* 아래에 보존되며 기존 root network는 덮어쓰지 않는다. 전체 log와 manifest, hashes도 함께 저장한다. 실제 GPU 학습은 해당 Docker 환경에서 이 명령을 실행해야 한다.
