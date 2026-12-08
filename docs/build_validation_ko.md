# 빌드 및 검증 기록

검증일: 2026-12-08
기준 upstream: Fairy-Stockfish 4779441312a5ddfbee5e340ce46a6b95d23cd421

## 컴파일

| Toolchain | 명령 설정 | 결과 |
|---|---|---|
| GCC 14.2.0 | make -j4 ARCH=x86-64 COMP=gcc build | PASS |
| Clang 17 + LLD 17 | make -j4 ARCH=x86-64 COMP=clang EXTRALDFLAGS=-fuse-ld=lld build | PASS |

이 환경의 Clang 기본 linker 경로에는 LLVMgold plugin이 없어 기본 LTO 링크가 실패했다. 설치된 LLD를 linker로 지정하면 Release LTO 빌드가 완료된다. tools/build_and_test.sh는 COMP=clang일 때 LLD를 지정한다.

## Augment Chess 회귀 테스트

GCC와 Clang 빌드 각각에 대해 Fairy-Stockfish variant parser, 20개 정적 이동 프로필의 목적지 집합, Grasshopper hurdle, Berolina의 첫 이동 2칸 대각선 및 포획 방향, Beacon/Missionary quiet-only 이동 검사가 통과했다.

총 26개 integration checks: **26 PASS, 0 FAIL**.

## 엔진 smoke test

GCC Release 바이너리에서 upstream stockfish bench가 정상 종료했다.

- Nodes searched: 6,180,480
- Elapsed time: 약 5.6 s (현재 빌드 환경 기준)

이는 실행 및 기본 search smoke test이지, Augment Chess 플레이 강도 또는 V19 parity 검증이 아니다.

## 변경 범위

- Fairy-Stockfish C++ 소스 파일에는 변경을 가하지 않았다.
- Augment Chess 전용 변경은 외부 variant 설정, 테스트, 문서, 빌드 스크립트다.
- 빌드 오브젝트 파일은 배포 ZIP에 넣지 않는다. GCC Release 실행 파일은 engine/src/stockfish에 포함한다.
