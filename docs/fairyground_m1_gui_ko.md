# Fairyground에서 AugChess M1 Gen20과 직접 대국하기

## 구성

Fairyground를 AugChess Docker/SSH 환경 안에 설치하고, Fairyground의 브라우저 GUI와 외부 엔진 서버를 함께 사용한다.

- 브라우저 UI: Fairyground의 로컬 정적 사이트
- 엔진 백엔드: Fairyground Node.js 서버
- 대국 엔진: 현재 AugChess M1 Fairy-Stockfish 바이너리
- 평가 네트워크: Gen20 NNUE
- 변형: `augmentchess-m1`

Fairyground는 외부 바이너리 엔진 서버가 인증 없이 클라이언트 명령을 받아 엔진 프로세스를 실행할 수 있다고 경고한다. 따라서 이 설정은 Fairyground의 HTTP와 WebSocket 리스너를 모두 `127.0.0.1`에만 바인딩한다. Windows 브라우저에서는 SSH local port forwarding으로만 접근한다. 서버 포트 5015/5016을 공용 네트워크에 직접 공개하지 않는다.

## 1. Docker/SSH 서버에서 설치

AugChess 저장소 루트에서 실행한다.

```bash
git pull --ff-only origin main
bash scripts/setup_fairyground_m1.sh
```

설치 스크립트는 Fairyground를 다음 고정 commit으로 checkout한다.

```text
fairy-stockfish/fairyground
dee73aeb6b5d7ad84894e0eb19996b05a135ecb9
```

그다음 npm dependency를 lockfile 기준으로 설치하고 UI를 빌드한다. Fairyground의 기본 server는 외부 인터페이스에 바인딩되므로, 로컬 checkout의 `src/js/server.js`에서 HTTP 5015와 WebSocket 5016을 모두 loopback 전용으로 패치한 뒤 빌드한다.

필요한 도구는 Git, **Node.js 18 이상 및 npm**, Python 3이며, AugChess M1 엔진 빌드와 Gen20 NNUE가 이미 존재해야 한다.

## 2. Fairyground 서버 실행

```bash
bash scripts/run_fairyground_m1.sh
```

기본 Gen20 모델은 다음 경로를 사용한다.

```text
training_data/m1/iterative/20261210T062418Z-409647-gen1_to_gen20-20261211T005029Z-524332/gen20-data/augmentchess-m1.nnue
```

다른 위치의 Gen20 모델을 사용하려면 실행 시 경로를 지정할 수 있다.

```bash
M1_GEN20_NET=training_data/m1/iterative/<RUN_ID>/gen20-data/augmentchess-m1.nnue \
bash scripts/run_fairyground_m1.sh
```

이 명령은 Fairyground Node.js 서버를 foreground로 실행한다. 해당 터미널을 종료하지 않는다. 서버는 원격 환경의 `127.0.0.1:5015` (HTTP) 및 `127.0.0.1:5016` (WebSocket)에서만 대기한다.

## 3. Windows에서 SSH 터널 연결

Windows PowerShell에서 기존 Docker/SSH 서버 접속 주소를 사용한다.

```powershell
ssh -N -L 5015:127.0.0.1:5015 -L 5016:127.0.0.1:5016 <user>@<ssh-host>
```

이 터미널도 대국 중 계속 열어 둔다. 로컬 5015/5016 포트가 이미 사용 중이면, 예를 들어 로컬 15015/15016을 원격 5015/5016에 연결한다.

```powershell
ssh -N -L 15015:127.0.0.1:5015 -L 15016:127.0.0.1:5016 <user>@<ssh-host>
```

이 경우 브라우저 주소는 `http://localhost:15015`다. Fairyground는 현재 페이지 포트의 다음 포트로 WebSocket을 자동 연결하므로 15016을 사용한다.

## 4. M1 변형을 브라우저 GUI에 등록

브라우저에서 `http://localhost:5015`를 연다. (대체 포트를 썼으면 `http://localhost:15015`.)

