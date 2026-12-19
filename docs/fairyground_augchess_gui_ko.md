# AugChess Fairyground GUI

이 문서는 Fairyground에서 현재 지원되는 AugChess variant를 실행하는 방법을 설명한다. 기물 규칙과 구현 범위의 기준은 저장소 루트의 README.md다. GUI catalog는 엔진 규칙을 정의하지 않으며, variant 설정·기물 표시·이미지·NNUE preset을 연결한다.

현재 catalog에는 **AugChess Stage 0 (Gen5)**가 등록되어 있다. Stage 1–4 variant는 해당 단계의 엔진 구현, 설정, NNUE artifact가 준비된 뒤 같은 catalog 구조에 추가한다. M1/M2/M3는 현재 개발 단계 체계가 아니며, 기존 M1/Gen20 파일은 archive에 보존한다.

## 1. Stage 0 기물과 이미지

기본 variant는 augmentchess-stage0이며 엔진 설정은 variants/augmentchess_stage0_nnue.ini다. 흰색 FEN 문자는 대문자, 검은색은 소문자다.

| 기물 | White / Black FEN | White / Black 이미지 |
|---|---|---|
| Alfil | A / a | w_alfil.svg / b_alfil.svg |
| Alibaba | X / x | w_alibaba.svg / b_alibaba.svg |
| Amazon | Z / z | w_amazon.svg / b_amazon.svg |
| Archbishop | H / h | w_archbishop.svg / b_archbishop.svg |
| Camel | M / m | w_camel.svg / b_camel.svg |
| Chancellor | C / c | w_chancellor.svg / b_chancellor.svg |
| Fanatic | Y / y | w_fanatic.svg / b_fanatic.svg |
| Grasshopper | G / g | w_grasshopper.webp / b_grasshopper.webp |
| Lobster | L / l | w_lobster.webp / b_lobster.webp |
| Man | U / u | w_man.svg / b_man.svg |

공통 9종(Alfil, Alibaba, Amazon, Archbishop, Camel, Chancellor, Grasshopper, Lobster, Man)의 색상별 이미지는 assets/augmentchess_shared_piece_assets.zip에서 제공한다. Stage 0 Fanatic의 흑·백 이미지는 assets/augmentchess_stage0_fanatic_piece_assets.zip에서 제공한다. 합쳐서 20개의 색상별 이미지를 설치한다. 같은 파일명이 서로 다른 내용으로 중복되거나 하나라도 누락되면 setup을 중단한다. 다른 기물의 이미지를 대체재로 사용하지 않는다. 표준 체스 6종은 Fairyground의 Merida 기본 이미지를 사용한다.

## 2. 최초 설치 또는 GUI 업데이트

저장소 루트에서 실행한다.

~~~bash
git switch main
git pull --ff-only origin main
# Fairy-Stockfish source is vendored in engine/; no submodule initialization is needed.

FAIRYGROUND_BIND_HOST=0.0.0.0 bash scripts/setup_fairyground_augchess.sh
~~~

이 setup은 pinned Fairyground를 checkout하고 variant 자동 로더 및 Board Setup 기물명 tooltip을 패치한다. npm 의존성 설치 및 UI build를 실행한 뒤 variant INI, 흑·백 이미지, piece theme, UCI 엔진 preset을 구성하고 variant INI를 검사한다. 이미 빌드한 Stage 0 엔진과 Gen5 NNUE는 다시 빌드하거나 학습하지 않는다.

로컬 PC에서 GUI를 직접 실행할 때는 FAIRYGROUND_BIND_HOST=127.0.0.1을 사용한다. Fairyground WebSocket 백엔드에는 인증이 없으므로 5015/5016 포트를 공용 네트워크에 직접 공개하지 않는다.

## 3. 서버 시작과 브라우저 접속

컨테이너에서 실행한다.

~~~bash
FAIRYGROUND_BIND_HOST=0.0.0.0 bash scripts/start_fairyground_augchess.sh
~~~

