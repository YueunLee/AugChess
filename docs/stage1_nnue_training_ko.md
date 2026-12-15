# Stage 1 NNUE 학습 파이프라인

이 문서는 **Stage 0의 16-type 네트워크에서 가중치를 전달받아 시작하는 Stage 0+1 통합 24-type NNUE**의 생성·학습 절차를 설명한다. Stage 0 `.nnue`를 Stage 1 엔진에 직접 로드하지 않는다. 먼저 feature plane을 24-type schema로 확장한 새 Stage 1 network를 만들며, 데이터와 trainer schema도 Stage 1 전용으로 유지한다.

## 1. 학습 대상과 데이터 schema

Stage 1 variant는 일반 체스 6종, Stage 0 비정규 기물 10종, Stage 1 특수 이동 기물 8종을 포함한다.

- Standard: Pawn, Knight, Bishop, Rook, Queen, King
- Stage 0: Fanatic, Alfil, Alibaba, Camel, Grasshopper, Man, Archbishop, Chancellor, Amazon, Lobster
- Stage 1: Berolina Pawn, Monsignor, Cannon, Unicorn, Herald, Cardinal, Prime Minister, Hook

양 진영의 Stage 1 시작 FEN에는 각 identity가 한 개씩 있으므로 `PIECE_TYPES=24`, `PIECE_COUNT=48`이다. King은 별도의 NNUE king-square bucket으로 저장되고, 나머지 23개 type은 packed-SFEN board-piece code로 저장된다. 이 수를 수용하기 위해 variable-width piece-type codec과 1024-bit packed-SFEN record를 사용한다.

| 항목 | Stage 1 값 |
|---|---:|
| Board | 8 × 8 |
| Piece types | 24 |
| Maximum pieces | 48 |
| Packed-SFEN payload | 1024 bits |
| Training record | 136 bytes |
| Feature set | `HalfKAv2^` |
| Lambda | **0.5 고정** |

Stage 1 layout generator는 양 진영마다 18–24개 기물을 배치해 48-piece schema의 상위 PSQT bucket까지 학습 데이터가 도달하도록 한다. 각 진영에는 일반 Pawn과 Berolina Pawn을 최소 한 개씩 포함하고, 나머지 Stage 0/1 기물을 무작위로 배치한다. 생성한 layout은 generator와 inference engine 양쪽의 UCI/perft 검증을 통과해야 한다. Train layout families는 세대별로 새로 생성하고, Validation layout families는 한 run 동안 고정하며 Train과 겹치지 않게 한다.

## 2. 최초 설정

저장소 루트에서 실행한다.

```bash
git pull --ff-only
git submodule update --init -- engine
bash scripts/setup_stage1_nnue.sh
bash scripts/setup_stage1_nnue_python.sh
```

첫 번째 스크립트는 pinned variant-nnue-tools와 variant-nnue-pytorch를 별도 build 디렉터리에 준비한다. **Stage 1의 C++ movement/search patch를 data generator와 inference engine 양쪽에 적용**하고, 둘의 PieceType enum이 일치하는지 확인한다. 이어서 24-type trainer schema와 C++ DataLoader를 생성한다.

두 번째 스크립트는 Python/PyTorch/CUDA 환경을 준비한다. Stage 0 Python 환경이 이미 존재하면 공용 패키지 환경을 재사용할 수 있지만, Stage 1의 trainer checkout, `variant.h`, C++ DataLoader, 모델 파일은 별도 디렉터리를 사용한다.

생성되는 주요 경로:

- Generator: `build/variant-nnue-tools-stage1/src/stockfish`
- Trainer: `build/variant-nnue-pytorch-stage1`
- Inference engine: `build/fairy-stockfish-stage0-stage1-nnue/engine/src/stockfish`
- Variant config: `variants/augmentchess_stage1_nnue.ini`

## 3. Gen0 초기화: Stage 0 NNUE weight transfer

전체 학습 파이프라인은 시작할 때 기본적으로 다음 Stage 0 최종 network를 사용한다.

`training_data/stage0/augmentchess-stage0.nnue`

별도 경로에 저장했다면 다음과 같이 지정한다.

```bash
STAGE0_NNUE_SOURCE=/absolute/path/to/augmentchess-stage0.nnue \
  bash scripts/run_stage1_training_pipeline.sh smoke
```

Stage 0은 16개 타입(15개 non-king + King), Stage 1은 24개 타입(23개 non-king + King)이므로 파일을 그대로 재사용할 수 없다. `transfer_stage0_nnue_to_stage1.py`가 다음과 같이 feature-transformer를 확장한다.

| Stage 1 기물 | 초기화에 사용하는 Stage 0 plane |
|---|---|
| 기존 Stage 0 15개 non-king 기물 | 동일 기물·동일 색상의 weight를 그대로 복사 |
| King | Stage 0 King plane을 확장된 schema의 마지막 King plane으로 이동 |
| Berolina Pawn | Pawn |
| Monsignor | Bishop |
| Cannon | Rook |
| Unicorn | Knight |
| Herald | Rook |
| Cardinal | Bishop |
| Prime Minister | Man (Commoner) |
| Hook | Rook |

