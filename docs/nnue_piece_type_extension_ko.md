# NNUE 기물 타입 인코딩 확장

## 결론

Fairy-Stockfish의 NNUE FAQ는 variant당 최대 15개 piece types를 안내한다. 이 제한은 HalfKAv2의 수학적 입력 구조가 15종에서 막힌다는 의미가 아니다. 고정된 packed-SFEN type code를 사용하는 **데이터 생성기와 학습 trainer decoder의 포맷 제약**이다.

Variant::pieceIndex는 variant에 등록된 PieceType을 순회해 동적으로 index를 부여한다. 따라서 이번 변경은 그 배열을 15에서 키우는 작업이 아니라, pieceIndex 값을 저장하는 고정 5-bit code table을 가변 폭으로 바꾸는 작업이다.

## 변경할 세 위치

- variant-nnue-tools의 src/tools/sfen_packer.cpp: packed-SFEN writer와 reader
- variant-nnue-tools의 src/uci.cpp: packed record 크기 추정
- variant-nnue-pytorch의 lib/nnue_training_data_formats.h: trainer의 packed-SFEN reader

생성기만 바꾸면 trainer가 신규 bitstream을 해석하지 못하므로 두 저장소를 함께 수정한다. HalfKAv2 feature dimension 코드는 PIECE_TYPES에서 동적으로 파생되므로 이번 패치에서는 별도 수정하지 않는다.

## 가변 폭 인코딩

빈 칸은 1-bit 0이다. 기물은 occupied marker 1, zero-based pieceIndex, 색상 bit 순서로 저장한다. 타입 code의 전체 폭 b는 다음 규칙을 쓴다.

\[
b(N)=\max(5,\;1+\lceil\log_2 N\rceil),
\]

N은 packed board에 실제로 인코딩되는 타입 수다. NNUE header에 별도로 저장되는 고유 King은 N에서 제외한다.

| 인코딩 대상 타입 수 N | 전체 타입 code 폭 |
|---:|---:|
| 0–16 | 5 bit |
| 17–32 | 6 bit |
| 33–64 | 7 bit |

N이 16 이하이면 기존 5-bit code와 정확히 동일한 bit sequence를 유지한다. N이 커지는 경우에만 type-index payload가 늘어난다. 현재 pinned generator의 PieceType/PieceSet 64개 한도 안에서 이 코덱은 최대 64개 타입을 표현한다.

## 고정 upstream revision

| 저장소 | 적용 기준 HEAD |
|---|---|
| fairy-stockfish/variant-nnue-tools | f638781c68c532180a791aa61f384721e9f00d19 |
| fairy-stockfish/variant-nnue-pytorch | bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6 |

AugChess 루트에서 다음처럼 clone/checkout한 뒤 패치한다.

\`\`\`bash
git clone https://github.com/fairy-stockfish/variant-nnue-tools.git
git -C variant-nnue-tools checkout --detach f638781c68c532180a791aa61f384721e9f00d19

git clone https://github.com/fairy-stockfish/variant-nnue-pytorch.git
git -C variant-nnue-pytorch checkout --detach bd580917f4efb65fe4f4f60cfc466f6c7b4d93b6

python3 tools/extend_nnue_piece_types.py --self-test \\
  --tools-dir variant-nnue-tools \\
  --trainer-dir variant-nnue-pytorch

git -C variant-nnue-tools diff --check
git -C variant-nnue-pytorch diff --check
\`\`\`

패치 스크립트는 두 HEAD가 고정 revision과 일치하는지 확인한다. 세 파일의 변환을 메모리에서 모두 성공적으로 검증한 뒤 기록한다. 예상 source block이 없거나 중복되면 종료한다.

## 데이터 크기와 runtime build

- M1은 변형 기물 12종과 표준 6종을 합쳐 18종이다. HalfKAv2의 근사식으로 약 153MB이므로, 80MB 초과 모델을 지원하는 Fairy-Stockfish large-board inference build가 필요하다.
- data generator의 packed-SFEN record size는 UCI trainer_config가 board size, maximum piece count, 가변 type-code 폭, pocket count 폭을 이용해 계산한다.
- DATA_SIZE=512 bit로 부족하면 generator를 largedata=yes로 빌드해 1024-bit record를 사용한다.
- largedata=yes는 학습 데이터 generator의 packed-SFEN 용량이며, large-board inference build와 다른 설정이다.

## 범위 및 주의

- 이번 단계에서 M1–M3 전체 최대 27개 piece types는 현재 generator의 64-type capacity 안에 있다.
- 전체 81 identity를 한 variant에서 학습하려면 이후 variant-nnue-tools의 PIECE_TYPE_NB, PieceSet 및 관련 배열을 64→128로 확장해야 한다. 이번 패치에 포함하지 않는다.
- Don Quixote의 random turn-start movement, Campfire의 protection aura 등 per-piece state와 event/Aura를 NNUE 입력 feature로 만드는 작업은 별개다. 이번 변경은 기물 identity를 데이터에서 구별하게 할 뿐, 상태 feature를 추가하지 않는다.
- 확장 형식은 16개 이하 packed non-king types에서 구형 bitstream과 호환된다. 17개 이상 형식은 패치된 tools와 trainer를 한 쌍으로 써야 하며 구형 trainer는 읽지 못한다.

## 테스트 범위

tests/nnue/test_piece_type_codec.py는 type-code 폭 경계, 기존 1–16 index의 5-bit 코드 보존, 1–64 index round-trip, 잘못된 index, upstream source-layout fixture, 75종 그룹의 중복/누락을 검사한다. 이 테스트는 Python codec 로직과 패치 매칭을 검증한다.

이 작업 환경에서는 upstream C++ 빌드, real packed .bin round-trip, PyTorch training, network serialization 및 Fairy-Stockfish inference까지 실행하지 않았다. 이를 통과했다고 주장하지 않으며, 두 upstream checkout에 패치를 적용한 뒤 별도 빌드/학습 검증이 필요하다.
