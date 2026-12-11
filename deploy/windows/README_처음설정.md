AugChess Fairyground Windows Launcher
======================================

이 폴더의 Windows 런처 파일 네 개를 같은 디렉터리에 저장한 뒤 사용한다.

- open_fairyground.cmd / open_fairyground.ps1: SSH 터널 생성 후 기본 브라우저로 Fairyground 열기
- close_fairyground.cmd / close_fairyground.ps1: 런처가 생성한 SSH 터널 종료

중요: 이 런처가 연결하는 SSH 서버는 Docker 컨테이너가 아니라 Docker 호스트다. Docker Compose가 컨테이너의 5015/5016 포트를 호스트의 127.0.0.1에 게시해야 한다.

1. SSH 별칭 등록
----------------

PowerShell에서 SSH config를 연다.

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.ssh" | Out-Null
notepad "$env:USERPROFILE\.ssh\config"
```

파일 끝에 아래 블록을 추가하고 HostName/User를 평소 Docker 호스트에 SSH 접속할 때 쓰는 값으로 바꾼다.

```sshconfig
Host augchess-fairyground
    HostName <Docker-host-IP-or-domain>
    User <Docker-host-SSH-account>
    LocalForward 5015 127.0.0.1:5015
    LocalForward 5016 127.0.0.1:5016
    ExitOnForwardFailure yes
    ServerAliveInterval 30
    ServerAliveCountMax 3
```

예를 들어 평소 `ssh alice@gpu.example.com`으로 접속한다면 HostName은 `gpu.example.com`, User는 `alice`다. HostName은 컨테이너의 hostname이 아니라 Docker 호스트의 SSH 주소다.

2. 공개키 인증 설정
-------------------

런처는 SSH를 숨은 백그라운드 프로세스로 실행하므로 비밀번호를 입력할 터미널이 없다. SSH의 BatchMode를 사용하므로 공개키 인증이 비대화형으로 성공해야 한다.

키 파일 확인:

```powershell
Test-Path "$env:USERPROFILE\.ssh\id_ed25519"
```

False라면 키 생성:

```powershell
ssh-keygen -t ed25519 -C "augchess-fairyground"
```

기본 저장 경로 `id_ed25519`를 사용한다. passphrase 설정을 권장한다.

공개키를 Docker 호스트의 해당 계정에 추가한다. placeholder를 실제 SSH 계정과 주소로 바꿔 실행한다.

```powershell
Get-Content "$env:USERPROFILE\.ssh\id_ed25519.pub" -Raw | ssh <SSH-계정>@<SSH-호스트> "umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys; chmod 700 ~/.ssh; chmod 600 ~/.ssh/authorized_keys"
```

이 명령은 공개키(.pub)만 `~/.ssh/authorized_keys` 뒤에 추가하며 기존 키를 덮어쓰지 않는다. 이때 서버 계정 비밀번호를 한 번 물어볼 수 있다. 개인키 `id_ed25519`는 서버에 복사하거나 공유하지 않는다.

passphrase를 설정한 키는 Windows OpenSSH agent에 올린다. PowerShell을 관리자 권한으로 열어 한 번 실행한다.

```powershell
Get-Service ssh-agent | Set-Service -StartupType Automatic
Start-Service ssh-agent
```

일반 PowerShell에서 실행한다.

```powershell
ssh-add "$env:USERPROFILE\.ssh\id_ed25519"
```

passphrase를 입력한다. passphrase 없는 키라면 agent 설정은 보통 필요하지 않다.

서버 host key 등록 및 SSH 공개키 로그인 테스트:

```powershell
ssh augchess-fairyground
```

처음 뜨는 host key fingerprint를 확인하고, 대상 서버가 맞으면 yes를 입력한다. 접속 후 원격 셸에서 `exit`를 입력한다. 이 단계에서 공개키 인증이 성공해야 한다. 암호를 계속 물어보면 키 등록 또는 agent를 점검한다.

3. 서버 실행과 Windows 런처 사용
--------------------------------

Docker 컨테이너 안의 AugChess 저장소 루트에서 Fairyground 서버를 시작한다.

```bash
FAIRYGROUND_BIND_HOST=0.0.0.0 bash scripts/start_fairyground_m1.sh
```

Windows에서 네 파일을 같은 폴더에 둔 뒤:

- `open_fairyground.cmd` 더블클릭: SSH 터널을 열고 HTTP 응답을 확인한 뒤 브라우저 자동 실행
- `close_fairyground.cmd` 더블클릭: 런처가 만든 SSH 터널만 종료

서버까지 중지하려면 컨테이너에서:

```bash
bash scripts/stop_fairyground_m1.sh
```

4. 로컬 포트가 충돌하는 경우
----------------------------

SSH config의 LocalForward 왼쪽 포트를 15015/15016으로 바꾼다.

```sshconfig
    LocalForward 15015 127.0.0.1:5015
    LocalForward 15016 127.0.0.1:5016
```

PowerShell에서 실행:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\open_fairyground.ps1 -LocalHttpPort 15015
```

브라우저 주소는 `http://localhost:15015`다.

문제 해결
---------

- 인증 실패: `ssh augchess-fairyground`로 직접 연결해 공개키/agent/host key를 확인한다.
- 응답 시간 초과: 컨테이너의 `start_fairyground_m1.sh`와 Docker host-loopback 포트 게시를 확인한다.
- 로컬 포트 사용 중: 충돌 프로세스를 종료하거나 위 대체 포트를 사용한다.
