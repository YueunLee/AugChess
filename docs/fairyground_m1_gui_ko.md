# Fairyground에서 AugChess M1 Gen20과 대국하기

현재 접속 경로(Windows → `172.10.7.108` → SSH `172.10.7.103:22222` → Docker `yueunlee3`)를 그대로 사용한다. Fairyground HTTP와 WebSocket 터널이 이미 연결되어 있다면 Windows 브라우저에서 `http://localhost:5015`를 연다. WebSocket은 같은 localhost의 5016 포트로 연결된다.

## 1. Docker 컨테이너에서 M1용 Fairyground 설정

컨테이너 안에서 AugChess 저장소 루트(`/data1/yueunlee/tmp/AugChess`)로 이동한다.

```bash
cd /data1/yueunlee/tmp/AugChess
```

M1 기물 이미지 ZIP은 GitHub 저장소에 포함되어 있으며 경로는 다음과 같다.

```text
assets/augmentchess_m1_piece_assets.zip
```

따라서 아래의 `git pull`만 실행하면 이미지 파일도 함께 내려받는다. Docker에 ZIP을 별도로 전송하거나 복사할 필요가 없다. 설치 스크립트는 이 파일을 자동으로 읽어 Fairyground에 12종의 흑·백 이미지 24개를 설치한다.

다른 이미지 아카이브를 사용해야 하는 경우에만 `FAIRYGROUND_M1_PIECE_ASSETS_ZIP` 환경 변수로 경로를 지정한다. 패처는 ZIP 안에서 허용 목록에 있는 24개 파일만 복사한다.


이미 실행 중인 Fairyground를 먼저 중지한다.

```bash
bash scripts/stop_fairyground_m1.sh
```

최신 코드를 가져와 Fairyground를 다시 빌드한다.

```bash
git pull --ff-only origin main
FAIRYGROUND_BIND_HOST=0.0.0.0 bash scripts/setup_fairyground_m1.sh
```

이 설정은 Fairyground 브라우저 UI에 세 가지 M1 기능을 추가한다.

1. M1 `variants.ini`를 서버에 설치하고, 브라우저의 내장 Fairy-Stockfish가 페이지 시작 시 자동으로 읽는다.
2. 변형 목록에 **AugChess M1**을 표시한다.
3. Board Setup 팔레트에서 M1 기물의 그림과 기물명 툴팁을 제공한다.

따라서 브라우저에서 `variants.ini`를 매번 수동 업로드할 필요가 없다.

## 2. Fairyground 서버 시작 및 M1 선택

컨테이너에서 실행한다.

```bash
FAIRYGROUND_BIND_HOST=0.0.0.0 bash scripts/start_fairyground_m1.sh
```

Windows 브라우저에서 `http://localhost:5015`를 강력 새로고침한다(Ctrl+Shift+R). 페이지 시작 시 Fairyground는 `ffish.js` WebAssembly 초기화와 변형 메타데이터 준비를 모두 기다린 뒤 M1 설정을 브라우저 엔진과 내장 엔진에 등록하고 **AugChess M1을 자동 선택**한다. 브라우저 콘솔에 `AugChess M1 variant loaded and selected.`가 출력되는지 확인한다. 자동 선택이 되지 않으면 오류 경고가 나타나므로, 이때는 기본 Chess에서 기물을 입력하지 말고 브라우저 콘솔과 `build/fairyground/fairyground.log`를 확인한다.

M1의 기본 시작 포지션에는 표준 체스 6종과 M1 추가 기물 12종이 모두 포함되어 있다. 따라서 M1 변형이 활성화된 뒤 기본 보드에서도 전체 기물 종류를 확인할 수 있다. 페이지가 기본 Chess로 남아 있다면 M1 설정이 로드되지 않은 것이므로 먼저 자동 로드 오류를 해결해야 한다.

## 3. M1 기물 배치 및 포지션 편집

상단의 **Setup**을 누른 다음 **Board Setup**을 활성화한다. 보드 편집 팔레트에 현재 M1 변형에서 허용되는 기물이 표시된다.