따라서 기존 15개 비-King 타입은 정확히 보존되고, 신규 8개 타입은 가장 가까운 기존 기물의 learned feature weight와 PSQT weight로 초기화된다. Factorization 전용 추가 행은 0으로 두며, Stage 1 trainer가 학습하면서 조정한다. 전이 후 Stage 1 schema로 NNUE를 다시 읽고 serialization round-trip이 byte-identical인지 확인한다.

확장 결과는 기본적으로 `training_data/stage1/initialization/augmentchess-stage1-from-stage0.nnue`에 생성한다. 이 network는 **Stage 1 Gen0의 teacher이자 trainer 초기 가중치로 모두 사용한다.** 즉 Stage 0 Gen5를 Stage 1 24-type schema로 확장한 동일한 network가 Stage 1 Gen0의 데이터 생성 평가기와 학습 초기 모델 역할을 맡는다. Stage 0 Gen0와 달리 Stage 1 Gen0에는 이미 직전 세대(Stage 0 Gen5)가 존재하므로 Classical evaluator와 scratch initialization을 사용할 이유가 없다. transfer와 Stage 1 inference preflight가 실패하면 학습을 시작하지 않는다.

## 4. Smoke 학습

전체 6세대 학습에 앞서 실행한다.

```bash
bash scripts/run_stage1_training_pipeline.sh smoke
```

Smoke mode는 각 generation의 학습 레코드 수와 epoch size를 줄여 generator, 136-byte record, C++ DataLoader, training, serialization round-trip, NNUE inference까지 연결되는지 확인한다. Smoke mode는 본 학습용 모델을 만드는 설정이 아니다.

## 5. Gen0–Gen5 전체 학습

```bash
bash scripts/run_stage1_training_pipeline.sh full
```

기본 full 설정:

| 설정 | Gen0 | Gen1–Gen5 |
|---|---:|---:|
| Train records | 2,000,000 | 5,000,000 |
| Validation records | 200,000 | 500,000 |
| Train layout families | 256 | 256 per generation |
| Validation layout families | 64 | 동일한 64개 고정 |
| Teacher depth | 6 | 6 |
| Epoch size | 2,000,000 | 5,000,000 |
| Epochs | 5 | 5 |
| Batch size | 2,048 | 2,048 |
| Lambda | **0.5** | **0.5** |

세대별 진행은 다음과 같다.

1. **Gen0:** Stage 0 Gen5 NNUE를 Stage 1 24-type schema로 확장한 network를 데이터 생성 teacher와 trainer 초기 가중치 양쪽에 사용한다.
2. **Gen1:** Gen0 network를 초기 가중치로 불러오고, 데이터 생성 시에도 Gen0 network를 evaluator로 사용한다.
3. **Gen2–Gen5:** 동일한 방식으로 직전 세대 network를 초기 가중치와 data-generation evaluator로 사용한다.
4. 매 세대마다 새 Train layout family에서 데이터를 만들고, run 내내 고정된 Validation layout family에서 target-fit 지표를 측정한다.
5. 생성된 `.nnue`는 trainer serialization round-trip과 Stage 1 NNUE inference preflight를 통과해야 다음 세대로 전달된다.

별도 OOD 데이터셋을 추가로 만드는 대신 held-out Validation layouts를 사용한다. Strength match/Elo를 통한 promotion이나 early stopping은 수행하지 않는다. 정상적으로 끝난 세대의 network를 다음 세대로 전달한다.

## 6. Resume와 산출물

실행 중단 후에는 해당 run의 ID를 지정해 재개한다.

```bash
STAGE1_ITERATIVE_RUN_ID=<run_id> bash scripts/run_stage1_training_pipeline.sh full
```

Resume할 때는 기존 run의 mode, lambda, teacher depth, generator threads/Hash, random MultiPV 설정, layout family 수를 동일하게 유지해야 한다. Gen0 teacher와 initialization은 모두 Stage 0 Gen5에서 변환된 동일 network이며, source와 transferred network의 SHA-256도 검사한다. Resume script는 Validation book과 Stage 0 source network, 확장된 Gen0 initialization의 SHA-256을 검사한다.

최종 canonical network:

`training_data/stage1/augmentchess-stage1.nnue`

세대별 데이터와 로그:

`training_data/stage1/iterative/<run_id>/`

세대별 manifest, history, summary, 최종 artifact hashes:

`training_data/stage1/iterative_runs/<run_id>/`

Stage 1 network는 24-type schema로 학습된다. 원본 `training_data/stage0/augmentchess-stage0.nnue`와 Stage 1 최종 network는 서로 대체해서 사용할 수 없다. Stage 0 Gen5 network는 Stage 1 Gen0 teacher와 초기 가중치 양쪽의 source로 사용한다.