HTTP는 5015, WebSocket 엔진 백엔드는 5016이다. 두 포트를 SSH tunnel을 통해 같은 로컬 포트로 포워딩하고 브라우저에서 http://localhost:5015를 연다. 사용 중인 Docker/SSH 구성에 맞는 tunnel을 사용한다.

페이지 초기화가 완료되면 catalog의 모든 variant INI가 browser 내 Fairy-Stockfish에 로드되고 기본 variant AugChess Stage 0 (Gen5)가 선택된다. Browser Console에 다음 메시지가 나타나야 한다.

~~~text
AugChess variants loaded; selected augmentchess-stage0.
~~~

초기화 오류가 나타나면 Board Setup에서 변형 기물을 놓기 전에 오류를 해결한다.

## 4. Board Setup에서 변형 기물 확인

상단 Setup → Board Setup에서 기물 팔레트를 연다. 각 변형 기물의 흑·백 이미지가 표시되고, tooltip에는 white Fanatic [Y]처럼 정확한 기물명이 표시된다. 보드 위 기물에도 동일한 theme이 적용된다.

기물의 FEN 문자와 이동 기하는 variants/augmentchess_stage0_nnue.ini가 정의한다. GUI는 해당 규칙에 맞는 이미지와 표시명만 연결한다.

## 5. Gen5 NNUE 엔진 선택

Engine Management에서 다음 순서로 진행한다.

1. Load Engine List를 누른다.
2. 목록에서 AugChess Stage 0 Gen5를 선택한다.
3. 분석에는 Load As Analysis Engine, 대국에는 Load As 1st Engine 또는 Load As 2nd Engine를 사용해 White/Black 쪽에 배치한다.

엔진 preset은 다음 옵션을 설정한다.

- UCI_Variant=augmentchess-stage0
- EvalFile=training_data/stage0/augmentchess-stage0.nnue
- Use NNUE=true
- Threads=4, Hash=1024 MB

네트워크는 로컬 Stage 0 학습 pipeline이 생성하는 산출물이다. 기본적으로 training_data/ 아래 산출물은 Git에 커밋하지 않는다.

## 6. 후속 Stage 확장

새 Fairy-Stockfish variant와 학습 네트워크를 같은 GUI에서 선택하려면 다음을 수행한다.

1. 해당 Stage의 규칙 구현과 variant INI를 준비한다.
2. variants/fairyground/variant_catalog.json의 variants 배열에 등록한다. variant ID, INI 경로, 표시 이름, 고유 piece theme, 각 기물의 FEN 문자/이름/이미지 asset key/확장자, 엔진 ID/wrapper/network 경로를 지정한다.
3. 새 기물마다 사용자가 제공한 정확한 흑·백 이미지를 versioned ZIP으로 추가하고, 그 ZIP 경로를 catalog의 artwork_archives 배열에 넣는다. asset과 extension은 w_<asset>.<extension> 및 b_<asset>.<extension> 파일명과 일치해야 한다. 이미지가 누락되면 setup이 중단되며 임의 대체하지 않는다.
4. 기본으로 열 variant를 바꾸려면 default_variant를 변경한다. 아직 NNUE가 없는 variant는 engine.required=false로 등록할 수 있다.
5. setup을 다시 실행하고 GUI 통합 테스트를 추가한다.

~~~bash
FAIRYGROUND_BIND_HOST=0.0.0.0 bash scripts/setup_fairyground_augchess.sh
~~~

variant 설정, piece image theme, 이름 tooltip, UCI engine preset은 catalog를 기준으로 생성된다. Stage의 규칙과 합법 수는 반드시 엔진이 담당하며 GUI catalog가 규칙의 source of truth가 되어서는 안 된다.

## 7. 종료

~~~bash
bash scripts/stop_fairyground_augchess.sh
~~~

로그는 build/fairyground/fairyground-augchess.log에 저장된다.
