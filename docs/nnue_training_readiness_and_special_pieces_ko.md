# NNUE 학습 준비도 및 특수 기물 확장 경로

## 먼저 결론

1. **사용자 GPU에서 NNUE 학습을 실행하도록 GitHub에 재현 가능한 학습 환경을 준비하는 것은 가능하다.** 학습은 Fairy-Stockfish의 `variant-nnue-pytorch`에서 PyTorch/CUDA로 수행한다. 다만 학습 데이터 생성은 별도 C++ Fairy-Stockfish 계열 generator가 담당하므로, GPU가 데이터 생성까지 가속하는 구조는 아니다.
2. **M1/M2/M3 밖의 특수 기물도 엔진에 구현하고 학습 데이터 및 NNUE 입력에 반영할 수 있다.** 다만 모든 능력이 Betza 설정만으로 처리되는 것은 아니다. 규칙 엔진, 검색/턴 전이, packed training-data schema, NNUE input feature를 능력의 성격에 맞게 확장해야 한다.
3. 현재 저장소는 아직 GPU 학습을 바로 시작할 수 있는 상태가 아니다. 기물 ID 확장 및 codec patcher와 Python 검사는 있지만, 실제 generator/trainer 연동·C++ 빌드·실제 packed `.bin` 왕복·GPU 학습·NNUE serialize/load 검증은 완료되지 않았다. 따라서 현재 시점에 최종 학습 실행 명령을 성공 보장된 절차로 제공하면 부정확하다.

## 1. 학습 시스템의 책임 분리

| 단계 | 담당 | GPU 필요 여부 | 역할 |
|---|---|---:|---|
| 게임 규칙 및 검색 | AugChess Fairy-Stockfish engine | 아니오 | 합법 수, 특수 효과, 턴 전이, 탐색 |
| 학습 데이터 생성 | Fairy-Stockfish NNUE tools의 C++ generator | 아니오 | engine search로 position/evaluation label 생성, packed `.bin` 기록 |
| NNUE 학습 | variant-nnue-pytorch | 예 | packed positions를 읽어 PyTorch 모델 학습 |
| 네트워크 직렬화 및 추론 | trainer `serialize.py` + large-board Fairy-Stockfish | 추론 시 GPU 불필요 | checkpoint를 `.nnue`로 변환하고 engine에서 로드 |

따라서 사용자 GPU의 주된 이점은 **PyTorch NNUE 학습 단계**에 있다. 데이터 생성은 CPU 검색 작업이므로 Threads와 검색 깊이가 처리량을 좌우한다. Fairy-Stockfish의 공식 trainer도 CUDA GPU를 권장하고, CPU 학습은 가능하지만 느리다고 안내한다.

## 2. 현재 구현 상태와 학습 시작 전 남은 작업

현재 `tools/extend_nnue_piece_types.py`는 다음 두 upstream 저장소의 고정 revision에 적용하도록 작성되어 있다.

- `fairy-stockfish/variant-nnue-tools`: `f638781c68c532180a791aa61f384721e9f00d19`
- `fairy-stockfish/variant-nnue-pytorch`: `bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6`

이 patcher는 packed-SFEN의 고정 piece type code 폭을 18종 이상에서 가변 폭으로 바꾸고, generator의 데이터 크기 추정기와 trainer decoder를 함께 수정한다. M1 모델의 18종(표준 6 + M1 12)은 물론 M1–M3의 27종도 현재 upstream generator의 64-type 용량 내에 있다.

하지만 이는 **패치 초안 및 source-anchor 검증 완료** 상태다. 실제 C++ 빌드나 packed data round-trip을 통과했다는 의미는 아니다.

학습 패키지를 완성하려면 순서대로 다음을 해야 한다.

