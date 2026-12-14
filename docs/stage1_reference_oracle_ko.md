# Stage 1 참조 모델 및 테스트 상태

stage1_reference.py는 Stage 1의 기하 규칙을 분리해 검증하는 독립 Python oracle이다. 엔진 구현 전에 규칙 edge case를 고정하고 C++ 구현과 대조하기 위한 fixture로 추가했다.

포함된 항목:
- Berolina Pawn: 대각선 조용한 이동과 최초 두 칸 이동, 직진 포획, Berolina en passant의 중간 칸 착지 및 피해 폰 제거 위치, 승격 플래그
- Monsignor: 3칸 대각선 이동, 중간 점유 무시, 착지 칸만 포획
- Cannon: 정확히 하나의 non-Cannon hurdle, hurdle 뒤 조용한 착지, 다음 점유 칸에서만 포획, Cannon의 hurdle/target 제외
- Unicorn: 경로와 무관한 빈 칸 이동, Knight-offset 포획
- Herald: 직교 3칸, 중간 기물 통과, 비포획, 적 King 인접 착지 시 즉시 승리 표식
- Cardinal: 대각선 경계 반사, 첫 점유 칸에서 정지, 반복 경로 방지
- Prime Minister: 독립된 King-step 두 번, 첫 action 후 동일 플레이어 및 동일 기물 강제, 두 번째 후 턴 전환
- Hook: 직선 또는 1회 직각 회전, 중간 장애물 처리

검증 명령:
    python3 -m unittest discover -s tests/augmentchess -p 'test_stage1_reference.py' -v

현재 13개 테스트가 통과한다.

## 엄격한 범위

이 oracle은 Fairy-Stockfish 엔진 구현이 아니다. Pseudo-legal geometry 및 PM/Herald/En passant의 국소 상태 계약만 테스트한다. 다음을 통합하거나 검증하지 않는다:
- Fairy-Stockfish의 실제 Position::moves_from() / attacks_from() / legal filtering
- do_move() / undo_move(), Zobrist key, FEN 및 v19state 직렬화
- 왕 안전, 체크/체크메이트, Herald 승리의 search terminal propagation
- PM의 alpha-beta/negamax depth, qsearch 및 pruning 경로
- UCI 출력, variant parser, NNUE feature mapping, perft

따라서 이 PR을 Stage 1 구현 완료로 간주해서는 안 된다. 엔진 C++ 패치는 G0–G5c 적용 소스 트리에서 별도로 작성·빌드·검증되어야 한다.

## 미확정된 규칙 해석

Cannon이 경로상에 있을 때의 의미는 원문이 “포끼리는 넘거나 잡을 수 없음”이라고만 규정한다. oracle은 보수적으로 Cannon을 만나면 그 방향 ray를 차단한다. 이는 standard Xiangqi Cannon 의미를 자동으로 가져온 것이 아니며, C++ 구현 전에 명시적으로 확정해야 한다.