팔레트의 기물을 선택하고 보드의 칸을 클릭하면 해당 기물이 배치된다. 기물 위에 마우스를 올리면 기물명이 표시된다. 기존 기물을 옮길 때는 Move 도구를 선택하거나 드래그한다. Delete 도구를 선택하면 칸의 기물을 제거할 수 있다.

M1 기물의 FEN 문자와 색상은 다음과 같다. **대문자는 White, 소문자는 Black**이다.

| White | Black | 기물 |
|---|---|---|
| `C` | `c` | Chancellor |
| `H` | `h` | Archbishop |
| `E` | `e` | Eagle |
| `Z` | `z` | Amazon |
| `M` | `m` | Camel |
| `G` | `g` | Grasshopper |
| `U` | `u` | Man (Commoner) |
| `F` | `f` | Knightmaster (Fers) |
| `A` | `a` | Alfil |
| `T` | `t` | Bat |
| `L` | `l` | Lobster |
| `S` | `s` | Squire |

표준 기물은 `K/Q/R/B/N/P` (White), `k/q/r/b/n/p` (Black)으로 표시된다.

### M1 기물 이미지 매핑

M1 변형은 Fairyground의 기물 테마 선택 구조에 맞춰 `augmentchessm1` 하나의 테마를 사용한다. 이 CSS에는 Fairyground 원본 Merida 스타일시트의 일반 기물 이미지 규칙을 먼저 포함하고, 그 뒤에 첨부 ZIP의 M1 기물 12종 이미지를 덮어쓰도록 추가한다. 따라서 표준 기물 6종과 M1 기물 12종이 동시에 같은 테마에서 렌더링된다. Board Setup 팔레트와 실제 보드는 동일한 테마 CSS를 사용한다.

| M1 기물 | White 이미지 | Black 이미지 |
|---|---|---|
| Chancellor | `w_chancellor.svg` | `b_chancellor.svg` |
| Archbishop | `w_archbishop.svg` | `b_archbishop.svg` |
| Eagle | `w_alibaba.svg` | `b_alibaba.svg` |
| Amazon | `w_amazon.svg` | `b_amazon.svg` |
| Camel | `w_camel.svg` | `b_camel.svg` |
| Grasshopper | `w_grasshopper.webp` | `b_grasshopper.webp` |
| Man | `w_man.svg` | `b_man.svg` |
| Knightmaster | `w_knightmaster.svg` | `b_knightmaster.svg` |
| Alfil | `w_alfil.svg` | `b_alfil.svg` |
| Bat | `w_bat.webp` | `b_bat.webp` |
| Lobster | `w_lobster.webp` | `b_lobster.webp` |
| Squire | `w_squire.webp` | `b_squire.webp` |

첨부 ZIP에는 `eagle`이라는 파일명은 없다. M1 variant 설정에서 Eagle은 `AD`(Alfil + Dabbaba) 이동 조합으로 정의되어 있고, ZIP에는 이 조합의 표준 명칭인 Alibaba의 이미지 쌍이 있으므로 이를 Eagle의 그림으로 연결한다. 툴팁과 기물 이름은 계속 **Eagle**로 표시된다.

M1 변형에는 `augmentchessm1` 테마 하나만 연결된다. `public/assets/theme-piece-augmentchessm1.css`는 원본 `theme-piece-merida.css`의 모든 규칙을 M1 테마 선택자로 복사한 뒤 M1 전용 이미지 규칙을 추가해 생성된다. 두 테마를 동시에 선택하는 것이 아니다.

편집을 마치면:

1. 필요하면 **Side to move**에서 선수를 고른다. First Mover는 White, Second Mover는 Black이다.
2. **Validate**를 눌러 포지션을 검사한다.
3. **Apply**를 눌러 보드에 적용한다.

**Clear board**는 모든 기물을 제거하고, **Reset board**는 M1의 기본 시작 포지션으로 되돌린다. Apply 후에는 편집한 포지션이 현재 보드에 반영된다.

## 4. Gen20 NNUE 엔진을 Fairyground에 등록

Fairyground 페이지가 `localhost:5015`로 열리면 WebSocket `localhost:5016`에 자동 연결된다. 연결되면 **Engine management** 버튼을 누른다.