1. NNUE data-generator fork에 AugChess engine의 G0–G4 및 필요한 M1 movement 구현을 동일하게 통합한다. 일반 upstream generator는 AugChess의 사용자 정의 기물 구현을 자동으로 포함하지 않는다.
2. generator와 trainer 양쪽에 piece-type codec patch를 적용하고 C++ 컴파일을 통과시킨다.
3. M1 18종을 모두 등록한 학습용 Variant와 시작 FEN/book positions를 만든다. 단지 18종을 Variant에 등록하는 것만으로는 충분하지 않다. 시작 FEN이나 생성 경로에 등장하지 않는 기물은 학습 데이터에 나타나지 않아 해당 기물의 feature를 사실상 학습하지 못한다.
4. generator의 `trainer_config`가 생성한 `variant.h`와 `variant.py`를 확인한다. 특히 `FILES=8`, `RANKS=8`, `PIECE_TYPES=18`, `KING_SQUARES=64`, 최대 기물 수 및 `DATA_SIZE`가 실제 Variant와 일치해야 한다.
5. generator에서 만든 packed `.bin`을 trainer의 C++ DataLoader로 읽어 실제 18종 type index가 손실 없이 복원되는지 검증한다.
6. 작은 GPU smoke test → checkpoint 생성 → `.nnue` serialization → large-board engine의 8×8 AugChess Variant에서 NNUE load 및 eval → 이후 대규모 학습 순서로 진행한다.

**중요:** 데이터 생성기는 AugChess의 수정된 규칙 엔진과 동일한 규칙을 사용해야 한다. 별도의 upstream Fairy-Stockfish generator만 실행하면, M1 identity가 누락되거나 movement/search 구현이 다른 teacher data를 만들 수 있다.

## 3. 사용자 GPU에서 재현할 trainer 환경

아래는 upstream trainer가 안내하는 Linux/WSL2 환경 설치 방식이다. 이 명령은 trainer 환경 설치용이며, 위 2절의 custom generator 통합 및 데이터 생성 완료를 대신하지 않는다.

### 3.1 시스템 확인

```bash
nvidia-smi
python3 --version
g++ --version
cmake --version
```

trainer는 Python 3.9 이상, C++17 compiler, CMake를 필요로 한다. CUDA Toolkit을 별도로 설치할 필요는 없으며, 설치된 PyTorch wheel이 CUDA를 포함한다. 기본 requirements는 CUDA 11.8 PyTorch/CuPy 구성이며, 호환되는 GPU/driver 환경에서는 `requirements-CUDA128.txt` 선택지도 제공한다.

### 3.2 고정 trainer checkout

```bash
git clone https://github.com/fairy-stockfish/variant-nnue-pytorch.git
cd variant-nnue-pytorch
git checkout --detach bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6

python3 -m venv env
source env/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt

# C++17 fast DataLoader build
sh compile_data_loader.bat

# CUDA availability check
python -c "import torch; print('torch=', torch.__version__); print('cuda_available=', torch.cuda.is_available()); print('device=', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
```

CUDA가 정상 인식되지 않으면 학습을 시작하지 말고 driver/PyTorch wheel 조합부터 해결한다. 다른 CUDA wheel로 바꾸면 이후 환경 재현을 위해 선택한 requirements 파일과 package versions를 기록한다.

### 3.3 실제 학습 명령 형식

공식 trainer 인터페이스의 기본 형식은 다음과 같다.

```bash
python train.py \
  --threads 8 \
  --num-workers 1 \
  --gpus 1 \
  --max_epochs 10 \
  train_m1.bin validation_m1.bin
```

`--max_epochs`는 데이터 크기에 맞춰 선택한다. upstream 가이드의 기본 epoch는 약 20M positions이므로, 예를 들어 200M positions라면 10 epochs를 출발점으로 잡을 수 있다. 실제 M1 학습에서는 GPU memory에 맞춰 batch size를 조정하고, train/validation은 서로 다른 시작 FEN/book 또는 분리된 생성 구간을 사용해 position leakage를 줄여야 한다.

완료 후 checkpoint를 Fairy-Stockfish NNUE 형식으로 변환하는 기본 형식은 다음과 같다.

```bash
python serialize.py \
  logs/default/version_0/checkpoints/last.ckpt \
  augchess_m1.nnue
```

실제 output 경로는 TensorBoard logger의 run directory에 따라 달라진다. 생성된 네트워크는 **일반 8×8 빌드가 아니라 `largeboards=yes`로 빌드한 AugChess engine**에서 로드해야 한다. 엔진이 large-board 빌드여도 Variant의 실제 `maxRank/maxFile`가 7인 8×8 게임은 그대로 유지할 수 있다.