1. Fairyground의 Settings를 연다.
2. Custom data files에서 `variants.ini`를 선택한다.
3. 아래 AugChess 저장소의 M1 변형 파일을 Windows PC로 내려받은 뒤 선택한다.
   - [augmentchess_m1_nnue.ini (raw)](https://raw.githubusercontent.com/YueunLee/AugChess/main/variants/augmentchess_m1_nnue.ini)
4. 변형 목록에서 `augmentchess-m1`을 선택한다.

페이지를 새로고침하면 사용자 업로드 파일이 다시 필요할 수 있다. M1 변형이 목록에서 사라지면 동일한 파일을 다시 선택한다.

이 파일을 브라우저 GUI에 올리는 것은 Fairyground의 내장 WASM 엔진이 M1 기물의 이동 규칙과 보드를 알도록 하기 위해서다. 외부 M1 엔진도 별도로 같은 파일을 시작 시 `load`한다.

## 5. Gen20 엔진 등록

Fairyground는 loopback WebSocket 서버에 자동 연결된다. 연결되면 **Engine management** 버튼이 나타난다.

1. Engine management → Add Engine을 선택한다.
2. 다음 값을 넣는다.

| 항목 | 값 |
|---|---|
| Engine Display Name | `AugChess M1 Gen20` |
| Engine Executable Path | `<AugChess ROOT>/build/fairyground/augmentchess-m1-gen20` |
| Engine Working Directory | `<AugChess ROOT>` |
| Engine Protocol | `UCI` |

실행 스크립트가 만든 wrapper는 다음 명령을 실행한다.

```bash
engine/src/stockfish load variants/augmentchess_m1_nnue.ini
```

따라서 GUI가 UCI handshake를 시작하기 전에 외부 M1 변형이 등록된다. Engine Setup의 **Edit Options...**를 눌러 엔진을 로드하고 다음 옵션을 설정한다.

| UCI option | 값 |
|---|---|
| `EvalFile` | AugChess ROOT 기준 Gen20 NNUE의 절대 경로 |
| `Use NNUE` | `true` |
| `Threads` | 우선 `2` 또는 `4` |
| `Hash` | 메모리 여유에 따라 `1024` 또는 `2048` MB |

**Apply Changes**를 누르고 엔진을 추가한다. Engine Management 목록에서 `AugChess M1 Gen20`을 선택하여 사람과 대국할 색에 따라 다음 중 하나를 누른다.

- **Load As 1st Engine**: 백(White)을 Gen20 엔진이 둔다. 사용자는 흑을 둔다.
- **Load As 2nd Engine**: 흑(Black)을 Gen20 엔진이 둔다. 사용자는 백을 둔다.

양쪽에 모두 같은 엔진을 등록하면 사람 대 엔진이 아니라 엔진 대 엔진이 된다. 직접 대국할 때는 한쪽에만 Gen20을 로드한다.

## 6. 대국 설정

- Engine move limit에서 Depth, Movetime 또는 Nodes 제한을 지정한다.
- 처음에는 2,000–5,000 nodes/move 또는 2–5초/수 정도로 시작한다.
- GUI의 게임 시작/플레이 기능으로 대국한다.
- 같은 모델을 백/흑 모두 시험하려면 게임을 다시 시작하고 Gen20을 반대편 엔진으로 로드한다.
- 기보는 Fairyground의 PGN 도구로 저장할 수 있다.

검색 자원 제한은 GUI가 외부 엔진에 보내는 UCI `go` 명령의 제한이다. GUI 설정을 바꿔도 Gen20 NNUE 파일이나 가중치는 수정되지 않는다.

## 7. 정상 연결 확인

아래 조건을 모두 확인한다.

1. 브라우저에서 Fairyground 보드가 표시된다.
2. External engines 섹션에 Engine management 버튼이 나타난다.
3. Gen20 엔진 로딩 이후 엔진 이름/작성자 정보가 표시된다.
4. M1 변형 선택 시 unsupported variant 경고가 나타나지 않는다.
5. 엔진이 실제 수를 두고, 엔진 로그에 다음 문구가 보인다.

```text
NNUE evaluation using .../gen20-data/augmentchess-m1.nnue enabled
```

엔진이 M1 변형을 지원하지 않는다는 경고가 표시되면 내장 WASM 엔진으로 fallback될 수 있다. 이 상태에서 진행하지 말고 엔진의 UCI 옵션과 변형 설정을 먼저 확인한다.

## 보안 및 제한

- Fairyground의 external engine backend는 인증을 제공하지 않으며 신뢰할 수 있는 사용자만 접속해야 한다. 이 설정은 두 포트를 loopback에 바인딩하고 SSH 터널만 허용한다.
- SSH 터널을 다른 사람과 공유하지 않는다.
- GUI와 engine server는 동일한 AugChess/Docker 파일시스템을 사용한다. Engine Executable Path, Working Directory, EvalFile은 모두 서버 쪽 절대 경로다.
- 브라우저의 variants.ini 업로드는 브라우저 내부 WASM 엔진의 변형 목록을 갱신한다. 외부 엔진 변형은 시작 wrapper의 `load` 명령으로 별도 등록한다.
- Fairground WASM 엔진이 M1 변형을 인식하더라도, 실제 대국 엔진으로 사용하는 것은 별도 등록한 AugChess M1 native binary다.
- 이 저장소 편집 환경에서는 사용자의 Docker 서버에서 npm install/build, SSH 터널 또는 브라우저 대국을 직접 실행할 수 없다. 설치/실행은 위 명령을 해당 Docker 환경에서 수행해야 한다.
