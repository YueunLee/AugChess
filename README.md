# Augment Chess × Fairy-Stockfish

Fairy-Stockfish 기반 Augment Chess V19 변형 기물 이식 프로젝트입니다.

현재 구현 범위는 **20개 정적 이동 프로필(22개 V19 기물 이름)** 입니다. 합법 수 생성은 Fairy-Stockfish variants.ini Betza 설정으로 표현하고 UCI/perft 테스트로 검증합니다. 이것은 전체 V19 게임 규칙 포트가 아닙니다.

## 소스와 빌드

Fairy-Stockfish는 engine/ submodule로 고정합니다.

~~~bash
git clone https://github.com/YueunLee/AugChess.git
cd AugChess
git submodule update --init --recursive
bash tools/build_and_test.sh
~~~

기본 빌드는 GCC Release, ARCH=x86-64입니다. Clang과 LLD를 사용할 경우:

~~~bash
COMP=clang JOBS=8 bash tools/build_and_test.sh
~~~

빌드 뒤 엔진은 engine/src/stockfish에 있습니다. 테스트만 재실행하려면:

~~~bash
python3 tests/augmentchess/test_static_geometry.py
~~~

컴파일러별 빌드 및 테스트 기록은 docs/build_validation_ko.md에 있습니다.

## Variant

설정 파일: variants/augmentchess_variants.ini

UCI 실행 후:

~~~text
uci
setoption name VariantPath value /absolute/path/to/variants/augmentchess_variants.ini
setoption name UCI_Variant value augmentchess-v19-static-geometry
isready
position startpos
go depth 12
~~~

백 기물 FEN 문자는 대문자, 흑 기물은 소문자입니다.

| FEN | V19 identity / basic geometry |
|---|---|
| A | Alfil |
| C | Chancellor |
| H | Archbishop |
| F | Offering / Knightmaster (Fers) |
| U | Wanderer (Wazir) |
| Z | Amazon |
| D | Berolina Pawn |
| E | Reaper / VIP (KA profile) |
| G | Grasshopper |
| I | Missionary |
| L | Slime |
| M | Standard Bearer |
| O | Beacon |
| S | Paladin |
| T | Camel |
| V | Killer |
| W | Herald |
| Y | Fanatic |
| X | Eagle |
| J | Bat |

## 제한

- 구현된 것은 정적 이동 기하와 일부 정적 quiet/capture modality뿐입니다.
- Offering의 지연 Chance 효과, Missionary의 진영 전환, Killer/Reaper 자동 처형, Beacon/Paladin 상태 효과, Slime 생성/잠금, Herald의 상태 의존 점프 등은 아직 구현되지 않았습니다.
- 표준 체스 기물 외에 추가 FEN 문자를 20개 사용하므로, 한 variant에서 이보다 많은 추가 독립 piece identity를 동시에 표현할 수 없습니다.
- 기물 평가값과 NNUE는 V19 강도에 맞춰 학습/조정하지 않았습니다.

현재 구현 범위와 남은 작업은 docs/implementation_status_ko.md에 기록합니다. Fairy-Stockfish upstream commit과 GPL-3.0 라이선스는 UPSTREAM.md를 확인하십시오.
