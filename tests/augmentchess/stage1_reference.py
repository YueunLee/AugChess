"""Independent Stage 1 movement oracle.

This module is an engine-independent semantic reference for focused fixtures.
It is not Fairy-Stockfish move generation, attack detection, make/undo,
serialization, evaluation, or search integration.
"""
from __future__ import annotations
from dataclasses import dataclass, replace
from typing import Optional

Square = tuple[int, int]
ORTHOGONAL = ((1, 0), (-1, 0), (0, 1), (0, -1))
DIAGONAL = ((1, 1), (1, -1), (-1, 1), (-1, -1))
KNIGHT = ((1, 2), (2, 1), (2, -1), (1, -2),
          (-1, -2), (-2, -1), (-2, 1), (-1, 2))


def inside(s: Square) -> bool:
    return 0 <= s[0] < 8 and 0 <= s[1] < 8


def add(a: Square, b: Square) -> Square:
    return a[0] + b[0], a[1] + b[1]


def scale(v: Square, n: int) -> Square:
    return v[0] * n, v[1] * n


@dataclass(frozen=True)
class Piece:
    kind: str
    color: str
    has_moved: bool = False

    def __post_init__(self):
        if self.color not in ("w", "b"):
            raise ValueError(f"invalid color: {self.color}")


@dataclass(frozen=True)
class Move:
    origin: Square
    destination: Square
    capture_square: Optional[Square] = None
    path: tuple[Square, ...] = ()
    promotion: bool = False
    herald_win: bool = False
    keep_turn: bool = False
    forced_piece_after: Optional[Square] = None
    pm_actions_done_after: int = 0


@dataclass(frozen=True)
class BerolinaEnPassant:
    allowed_color: str
    passed_square: Square
    victim_square: Square


@dataclass(frozen=True)
class PrimeManagerState:
    side_to_move: str = "w"
    forced_piece: Optional[Square] = None
    actions_done: int = 0


def _enemy(piece: Piece, color: str) -> bool:
    return piece.color != color