### 3.4 데이터 생성 측 주의점

Fairy-Stockfish 공식 가이드는 일반적으로 충분한 품질을 위해 최소 수천만~1억 positions 수준을 출발점으로 안내하며, 검색 깊이와 데이터 다양성의 trade-off가 크다. 생성기 쪽은 GPU 학습과 별개로 CPU 검색을 수행한다.

M1의 경우 다음이 선행되어야 한다.

- 18종을 모두 포함한 M1 training Variant.
- 표준 체스 시작 FEN만 반복하지 않고, 각 M1 기물이 실제로 보드에 나타나는 curated starting positions.
- 기물별·색상별·상호작용별로 지나치게 편향되지 않은 position distribution.
- training과 validation에 겹치는 시작 FEN이나 동일 게임의 인접 position이 과도하게 섞이지 않도록 한 분리.
- teacher engine이 실제 AugChess M1 규칙 및 piece values를 사용하고 있는지 확인.

정확한 `generate_training_data` 명령과 데이터 양은 generator 통합 및 M1 Variant/FEN 확정 후 고정해야 한다. 현재는 이 통합이 검증되지 않았으므로 위 명령을 실행 가능한 최종 데이터 생성 절차로 간주하면 안 된다.

## 4. M1–M3 이후 특수 기물도 학습 가능한가?

가능하다. 다만 다음을 구분해야 한다.

**Fairy-Stockfish 엔진이 규칙을 구현하는 것**과 **NNUE가 그 규칙의 상태를 입력으로 관찰하는 것**은 별개의 문제다.

NNUE는 move generator나 게임 규칙을 학습하는 모델이 아니다. 엔진이 생성한 position을 평가하는 함수다. 합법 수, 자동 효과, 포획 가능성, 랜덤 전이 등은 엔진이 처리해야 한다. NNUE는 그 규칙하에서 나온 position의 가치를 학습한다.

| 능력 유형 | 엔진 쪽 구현 | NNUE 쪽 처리 | 난이도/조건 |
|---|---|---|---|
| 기본 Betza 이동의 조합 | Variant 설정 또는 기존 generator | 별도 상태 feature 불필요 | 낮음. M1의 대상 |
| 특수 목적지·Pawn 전이 | move generator 및 promotion/EP 경로 수정 | piece identity와 board state로 표현 가능 | 중간. M2 |
| 특수 경로·점프 포획 | custom path/jump generator | 보드 배치로 충분히 설명되면 기존 HalfKAv2 사용 가능 | 중간~높음. M3 |
| 보드 배치만으로 결정되는 Aura/보호 | attack/capture legality 및 evaluation semantics 구현 | 효과가 piece identity와 square 배치의 함수이면 NNUE가 주변 배치로 학습 가능 | 중간 |
| 인스턴스별 mode, timer, memory, cooldown | Position state, FEN, hash, make/undo, turn transition | 보드만으로 복원할 수 없는 상태는 packed data 및 NNUE feature 확장 필요 | 높음 |
| 턴 시작/종료 자동 행동 | turn-boundary event 처리 및 search integration | event 뒤 상태의 label, 기대값 또는 outcome sampling 설계 필요 | 높음 |
| 무작위/Chance 효과 | 확률 분포와 chance-aware state transition/search | generator가 outcome distribution을 반영해 target을 만들어야 함 | 매우 높음 |
| 구매·교환·추가 행동 등 별도 Action | UCI/action encoding, make/undo, search, terminal handling | resulting state의 resource/ownership을 표현해야 함 | 높음 |
| 다중 칸·HP·연결 body | multi-square identity, HP/link state 및 전용 move/capture logic | 현재 piece-square feature만으로 부족한 관계/HP 정보는 custom features 필요 | 매우 높음 |

### 특히 중요한 feature 조건

현재 HalfKAv2 계열의 기본 입력은 보드의 `square × piece type × color` 조합과 King-relative bucket을 기반으로 한다. 따라서 다음 구분이 필요하다.