**Add Engine**에서 다음 값을 사용한다.

| 항목 | 값 |
|---|---|
| Engine Display Name / ID | `AugChess M1 Gen20` |
| Engine Executable Path | `/data1/yueunlee/tmp/AugChess/build/fairyground/augmentchess-m1-gen20` |
| Engine Working Directory | `/data1/yueunlee/tmp/AugChess` |
| Engine Protocol | `UCI` |

그다음 **Edit Options...**를 눌러 엔진의 UCI 옵션을 읽어온 후 다음을 설정한다.

| UCI option | 값 |
|---|---|
| `EvalFile` | `/data1/yueunlee/tmp/AugChess/training_data/m1/iterative/20261210T062418Z-409647-gen1_to_gen20-20261211T005029Z-524332/gen20-data/augmentchess-m1.nnue` |
| `Use NNUE` | `true` |
| `Threads` | 우선 `2` 또는 `4` |
| `Hash` | 메모리 여유에 따라 `1024` 또는 `2048` MB |

**Apply Changes**를 누른 후 **Add Engine**을 눌러 엔진을 등록한다. 처음 한 번은 **Save Engine List**를 눌러 저장한다. 이후 브라우저를 다시 열었을 때는 Engine Management에서 **Load Engine List**를 눌러 저장된 엔진 설정을 복원하면 된다.

사람이 White로 두고 Gen20이 Black으로 두도록 하려면 엔진 목록에서 Gen20을 선택하고 **Load As 2nd Engine**을 누른다. 반대로 사람이 Black으로 두려면 **Load As 1st Engine**을 누른다.

## 5. Gen20과 실제 대국하기

엔진을 Load As로 불러오는 것만으로는 대국이 시작되지 않는다. **New game**에서 어느 쪽을 사람이 두고 어느 쪽을 엔진이 둘지 정해야 한다.

커스텀 포지션에서 대국하려면:

1. Board Setup에서 포지션을 편집하고 **Apply**를 누른다.
2. 상단의 **New game**을 누른다.
3. **Continue from the current position**을 켠다. 이 옵션을 켜야 방금 만든 포지션에서 시작한다.
4. 사람 쪽 Player는 **You**, Gen20 쪽 Player는 **External engine**으로 지정한다.
   - 사람이 White라면 White = You, Black = External engine.
   - 사람이 Black이라면 White = External engine, Black = You.
5. 엔진의 **Thinks by**는 처음에는 **Nodes per move** 또는 **Time per move**로 설정한다. 예를 들어 5,000 nodes 또는 2초/수부터 시험할 수 있다.
6. **Start game**을 누른다.

기본 M1 시작 포지션에서 새로 시작하려면 **Continue from the current position**을 끄면 된다.

## 6. 정상 동작 확인

- 변형 선택 목록에 **AugChess M1**이 나타난다.
- Board Setup 팔레트에서 M1 전용 기물을 선택해 배치할 수 있고, 툴팁에 이름이 표시된다.
- Engine Management에서 Gen20이 로드되고 엔진 정보가 표시된다.
- New game에서 External engine을 선택할 수 있다.
- 대국 중 Gen20이 실제 수를 두며, 엔진 출력에서 다음과 같은 NNUE 로딩 문구를 확인할 수 있다.

```text
NNUE evaluation using .../gen20-data/augmentchess-m1.nnue enabled
```

엔진이 M1을 지원하지 않는다는 경고가 나오면 진행하지 말고, Engine Executable Path가 생성된 `augmentchess-m1-gen20` wrapper인지 확인한다.

## 보안 및 실행 범위

Fairyground 외부 엔진 WebSocket 서버는 인증 기능이 없으며 클라이언트 명령으로 서버 프로세스를 실행할 수 있다. 따라서 컨테이너 포트 5015/5016을 공용 네트워크에 공개하지 않는다. 현재처럼 SSH 터널로 컨테이너 IP의 두 포트에 접근하는 방식으로 제한한다.

이 설정은 Fairyground UI의 M1 보드 편집과 Gen20 엔진 실행을 통합한다. Gen20 NNUE 파일이나 학습 결과는 변경하지 않는다.