def generate_moves(
    board: dict[Square, Piece],
    origin: Square,
    *,
    en_passant: Optional[BerolinaEnPassant] = None,
    prime_state: Optional[PrimeManagerState] = None,
) -> list[Move]:
    """Generate Stage 1 pseudo-legal geometry; own-King safety is not filtered."""
    piece = board.get(origin)
    if piece is None:
        return []
    if (prime_state is not None and prime_state.forced_piece is not None
            and origin != prime_state.forced_piece):
        return []
    x, y = origin
    result: list[Move] = []

    def emit(dest, *, capture=None, path=(), promotion=False, herald_win=False,
             keep_turn=False, forced_piece_after=None, pm_actions_done_after=0):
        result.append(Move(
            origin, dest, capture, tuple(path), promotion, herald_win,
            keep_turn, forced_piece_after, pm_actions_done_after,
        ))

    if piece.kind == "BerolinaPawn":
        dy = 1 if piece.color == "w" else -1
        home = 1 if piece.color == "w" else 6
        last = 7 if piece.color == "w" else 0
        # Quiet: diagonal forward. Capture: straight forward.
        for dx in (-1, 1):
            one = (x + dx, y + dy)
            if inside(one) and one not in board:
                emit(one, path=(one,), promotion=one[1] == last)
                two = (x + 2 * dx, y + 2 * dy)
                if y == home and not piece.has_moved and inside(two) and two not in board:
                    emit(two, path=(one, two), promotion=two[1] == last)
        straight = (x, y + dy)
        if inside(straight):
            target = board.get(straight)
            if target is not None and _enemy(target, piece.color):
                emit(straight, capture=straight, path=(straight),
                     promotion=straight[1] == last)
            if (en_passant is not None
                    and en_passant.allowed_color == piece.color
                    and en_passant.passed_square == straight
                    and straight not in board):
                victim = board.get(en_passant.victim_square)
                # Opposing Berolina's diagonal double step leaves it one file
                # from the passed square; this pawn captures straight onto it.
                adjacent = (
                    abs(en_passant.victim_square[0] - straight[0]) == 1
                    and en_passant.victim_square[1] == straight[1] - dy
                )
                if (adjacent and victim is not None
                        and victim.kind == "BerolinaPawn"
                        and _enemy(victim, piece.color)):
                    emit(straight, capture=en_passant.victim_square, path=(straight,))

    elif piece.kind == "Monsignor":
        # Occupancy never blocks a diagonal ray; only the landing square matters.
        for direction in DIAGONAL:
            for distance in range(1, 4):
                dest = add(origin, scale(direction, distance))
                if not inside(dest):
                    break
                target = board.get(dest)
                if target is None:
                    emit(dest, path=(dest,))
                elif _enemy(target, piece.color):
                    emit(dest, capture=dest, path=(dest,))

    elif piece.kind == "Cannon":
        # A Cannon blocks the ray and is neither a hurdle nor a capture target.
        # Exactly one other occupied square is required as screen. The first
        # occupied square after that screen is the only possible capture target.
        for direction in ORTHOGONAL:
            screens, path = 0, []
            for distance in range(1, 8):
                dest = add(origin, scale(direction, distance))
                if not inside(dest):
                    break
                target = board.get(dest)
                path.append(dest)
                if target is None:
                    if screens == 1:
                        emit(dest, path=path)
                    continue
                if target.kind == "Cannon":
                    break
                if screens == 0:
                    screens = 1
                    continue
                if _enemy(target, piece.color):
                    emit(dest, capture=dest, path=path)
                break

    elif piece.kind == "Unicorn":
        # Any empty square is a quiet destination, regardless of blockers.
        for fx in range(8):
            for fy in range(8):
                dest = (fx, fy)
                if dest != origin and dest not in board:
                    emit(dest, path=(dest,))
        # Only Knight-offset enemy targets can be captured.
        for offset in KNIGHT:
            dest = add(origin, offset)
            target = board.get(dest) if inside(dest) else None
            if target is not None and _enemy(target, piece.color):
                emit(dest, capture=dest, path=(dest,))

    elif piece.kind == "Herald":
        enemy_kings = [sq for sq, other in board.items()
                       if other.kind == "King" and _enemy(other, piece.color)]
        for direction in ORTHOGONAL:
            for distance in range(1, 4):
                dest = add(origin, scale(direction, distance))
                if not inside(dest):
                    break
                if dest in board:
                    continue  # pass through; never land on or capture a piece
                wins = any(max(abs(dest[0] - k[0]), abs(dest[1] - k[1])) == 1
                           for k in enemy_kings)
                emit(dest, path=(dest,), herald_win=wins)

    elif piece.kind == "Cardinal":
        # Reflect bishop rays at edges; first occupied square terminates a ray.
        for initial in DIAGONAL:
            direction, current = initial, origin
            seen, path = {origin}, []
            while True:
                nx, ny = current[0] + direction[0], current[1] + direction[1]
                dx, dy = direction
                if not 0 <= nx < 8:
                    dx = -dx
                if not 0 <= ny < 8:
                    dy = -dy
                direction = (dx, dy)
                dest = add(current, direction)
                if not inside(dest) or dest in seen:
                    break
                seen.add(dest)
                path.append(dest)
                target = board.get(dest)
                if target is None:
                    emit(dest, path=path)
                    current = dest
                    continue
                if _enemy(target, piece.color):
                    emit(dest, capture=dest, path=path)
                break

    elif piece.kind == "PrimeMinister":
        state = prime_state or PrimeManagerState(side_to_move=piece.color)
        if state.side_to_move != piece.color:
            return []
        if state.forced_piece is not None and state.forced_piece != origin:
            return []
        for direction in ORTHOGONAL + DIAGONAL:
            dest = add(origin, direction)
            if not inside(dest):
                continue
            target = board.get(dest)
            if target is not None and not _enemy(target, piece.color):
                continue
            done = state.actions_done + 1
            keep = done < 2
            emit(dest, capture=dest if target is not None else None, path=(dest,),
                 keep_turn=keep, forced_piece_after=dest if keep else None,
                 pm_actions_done_after=done if keep else 0)

    elif piece.kind == "Hook":
        emitted = set()
        for first_direction in ORTHOGONAL:
            first_path = []
            for first_distance in range(1, 8):
                turn_square = add(origin, scale(first_direction, first_distance))
                if not inside(turn_square):
                    break
                blocker = board.get(turn_square)
                if blocker is not None:
                    if _enemy(blocker, piece.color) and turn_square not in emitted:
                        emit(turn_square, capture=turn_square,
                             path=(*first_path, turn_square))
                        emitted.add(turn_square)
                    break
                first_path.append(turn_square)
                if turn_square not in emitted:
                    emit(turn_square, path=first_path)
                    emitted.add(turn_square)
                # One left or right 90-degree turn, only at an empty square.
                turns = ((-first_direction[1], first_direction[0]),
                         (first_direction[1], -first_direction[0]))
                for turn_direction in turns:
                    second_path = []
                    for second_distance in range(1, 8):
                        dest = add(turn_square, scale(turn_direction, second_distance))
                        if not inside(dest):
                            break
                        target = board.get(dest)
                        path = (*first_path, *second_path, dest)
                        if target is None:
                            if dest not in emitted:
                                emit(dest, path=path)
                                emitted.add(dest)
                            second_path.append(dest)
                            continue
                        if _enemy(target, piece.color) and dest not in emitted:
                            emit(dest, capture=dest, path=path)
                            emitted.add(dest)
                        break
    else:
        raise ValueError(f"unsupported Stage 1 piece type: {piece.kind}")
    return result


def apply_berolina_move(board, move, *, side_to_move):
    """Apply a Berolina move; promotion choice is deliberately external."""
    piece = board.get(move.origin)
    if piece is None or piece.kind != "BerolinaPawn":
        raise ValueError("origin is not a BerolinaPawn")
    updated = dict(board)
    updated.pop(move.origin)
    if move.capture_square is not None:
        updated.pop(move.capture_square, None)
    updated[move.destination] = replace(piece, has_moved=True)
    ep = None
    if len(move.path) == 2 and abs(move.destination[0] - move.origin[0]) == 2:
        ep = BerolinaEnPassant(
            "b" if piece.color == "w" else "w", move.path[0], move.destination
        )
    return updated, ("b" if side_to_move == "w" else "w"), ep


def apply_prime_manager_move(board, move, state):
    """Apply one PM action and preserve/consume its continuation."""
    piece = board.get(move.origin)
    if piece is None or piece.kind != "PrimeMinister":
        raise ValueError("origin is not a PrimeMinister")
    updated = dict(board)
    updated.pop(move.origin)
    if move.capture_square is not None:
        updated.pop(move.capture_square, None)
    updated[move.destination] = replace(piece, has_moved=True)
    if move.keep_turn:
        next_state = PrimeManagerState(
            state.side_to_move, move.forced_piece_after, move.pm_actions_done_after
        )
    else:
        next_state = PrimeManagerState(
            "b" if state.side_to_move == "w" else "w", None, 0
        )
    return updated, next_state