- Campfire의 보호가 Campfire의 위치와 인접 기물 배치만으로 결정되고 별도 지속 상태가 없다면, 현재 board-piece features로 그 위치 관계를 학습할 여지가 있다. 단, **실제 보호/포획 판정은 엔진이 구현해야 한다.**
- Don Quixote의 턴 시작 무작위 이동은 단순히 Knight 이동 profile로 표현할 수 없다. 자동 행동과 확률 전이를 엔진 검색/데이터 생성기가 처리해야 한다. NNUE만 추가 학습한다고 무작위 전이가 구현되는 것은 아니다.
- 예를 들어 기물의 남은 timer, 마지막 포획자의 identity, mode flag, Merchant gold처럼 현재 보드만으로 알 수 없는 값은 기본 HalfKAv2가 직접 보지 못한다. 이 값을 학습에 반영하려면 packed-data field, trainer decoder, PyTorch feature set, Fairy-Stockfish inference feature transformer를 함께 확장해야 한다.
- HP나 linked multi-cell body처럼 여러 칸이 하나의 논리적 기물을 구성하는 경우도 동일하다. 현재 보드 셀별 piece identity만으로 링크/HP semantics가 모두 보존된다고 가정하면 안 된다.

그러므로 기타 54종을 하나의 큰 작업으로 처리하지 않는다. 먼저 엔진에서 규칙을 구현하고, 각 능력의 상태가 board-only인지 persistent state인지 chance/action인지 분류한 후, 필요한 feature-schema 변경을 묶어 반영한다.

## 5. 권장 진행 순서

1. **M1 학습 파이프라인 완성:** custom data generator 통합 → codec C++ 빌드 → packed `.bin` round-trip → trainer GPU smoke test → serialization → 8×8 large-board inference test.
2. **M1 실제 데이터 생성 및 학습:** 18종이 모두 등장하는 시작 position 집합과 train/validation 분리, 데이터 양/깊이 확정.
3. **M2/M3 추가:** 이동 규칙이 generator와 runtime engine에서 동일한지 검증한 뒤 20종·27종 데이터 구성.
4. **특수 기물 추가:** board-only 결정적 능력부터 처리하고, persistent-state/chance/multi-cell 계열은 feature/data/search 확장을 포함한 별도 milestone로 진행.

## 참고한 upstream 문서

- [Fairy-Stockfish variant-nnue-pytorch README](https://github.com/fairy-stockfish/variant-nnue-pytorch/blob/bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6/README.md)
- [NNUE training guide](https://github.com/fairy-stockfish/variant-nnue-pytorch/wiki/NNUE-training)
- [Training data generation guide](https://github.com/fairy-stockfish/variant-nnue-pytorch/wiki/Training-data-generation)
- [Variant configuration and supported piece definitions](https://github.com/fairy-stockfish/Fairy-Stockfish/blob/master/src/variants.ini)
- [Fairy-Stockfish code architecture](https://github.com/fairy-stockfish/Fairy-Stockfish/wiki/Understanding-the-code)

## 후속 업데이트: M1 파이프라인 스크립트 추가

이 문서 작성 이후, M1 18종 전용 shared Variant 및 로컬 실행 파이프라인의 뼈대를 추가했다. 최신 상세 실행 절차는 [docs/nnue_m1_training_ko.md](nnue_m1_training_ko.md)를 기준으로 한다. 현재 추가된 항목은 `variants/augmentchess_m1_nnue.ini`, train/validation EPD, M1 manifest tests, pinned upstream setup, generator data-generation, CUDA setup, GPU smoke/full training, serialization round-trip 및 large-board inference check다.

중요한 구분: 이번에는 generator와 runtime engine에 동일 INI를 로드하고 양쪽에서 생성한 `variant.h`/`variant.py`가 byte-identical인지 비교하도록 했다. 따라서 G0–G4 전체 구현을 generator로 복사하지 않고 M1의 정적 Betza movement semantics와 piece-index ordering을 동기화하는 방식이다. 이 NNUE는 전용 `augmentchess-m1` Variant에만 호환되고, full 75-piece Variant에 곧바로 적용되는 network가 아니다.

이 실행 환경에서 upstream DNS/clone, C++ build, 실제 packed `.bin` 생성, 사용자 CUDA GPU 학습과 inference load까지는 실행하지 못했다. 스크립트/manifest가 추가됐다는 것과 end-to-end validation이 통과했다는 것은 구분한다.
