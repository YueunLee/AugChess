"""Core state model and rules for the verified subset of Augment Chess.

This is intentionally strict: cards outside the explicitly implemented subset are
rejected instead of silently receiving ordinary-chess behavior.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from copy import deepcopy
from hashlib import blake2b
import json
import re
from typing import Any, Iterable, Optional

WHITE = "white"
BLACK = "black"
COLORS = (WHITE, BLACK)
FILES = "abcdefgh"
RANKS = "12345678"
# P pawn, N knight, B bishop, R rook, Q queen, K king;
# A amazon, C chancellor, M man, L archbishop, T transport tower,
# G killer, X immobile barrier, O beacon. Neutral cover pieces use color=None.
MINOR_PIECES = {"N", "B"}  # conservative subset of the site's broader glossary


def opponent(color: str) -> str:
    if color == WHITE:
        return BLACK
    if color == BLACK:
        return WHITE
    raise ValueError(f"Unknown color: {color!r}")


def sq_to_i(square: str) -> int:
    if not isinstance(square, str) or not re.fullmatch(r"[a-h][1-8]", square):
        raise ValueError(f"Invalid algebraic square: {square!r}")
    return (8 - int(square[1])) * 8 + FILES.index(square[0])


def i_to_sq(index: int) -> str:
    if not isinstance(index, int) or not 0 <= index < 64:
        raise ValueError(f"Invalid square index: {index!r}")
    return f"{FILES[index % 8]}{8 - index // 8}"


def _piece_from_dict(raw: dict[str, Any]) -> "Piece":
    return Piece(
        kind=str(raw["kind"]).upper(), color=raw.get("color"),
        has_moved=bool(raw.get("has_moved", False)),
        statuses=deepcopy(raw.get("statuses", {})),
        uid=str(raw.get("uid", "")),
        expires_at_ply=raw.get("expires_at_ply"),
        extra=deepcopy(raw.get("extra", {})),
    )


@dataclass
class Piece:
    kind: str
    color: Optional[str]
    has_moved: bool = False
    statuses: dict[str, Any] = field(default_factory=dict)
    uid: str = ""
    expires_at_ply: Optional[int] = None
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"kind": self.kind, "color": self.color,
                               "has_moved": self.has_moved}
        if self.statuses:
            out["statuses"] = self.statuses
        if self.uid:
            out["uid"] = self.uid
        if self.expires_at_ply is not None:
            out["expires_at_ply"] = self.expires_at_ply
        if self.extra:
            out["extra"] = self.extra
        return out


@dataclass
class State:
    board: list[Optional[Piece]] = field(default_factory=lambda: [None] * 64)
    turn: str = WHITE
    castling: str = "KQkq"
    ep_square: Optional[int] = None
    halfmove_clock: int = 0
    ply_count: int = 0
    fullmove_number: int = 1
    turns_taken: dict[str, int] = field(default_factory=lambda: {WHITE: 0, BLACK: 0})
    cards: dict[str, list[dict[str, Any]]] = field(default_factory=lambda: {WHITE: [], BLACK: []})
    history: list[str] = field(default_factory=list)
    _history_context_cache: Optional[str] = field(default=None, repr=False, compare=False)
    check_count: dict[str, int] = field(default_factory=lambda: {WHITE: 0, BLACK: 0})
    pending: list[dict[str, Any]] = field(default_factory=list)
    outcome: Optional[dict[str, Any]] = None

    def clone(self) -> "State":
        """Clone mutable state with explicit copies of hot-path structures.

        Generic ``deepcopy(State)`` repeatedly walks dataclass metadata and immutable
        fields at every search node. Piece-owned dictionaries and effect/card records are
        still deeply copied, but the 64-square board and scalar counters are copied
        directly to reduce per-node overhead.
        """
        board = [
            None if p is None else Piece(
                p.kind, p.color, p.has_moved, deepcopy(p.statuses), p.uid,
                p.expires_at_ply, deepcopy(p.extra)
            )
            for p in self.board
        ]
        return State(
            board=board, turn=self.turn, castling=self.castling, ep_square=self.ep_square,
            halfmove_clock=self.halfmove_clock, ply_count=self.ply_count,
            fullmove_number=self.fullmove_number, turns_taken=self.turns_taken.copy(),
            cards=deepcopy(self.cards), history=self.history.copy(),
            _history_context_cache=self._history_context_cache,
            check_count=self.check_count.copy(), pending=deepcopy(self.pending),
            outcome=deepcopy(self.outcome),
        )

    def piece_at(self, square: str | int) -> Optional[Piece]:
        idx = sq_to_i(square) if isinstance(square, str) else square
        return self.board[idx]

    def put(self, square: str | int, piece: Optional[Piece]) -> None:
        idx = sq_to_i(square) if isinstance(square, str) else square
        self.board[idx] = piece

    def locate_kings(self) -> dict[str, Optional[int]]:
        out: dict[str, Optional[int]] = {WHITE: None, BLACK: None}
        for i, p in enumerate(self.board):
            if p and p.kind == "K" and p.color in COLORS:
                out[p.color] = i
        return out

    def all_pieces(self, color: Optional[str] = None) -> Iterable[tuple[int, Piece]]:
        for i, p in enumerate(self.board):
            if p is not None and (color is None or p.color == color):
                yield i, p

    def card_instances(self, color: str, card_id: Optional[str] = None) -> list[dict[str, Any]]:
        items = self.cards.get(color, [])
        return [x for x in items if card_id is None or x.get("id") == card_id]

    def to_dict(self) -> dict[str, Any]:
        board: dict[str, Any] = {}
        for i, p in enumerate(self.board):
            if p is not None:
                board[i_to_sq(i)] = p.to_dict()
        out: dict[str, Any] = {
            "schema_version": 1, "board": board, "turn": self.turn,
            "castling": self.castling, "ep_square": i_to_sq(self.ep_square) if self.ep_square is not None else None,
            "halfmove_clock": self.halfmove_clock, "ply_count": self.ply_count,
            "fullmove_number": self.fullmove_number, "turns_taken": self.turns_taken,
            "cards": self.cards, "history": self.history,
            "check_count": self.check_count, "pending": self.pending,
            "outcome": self.outcome,
        }
        return out

    def position_key(self) -> str:
        """Canonical position identity for repetition, normalized for timed effects.

        Absolute ply/turn counters are omitted where only their remaining duration matters.
        This prevents an otherwise identical position from being treated as different merely
        because it occurred later in the same game.
        """
        board = []
        for i, p in enumerate(self.board):
            if p is None:
                continue
            statuses = deepcopy(p.statuses)
            if "frozen_until_ply" in statuses:
                statuses["frozen_remaining_plies"] = max(0, int(statuses.pop("frozen_until_ply")) - self.ply_count)
            if "beacon_activated_at_ply" in statuses:
                statuses["beacon_elapsed_plies"] = max(0, self.ply_count - int(statuses.pop("beacon_activated_at_ply")))
            expires_in = None if p.expires_at_ply is None else max(0, int(p.expires_at_ply) - self.ply_count)
            board.append([i, p.kind, p.color, p.has_moved, statuses, expires_in, p.extra])
        try:
            from .cards import CARD_META
        except Exception:
            CARD_META = {}
        normalized_cards = {}
        for color in COLORS:
            normalized_cards[color] = []
            for card in self.cards.get(color, []):
                cid = card.get("id")
                meta = CARD_META.get(cid, {})
                earliest = card.get("available_from_turn")
                if earliest is None:
                    earliest = int(card.get("acquired_turn_count", self.turns_taken.get(color, 0)))
                    if meta.get("category") in {"MIDDLE", "END"}:
                        earliest += 1
                item = {"id": cid, "used": bool(card.get("used", False)),
                        "ready_in_own_turns": max(0, int(earliest) - self.turns_taken.get(color, 0))}
                for k, v in card.items():
                    if k not in {"id", "used", "available_from_turn", "acquired_turn_count"}:
                        item[k] = v
                normalized_cards[color].append(item)
        normalized_pending = []
        uid_to_square = {p.uid: i_to_sq(i) for i, p in enumerate(self.board) if p is not None and p.uid}
        for event in self.pending:
            item = deepcopy(event)
            owner = item.get("owner")
            if "bind_on_turn_count" in item and owner in COLORS:
                item["bind_in_own_turns"] = max(0, int(item.pop("bind_on_turn_count")) - self.turns_taken.get(owner, 0))
            if item.get("target_uid"):
                item["target_square_now"] = uid_to_square.get(item.pop("target_uid"))
            normalized_pending.append(item)
        payload = {
            "board": board, "turn": self.turn, "castling": self.castling,
            "ep_square": self.ep_square, "cards": normalized_cards,
            "pending": normalized_pending, "outcome": self.outcome,
        }
        if any(c.get("id") in {"penta-check", "penta_check"} for color in COLORS for c in self.cards.get(color, [])):
            payload["check_count"] = self.check_count
        blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return blake2b(blob.encode("utf-8"), digest_size=16).hexdigest()

    def transposition_key(
        self, current_position_key: Optional[str] = None, *, include_history: bool = True
    ) -> str:
        """Hash the current position and draw context for a transposition table.

        A position key alone misses 50-move and repetition context. ``include_history=False``
        is useful for sharing move-ordering information across paths; cached scores must
        then be accepted only when :meth:`repetition_context_key` also matches.
        """
        context = {
            "position": current_position_key or self.position_key(),
            "halfmove_clock": min(100, self.halfmove_clock),
        }
        if include_history:
            from collections import Counter
            context["history_counts"] = sorted(Counter(self.history).items())
        blob = json.dumps(context, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return blake2b(blob.encode("utf-8"), digest_size=16).hexdigest()

    @staticmethod
    def _extend_history_digest(previous: str, position_key: str) -> str:
        blob = (previous + ":" + position_key).encode("utf-8")
        return blake2b(blob, digest_size=16).hexdigest()

    def repetition_context_key(self) -> str:
        """Return an order-sensitive digest of history, cached and append-updated in O(1).

        Order sensitivity is conservative: two paths with equal occurrence counts but
        different order need not share cached scores. The current state's draw result is
        therefore reused only for an identical history sequence.
        """
        if self._history_context_cache is None:
            digest = blake2b(b"augment-chess-history-v1", digest_size=16).hexdigest()
            for key in self.history:
                digest = self._extend_history_digest(digest, key)
            self._history_context_cache = digest
        return self._history_context_cache

    def append_history(self, position_key: str) -> None:
        digest = self.repetition_context_key()
        self.history.append(position_key)
        self._history_context_cache = self._extend_history_digest(digest, position_key)

    def reset_history_context_cache(self) -> None:
        """Invalidate derived history data after loading/replacing history externally."""
        self._history_context_cache = None

    def state_hash(self) -> str:
        """Exact serialized-state hash, useful for diagnostics and round-trip tests."""
        blob = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return blake2b(blob.encode("utf-8"), digest_size=16).hexdigest()


INITIAL_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def parse_fen(fen: str) -> State:
    fields = fen.strip().split()
    if len(fields) != 6:
        raise ValueError("FEN must have six fields")
    board_field, turn_field, castling, ep_field, halfmove, fullmove = fields
    s = State()
    rows = board_field.split("/")
    if len(rows) != 8:
        raise ValueError("FEN board must have eight ranks")
    for r, row in enumerate(rows):
        c = 0
        for ch in row:
            if ch.isdigit():
                c += int(ch)
                continue
            if ch.lower() not in "pnbrqk":
                raise ValueError(f"Unsupported piece in FEN: {ch}")
            if c >= 8:
                raise ValueError("FEN rank overflow")
            s.board[r * 8 + c] = Piece(ch.upper(), WHITE if ch.isupper() else BLACK,
                                       has_moved=True)
            c += 1
        if c != 8:
            raise ValueError(f"FEN rank {8-r} has {c} files, expected 8")
    s.turn = WHITE if turn_field == "w" else BLACK if turn_field == "b" else ""
    if not s.turn:
        raise ValueError("FEN side to move must be w or b")
    s.castling = "" if castling == "-" else castling
    # FEN castling rights are authoritative about the original king/rook movement.
    for square, right in (("e1", {"K", "Q"}), ("h1", {"K"}), ("a1", {"Q"}),
                          ("e8", {"k", "q"}), ("h8", {"k"}), ("a8", {"q"})):
        p = s.piece_at(square)
        if p is not None and p.kind in {"K", "R"}:
            p.has_moved = not any(x in s.castling for x in right)
    s.ep_square = None if ep_field == "-" else sq_to_i(ep_field)
    s.halfmove_clock = int(halfmove)
    s.fullmove_number = int(fullmove)
    s.ply_count = max(0, 2 * (s.fullmove_number - 1) + (1 if s.turn == BLACK else 0))
    s.turns_taken = {WHITE: (s.ply_count + 1) // 2, BLACK: s.ply_count // 2}
    s.history = [s.position_key()]
    s.reset_history_context_cache()
    return s


def initial_state(cards: Optional[dict[str, list[dict[str, Any]]]] = None) -> State:
    s = parse_fen(INITIAL_FEN)
    # FEN cannot encode original movement history precisely; castling flags are
    # corrected for the untouched initial position.
    for i, p in enumerate(s.board):
        if p:
            p.has_moved = False
            p.uid = f"p{i:02d}"
    s.cards = deepcopy(cards if cards is not None else {WHITE: [], BLACK: []})
    add_acquired_card_effects(s)
    process_turn_start(s, s.turn)
    s.history = [s.position_key()]
    s.reset_history_context_cache()
    return s


def state_from_dict(raw: dict[str, Any]) -> State:
    if "fen" in raw and not raw.get("board"):
        s = parse_fen(str(raw["fen"]))
        other = dict(raw)
        other.pop("fen", None)
        return _merge_state_fields(s, other)
    s = State()
    board = raw.get("board", {})
    if isinstance(board, list):
        if len(board) != 64:
            raise ValueError("board list must have 64 entries")
        for i, p in enumerate(board):
            if p is not None:
                s.board[i] = _piece_from_dict(p)
    elif isinstance(board, dict):
        for sq, p in board.items():
            s.board[sq_to_i(sq)] = _piece_from_dict(p)
    else:
        raise ValueError("board must be an algebraic-square mapping or 64-item list")
    return _merge_state_fields(s, raw)


def _merge_state_fields(s: State, raw: dict[str, Any]) -> State:
    # Draft snapshots do not describe a playable position and are out of scope.
    # A legacy "mode" label is deliberately ignored: search depends on the supplied
    # board/card state, not the mode used to obtain that state.
    if raw.get("phase") == "draft" or raw.get("draft") not in (None, {}):
        raise ValueError("Draft states are out of scope; provide a resolved board-and-card state")
    if "turn" in raw:
        s.turn = raw["turn"]
    if s.turn not in COLORS:
        raise ValueError("turn must be 'white' or 'black'")
    s.castling = raw.get("castling", s.castling)
    ep = raw.get("ep_square", s.ep_square)
    s.ep_square = sq_to_i(ep) if isinstance(ep, str) else ep
    s.halfmove_clock = int(raw.get("halfmove_clock", s.halfmove_clock))
    s.ply_count = int(raw.get("ply_count", s.ply_count))
    s.fullmove_number = int(raw.get("fullmove_number", s.fullmove_number))
    s.turns_taken = deepcopy(raw.get("turns_taken", s.turns_taken))
    s.cards = deepcopy(raw.get("cards", s.cards))
    # Last Stand is an immediate passive transformation, so a resolved state
    # containing this card cannot still expose ordinary allied pawns.
    for color in COLORS:
        if card_in_hand(s, color, "last-stand") is not None:
            for _, piece in s.all_pieces(color):
                if piece.kind == "P":
                    piece.kind = "G"
                    piece.has_moved = True
    s.history = list(raw.get("history", s.history))
    s.reset_history_context_cache()
    s.check_count = deepcopy(raw.get("check_count", s.check_count))
    s.pending = deepcopy(raw.get("pending", s.pending))
    s.outcome = deepcopy(raw.get("outcome", s.outcome))
    # Stable ids are required by delayed effects such as Seal.
    for i, p in enumerate(s.board):
        if p is not None and not p.uid:
            p.uid = f"loaded-{i:02d}"
    from .card_ports_batch4 import initialize_fourth_passives
    from .card_ports_batch5 import initialize_fifth_passives
    from .card_ports_batch6 import initialize_sixth_passives
    initialize_fourth_passives(s)
    initialize_fifth_passives(s)
    initialize_sixth_passives(s)
    validate_state(s, strict_cards=False)
    if not s.history:
        s.history = [s.position_key()]
        s.reset_history_context_cache()
    return s


def validate_state(s: State, strict_cards: bool = True) -> None:
    if s.turn not in COLORS:
        raise ValueError("turn must be 'white' or 'black'")
    if len(s.board) != 64:
        raise ValueError("board must contain 64 squares")
    for _, p in s.all_pieces():
        if p.color not in (WHITE, BLACK, None):
            raise ValueError(f"Invalid piece color: {p.color!r}")
        if p.color is None and p.kind != "COVER":
            raise ValueError("Only neutral COVER pieces are supported")
        if p.color is not None and p.color not in COLORS:
            raise ValueError("invalid color")
    if strict_cards:
        from .cards import assert_cards_supported
        assert_cards_supported(s)


def card_in_hand(s: State, color: str, card_id: str) -> Optional[dict[str, Any]]:
    matches = s.card_instances(color, card_id)
    return matches[0] if matches else None


def card_is_available(s: State, color: str, card_id: str) -> bool:
    card = card_in_hand(s, color, card_id)
    if card is None or card.get("used", False):
        return False
    from .cards import CARD_META
    meta = CARD_META.get(card_id)
    if meta is None or not meta.get("implemented", False) or not meta.get("enabled", False) or meta.get("passive", False):
        return False
    earliest = card.get("available_from_turn")
    if earliest is None:
        acquired_at = int(card.get("acquired_turn_count", s.turns_taken.get(color, 0)))
        earliest = acquired_at + (1 if meta.get("category") in {"MIDDLE", "END"} else 0)
    return s.turns_taken.get(color, 0) >= int(earliest)


def _xy(idx: int) -> tuple[int, int]:
    return idx // 8, idx % 8


def _idx(r: int, c: int) -> Optional[int]:
    return r * 8 + c if 0 <= r < 8 and 0 <= c < 8 else None


def _pending_effect(s: State, kind: str, owner: Optional[str] = None) -> Optional[dict[str, Any]]:
    for effect in s.pending:
        if effect.get("kind") != kind:
            continue
        if owner is not None and effect.get("owner") != owner:
            continue
        if effect.get("expires_at_ply") is not None and s.ply_count >= int(effect["expires_at_ply"]):
            continue
        if effect.get("expires_at_turn_count") is not None and effect.get("target_color") in COLORS:
            target_color = effect["target_color"]
            if s.turns_taken.get(target_color, 0) >= int(effect["expires_at_turn_count"]):
                continue
        if effect.get("expires_at_turn_count") is not None and effect.get("target_color") not in COLORS and owner in COLORS:
            if s.turns_taken.get(owner, 0) >= int(effect["expires_at_turn_count"]):
                continue
        return effect
    return None


def _status_expired_by_turn(s: State, p: Piece, key: str) -> bool:
    until = p.statuses.get(key)
    if until is None or p.color not in COLORS:
        return False
    return s.turns_taken.get(p.color, 0) >= int(until)


def _piece_is_protected(s: State, target: Piece) -> bool:
    if target.statuses.get("protected_until_move") or target.statuses.get("protected") or target.statuses.get("queens_gambit_protected"):
        return True
    until_ply = target.statuses.get("protected_until_ply")
    if until_ply is not None and s.ply_count < int(until_ply):
        return True
    until_turn = target.statuses.get("protected_until_turn_count")
    if until_turn is not None and target.color in COLORS and s.turns_taken.get(target.color, 0) < int(until_turn):
        return True
    if target.statuses.get("frontline_rook_protection") and target.kind == "R" and not target.has_moved:
        return True
    stake_until = target.statuses.get("staked_until_turn_count")
    if stake_until is not None and target.color in COLORS and s.turns_taken.get(target.color, 0) >= int(stake_until):
        return True
    return False


def _can_be_captured(s: State, target: Piece) -> bool:
    if target.color is None or target.kind == "COVER":
        return False
    if target.statuses.get("submerged_until_ply") is not None and s.ply_count < int(target.statuses["submerged_until_ply"]):
        return False
    stealth_owner = target.statuses.get("stealth_owner")
    if stealth_owner in COLORS and s.turn != stealth_owner:
        return False
    # Campfire protects allied pieces on adjacent squares from capture.
    for camp_idx, camp in s.all_pieces(target.color):
        if camp.kind == "CAMP":
            cr, cc = _xy(camp_idx)
            ti = next((i for i, piece in enumerate(s.board) if piece is target), None)
            if ti is not None:
                tr, tc = _xy(ti)
                if max(abs(cr-tr), abs(cc-tc)) <= 1 and ti != camp_idx:
                    return False
    if int(target.statuses.get("evasion_charges", 0)) > 0:
        return False
    if "frozen_until_ply" in target.statuses and s.ply_count < int(target.statuses["frozen_until_ply"]):
        return False
    if _piece_is_protected(s, target):
        return False
    if target.statuses.get("stealth_until_ply") is not None and s.ply_count < int(target.statuses["stealth_until_ply"]):
        return False
    # Camouflage protects a side's pieces while they stand on its matching tile colour.
    if target.color in COLORS and any(
        e.get("kind") == "camouflage-color" and e.get("owner") == target.color
        for e in s.pending
    ):
        idx = next((i for i, piece in enumerate(s.board) if piece is target), None)
        if idx is not None:
            parity = _square_parity(idx)
            if parity == (1 if target.color == WHITE else 0):
                return False
    if target.color in COLORS:
        # Initiative protects the card owner's pieces against captures during the
        # opponent's first eight turns. The counter is state-local, not wall-clock.
        if card_in_hand(s, target.color, "initiative") is not None:
            attacker = opponent(target.color)
            if s.turns_taken.get(attacker, 0) < 8:
                return False
    if target.kind == "K":
        # Barrier passively protects the owner's king while a barrier survives.
        if any(p.kind == "X" and p.color == target.color for _, p in s.all_pieces()):
            return False
    return True


def _empty_or_enemy(s: State, src: int, dst: int, color: str) -> bool:
    t = s.board[dst]
    if t is None:
        return True
    return t.color == opponent(color) and _can_be_captured(s, t)


def _append_slide(s: State, src: int, color: str, directions: Iterable[tuple[int, int]],
                  out: list[dict[str, Any]], max_steps: int = 7) -> None:
    r, c = _xy(src)
    for dr, dc in directions:
        for step in range(1, max_steps + 1):
            dst = _idx(r + dr * step, c + dc * step)
            if dst is None:
                break
            t = s.board[dst]
            if t is None:
                out.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst)})
                continue
            if t.color == opponent(color) and _can_be_captured(s, t):
                out.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst)})
            # friendly, neutral, protected, or frozen occupants block ray movement.
            break


def _extend_piece_moves(s: State, src: int, moves: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Apply the explicitly ported movement modifiers to one piece's candidates."""
    p = s.board[src]
    if p is None or p.color not in COLORS:
        return moves
    color, enemy = p.color, opponent(p.color)
    r, c = _xy(src)
    orth = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    diag = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
    knight = [(2, 1), (2, -1), (-2, 1), (-2, -1), (1, 2), (1, -2), (-1, 2), (-1, -2)]
    king_dirs = orth + diag

    # Berolina-style pawn conversion: diagonal quiet movement, straight capture.
    if p.kind == "P" and card_in_hand(s, color, "pawn-conversion") is not None:
        moves = []
        dr = -1 if color == WHITE else 1
        for dc in (-1, 1):
            dst = _idx(r + dr, c + dc)
            if dst is not None and s.board[dst] is None:
                _push_pawn_destination(s, moves, src, dst)
        dst = _idx(r + dr, c)
        if dst is not None and s.board[dst] is not None and s.board[dst].color == enemy and _can_be_captured(s, s.board[dst]):
            _push_pawn_destination(s, moves, src, dst)

    # Corner Kick grants bishop movement to knights in the outer 2x2 squares.
    if p.kind == "N" and card_in_hand(s, color, "corner-kick") is not None and r in {0, 1, 6, 7} and c in {0, 1, 6, 7}:
        _append_slide(s, src, color, diag, moves)

    # King of the Hill makes a king an amazon while standing on the central 2x2.
    if p.kind == "K" and card_in_hand(s, color, "king-of-the-hill") is not None and r in {3, 4} and c in {3, 4}:
        _append_slide(s, src, color, orth + diag, moves)
        for dr, dc in knight:
            dst = _idx(r + dr, c + dc)
            if dst is not None and _empty_or_enemy(s, src, dst, color):
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst)})

    # Horse Riding adds knight movement to the king for the next move after activation.
    if p.kind == "K" and _pending_effect(s, "horse-riding", owner=color):
        for dr, dc in knight:
            dst = _idx(r + dr, c + dc)
            if dst is not None and _empty_or_enemy(s, src, dst, color):
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "horse_riding"})

    # Royal Command lets all allied pieces make a king-step in addition to their normal move.
    if _pending_effect(s, "royal-command", owner=color):
        for dr, dc in king_dirs:
            dst = _idx(r + dr, c + dc)
            if dst is not None and _empty_or_enemy(s, src, dst, color):
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "royal_command"})

    # Overtake permits a rook to pass through allied pieces, but not capture them.
    if p.kind == "R" and _pending_effect(s, "overtake", owner=color):
        for dr, dc in orth:
            seen_friend = False
            for step in range(1, 8):
                dst = _idx(r + dr * step, c + dc * step)
                if dst is None:
                    break
                target = s.board[dst]
                if target is None:
                    if seen_friend:
                        moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "overtake"})
                    continue
                if target.color == color:
                    seen_friend = True
                    continue
                if target.color == enemy and _can_be_captured(s, target):
                    moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "overtake"})
                break

    # Bishop Infiltration permits one intervening blocker to be jumped, without capturing it.
    if p.kind == "B" and _pending_effect(s, "bishop-infiltration", owner=color):
        for dr, dc in diag:
            blocker_passed = False
            for step in range(1, 8):
                dst = _idx(r + dr * step, c + dc * step)
                if dst is None:
                    break
                target = s.board[dst]
                if target is None:
                    if blocker_passed:
                        moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "bishop_infiltration"})
                    continue
                if not blocker_passed:
                    blocker_passed = True
                    continue
                break

    # Basic Training grants an additional pawn-style forward step/diagonal capture.
    if p.statuses.get("learns_pawn_move"):
        dr = -1 if color == WHITE else 1
        dst = _idx(r + dr, c)
        if dst is not None and s.board[dst] is None:
            moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "basic_training"})
        for dc in (-1, 1):
            dst = _idx(r + dr, c + dc)
            if dst is not None and s.board[dst] is not None and s.board[dst].color == enemy and _can_be_captured(s, s.board[dst]):
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "basic_training"})

    # Highway lets any piece currently on b/g travel vertically as a rook.
    if c in {1, 6} and any(e.get("kind") == "highway" for e in s.pending):
        for dr in (-1, 1):
            for distance in range(1, 8):
                dst = _idx(r + dr*distance, c)
                if dst is None: break
                occupant = s.board[dst]
                if occupant is None:
                    moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "highway"})
                    continue
                if occupant.color == enemy and _can_be_captured(s, occupant):
                    moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "highway"})
                break

    # Snipe lets a bishop jump a single pawn for the remaining ply.
    if p.kind == "B" and _pending_effect(s, "snipe", owner=color) is not None:
        for dr, dc in diag:
            first = _idx(r+dr, c+dc)
            second = _idx(r+2*dr, c+2*dc)
            if first is None or second is None: continue
            blocker = s.board[first]
            landing = s.board[second]
            if blocker is not None and blocker.kind == "P" and landing is not None and landing.color == enemy and _can_be_captured(s, landing):
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(second), "special": "snipe"})
            elif blocker is not None and blocker.kind == "P" and landing is None:
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(second), "special": "snipe"})

    # Relay/Solidarity swaps are legal moves that consume a normal turn.
    for kind, allowed in (("relay", None), ("solidarity", {"N", "B", "L", "C"})):
        if any(e.get("kind") == kind and e.get("owner") == color and s.ply_count < int(e.get("expires_at_ply", s.ply_count+1)) for e in s.pending):
            if allowed is None or p.kind in allowed:
                for j, q in s.all_pieces(color):
                    if j != src and q.kind != "K" and (allowed is None or q.kind in allowed) and _same_ray(src, j):
                        moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(j), "special": f"{kind}_swap"})

    # Locust-style grasshopper movement from an original square before first move
    # is represented independently from the active Grasshopper transformation.
    if not p.has_moved and card_in_hand(s, color, "locust-swarm") is not None and p.kind in {"N", "B", "R"}:
        for dr, dc in orth + diag:
            blocker_seen = False
            for distance in range(1, 8):
                dst = _idx(r+dr*distance, c+dc*distance)
                if dst is None: break
                occupant = s.board[dst]
                if not blocker_seen:
                    if occupant is None: continue
                    blocker_seen = True; continue
                if occupant is None or (occupant.color == enemy and _can_be_captured(s, occupant)):
                    moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "locust_swarm"})
                break

    # Vanguard: when exactly one allied pawn is furthest advanced, it can also
    # move one forward-diagonal square quietly.
    if p.kind == "P" and card_in_hand(s, color, "vanguard") is not None:
        pawns = [(i, q) for i, q in s.all_pieces(color) if q.kind == "P"]
        if pawns:
            progress = lambda i: (-_xy(i)[0] if color == WHITE else _xy(i)[0])
            best = max(progress(i) for i, _ in pawns)
            leaders = [i for i, _ in pawns if progress(i) == best]
            if leaders == [src]:
                dr = -1 if color == WHITE else 1
                for dc in (-1, 1):
                    dst = _idx(r + dr, c + dc)
                    if dst is not None and s.board[dst] is None:
                        _push_pawn_destination(s, moves, src, dst)

    # Proficiency permits a pawn on the penultimate rank to capture forward.
    if p.kind == "P" and card_in_hand(s, color, "proficiency") is not None:
        dr = -1 if color == WHITE else 1
        penultimate = 1 if color == WHITE else 6
        dst = _idx(r + dr, c)
        if r == penultimate and dst is not None and s.board[dst] is not None and s.board[dst].color == enemy and _can_be_captured(s, s.board[dst]):
            _push_pawn_destination(s, moves, src, dst)

    # Breakthrough Order temporarily allows forward pawn captures.
    if p.kind == "P" and _pending_effect(s, "breakthrough-order", owner=color):
        dr = -1 if color == WHITE else 1
        dst = _idx(r + dr, c)
        if dst is not None and s.board[dst] is not None and s.board[dst].color == enemy and _can_be_captured(s, s.board[dst]):
            moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "breakthrough_capture"})

    # E4 grants one non-capturing relocation to e4 for White or e5 for Black.
    if card_is_available(s, color, "e4"):
        square = "e4" if color == WHITE else "e5"
        dst = sq_to_i(square)
        if s.board[dst] is None and dst != src:
            moves.append({"type": "move", "from": i_to_sq(src), "to": square, "special": "card_e4"})

    # Symmetry allows a one-off same-rank reflection across the vertical center line.
    if card_is_available(s, color, "symmetry"):
        dst = _idx(r, 7 - c)
        if dst is not None and dst != src and s.board[dst] is None:
            moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "card_symmetry"})

    # Loyalist lets a selected piece relocate to an empty square adjacent to its king.
    if card_is_available(s, color, "loyalist"):
        king_idx = s.locate_kings()[color]
        if king_idx is not None:
            kr, kc = _xy(king_idx)
            for dr, dc in king_dirs:
                dst = _idx(kr + dr, kc + dc)
                if dst is not None and s.board[dst] is None and dst != src:
                    moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "loyalist"})

    # Filters common to multiple cards/statuses.
    filtered = []
    for move in moves:
        dst = sq_to_i(move["to"])
        target = s.board[dst]
        is_capture = target is not None and target.color == enemy and _can_be_captured(s, target)
        if is_capture and int(p.statuses.get("capture_count", 0)) >= 3 and card_in_hand(s, color, "saturation") is not None:
            continue
        max_slide_until = p.statuses.get("max_slide_until_turn_count")
        if p.kind in {"R", "B", "Q"} and max_slide_until is not None and s.turns_taken.get(color, 0) < int(max_slide_until):
            sr, sc = _xy(src); tr, tc = _xy(dst)
            if max(abs(tr-sr), abs(tc-sc)) > 1:
                continue
        cannot_capture_until = p.statuses.get("cannot_capture_until_turn_count")
        if is_capture and cannot_capture_until is not None and s.turns_taken.get(color, 0) < int(cannot_capture_until):
            continue
        cannot_capture_until = p.statuses.get("no_capture_until_turn_count")
        if is_capture and cannot_capture_until is not None and s.turns_taken.get(color, 0) < int(cannot_capture_until):
            continue
        if p.kind == "K" and is_capture and target.kind == "Q" and card_in_hand(s, target.color, "overwhelm") is not None:
            continue
        # Majesty prevents enemy rooks/queens from entering any king-adjacent square.
        if p.kind in {"R", "Q"}:
            protected_king = s.locate_kings()[enemy]
            if protected_king is not None and card_in_hand(s, enemy, "majesty") is not None:
                kr, kc = _xy(protected_king)
                tr, tc = _xy(dst)
                if max(abs(kr - tr), abs(kc - tc)) <= 1:
                    continue
        # Fianchetto: enemy pawns cannot enter the diagonals of a bishop on a
        # standard fianchetto square.
        if p.kind == "P":
            blocked = False
            for bishop_sq, bishop in s.all_pieces(enemy):
                if bishop.kind != "B" or card_in_hand(s, enemy, "fianchetto") is None:
                    continue
                br, bc = _xy(bishop_sq)
                if (br, bc) not in {(1, 1), (1, 6), (6, 1), (6, 6)}:
                    continue
                if abs(br - _xy(dst)[0]) == abs(bc - _xy(dst)[1]) and dst != bishop_sq:
                    blocked = True
                    break
            if blocked:
                continue
        # Taunt disables backward-rank moves for the targeted side's next action.
        taunt = _pending_effect(s, "taunt")
        if taunt and taunt.get("target_color") == color:
            sr, _ = _xy(src); tr, _ = _xy(dst)
            if (color == WHITE and tr > sr) or (color == BLACK and tr < sr):
                continue
        filtered.append(move)

    # Ice Sheet: affected sliders may move only to the farthest reachable square
    # in each ray for the duration of the effect.
    if p.kind in {"B", "R", "Q"} and _pending_effect(s, "ice-sheet", owner=enemy):
        groups: dict[tuple[int, int], list[dict[str, Any]]] = {}
        for move in filtered:
            tr, tc = _xy(sq_to_i(move["to"]))
            dr, dc = tr-r, tc-c
            if not (dr == 0 or dc == 0 or abs(dr) == abs(dc)):
                groups.setdefault((99, 99), []).append(move)
                continue
            key = (0 if dr == 0 else (1 if dr > 0 else -1), 0 if dc == 0 else (1 if dc > 0 else -1))
            groups.setdefault(key, []).append(move)
        filtered = []
        for key, group in groups.items():
            if key == (99, 99):
                filtered.extend(group)
            else:
                max_dist = max(abs(sq_to_i(m["to"])//8-r) + abs(sq_to_i(m["to"])%8-c) for m in group)
                filtered.extend(m for m in group if abs(sq_to_i(m["to"])//8-r) + abs(sq_to_i(m["to"])%8-c) == max_dist)

    # Royal Shield/Outpost/frontline protection is checked by _can_be_captured.
    return _dedupe_actions(filtered)


def _filter_card_move_rules(s: State, src: int, moves: list[dict[str, Any]]) -> list[dict[str, Any]]:
    p = s.board[src]
    if p is None or p.color not in COLORS:
        return moves
    color = p.color
    r, c = _xy(src)
    out = list(moves)
    # Promotion Rush grants queen-like quiet movement only; it suppresses every
    # capture by the marked piece until its activation window expires.
    rush_until = p.statuses.get("promotion_rush_until_turn_count")
    if rush_until is not None and s.turns_taken.get(color, 0) < int(rush_until):
        out = [m for m in out if (s.board[sq_to_i(m["to"])] is None
                                  or s.board[sq_to_i(m["to"])].color != opponent(color))]
    # Armistice globally disables captures until its two-ply duration expires.
    if any(e.get("kind") == "armistice" and (e.get("expires_at_ply") is None or s.ply_count < int(e["expires_at_ply"])) for e in s.pending):
        out = [m for m in out if s.board[sq_to_i(m["to"])] is None]
    # A Cool Guy that has captured cannot capture again until making a quiet move.
    if p.statuses.get("cannot_capture_until_quiet_move"):
        out = [m for m in out if s.board[sq_to_i(m["to"])] is None]
    if p.statuses.get("cannot_move_one_square"):
        out = [m for m in out if _move_distance(src, sq_to_i(m["to"])) != 1]
    # A linked chain pair may never be moved beyond Chebyshev distance two.
    partner_uid = p.statuses.get("chain_partner_uid")
    if partner_uid:
        partner = next((i for i, q in s.all_pieces() if q.uid == partner_uid), None)
        if partner is not None:
            out = [m for m in out if _move_distance(sq_to_i(m["to"]), partner) <= 2]
    # Monochrome chess restricts destination to the source square colour.
    if any(e.get("kind") == "monochrome-chess" for e in s.pending):
        parity = _square_parity(src)
        out = [m for m in out if _square_parity(sq_to_i(m["to"])) == parity]
    # D4 marks one square unreachable for the opponent and for the card owner's king.
    for holder in COLORS:
        if card_in_hand(s, holder, "d4") is None:
            continue
        blocked = "d4" if holder == WHITE else "d5"
        if color != holder or p.kind == "K":
            out = [m for m in out if m.get("to") != blocked]
    # Synchronization: if all holder pieces are on one colour, enemy cannot arrive
    # on the other colour. This is recalculated from the current position.
    for holder in COLORS:
        if card_in_hand(s, holder, "synchronization") is None or color == holder:
            continue
        parities = {_square_parity(i) for i, q in s.all_pieces(holder)}
        if len(parities) == 1:
            allowed = next(iter(parities))
            out = [m for m in out if _square_parity(sq_to_i(m["to"])) == allowed]
    # A pending Relay/Solidarity swap is a turn-consuming special action. It is
    # generated by _extend_piece_moves and allowed even though the target is allied.
    if p.kind != "K" and any(e.get("kind") == "zugzwang" and e.get("target_color") == color
                             and (e.get("expires_at_turn_count") is None or s.turns_taken.get(color, 0) < int(e["expires_at_turn_count"]))
                             for e in s.pending):
        return []
    # A card-created delayed landing reserves its target square.
    reserved = {e.get("square") for e in s.pending if e.get("kind") == "ascension"}
    out = [m for m in out if m.get("to") not in reserved]
    # Exhaustion: the opposing card holder forbids a fourth consecutive move by
    # the same non-king piece, counting each player's own turns independently.
    if p.kind != "K" and card_in_hand(s, opponent(color), "exhaustion") is not None:
        tracker = next((e for e in s.pending if e.get("kind") == "exhaustion_tracker" and e.get("color") == color), None)
        if tracker and tracker.get("uid") == p.uid and int(tracker.get("streak", 0)) >= 3:
            out = []
    # Macho Chess: no backward moves; lateral movement is permitted only for captures.
    if _pending_effect(s, "macho-chess") is not None:
        for move in list(out):
            tr, tc = _xy(sq_to_i(move["to"]))
            dr, dc = tr-r, tc-c
            target = s.board[sq_to_i(move["to"])]
            forward = dr <= 0 if color == WHITE else dr >= 0
            if not forward or (dr == 0 and dc != 0 and target is None):
                out.remove(move)
    # Entering an empty portal endpoint transports the moving piece to the other
    # endpoint after ordinary movement has been validated. Do not generate a
    # synthetic endpoint-to-endpoint move: _apply_move would otherwise teleport
    # that move back to its origin.
    portal = _pending_effect(s, "portal")
    if portal:
        ends = portal.get("squares", [])
        if len(ends) == 2:
            for m in out:
                destination = m.get("to")
                if destination not in ends or m.get("from") in ends:
                    continue
                other = ends[1] if destination == ends[0] else ends[0]
                if s.piece_at(other) is None and s.piece_at(destination) is None:
                    m["special"] = "portal"
    from .card_ports_batch5 import fifth_filter_card_move_rules
    out = fifth_filter_card_move_rules(s, src, out)
    return _dedupe_actions(out)


def _piece_moves(s: State, src: int) -> list[dict[str, Any]]:
    from .card_ports_batch6 import sixth_filter_card_move_rules
    p = s.board[src]
    if p is None or p.color not in COLORS:
        return []
    if int(p.statuses.get("frozen_until_ply", -1)) > s.ply_count:
        return []
    if p.statuses.get("bound", False):
        return []
    if p.statuses.get("submerged_until_ply") is not None and s.ply_count < int(p.statuses["submerged_until_ply"]):
        return []
    if any(e.get("kind") == "crown" and e.get("square") == i_to_sq(src) and e.get("holder") == p.color for e in s.pending):
        return []
    staked_until = p.statuses.get("staked_until_turn_count")
    if staked_until is not None and p.color in COLORS and s.turns_taken.get(p.color, 0) < int(staked_until):
        return []
    if p.kind in {"X", "T"} or p.kind == "COVER":
        return []
    color = p.color
    r, c = _xy(src)
    moves: list[dict[str, Any]] = []
    if p.kind != "K" and _pending_effect(s, "zugzwang", owner=opponent(color)) is not None and _pending_effect(s, "zugzwang", owner=opponent(color)).get("target_color") == color:
        return []
    socialism = next((e for e in s.pending if e.get("kind") == "socialism" and e.get("target_color") == color
                      and (e.get("expires_at_turn_count") is None or s.turns_taken.get(color, 0) < int(e["expires_at_turn_count"]))), None)
    if socialism is not None and p.kind != "K":
        dr = -1 if color == WHITE else 1
        one = _idx(r + dr, c)
        if one is not None and s.board[one] is None:
            moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(one)})
        for dc in (-1, 1):
            dst = _idx(r + dr, c + dc)
            if dst is not None and s.board[dst] is not None and s.board[dst].color == opponent(color) and _can_be_captured(s, s.board[dst]):
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst)})
        return sixth_filter_card_move_rules(s, src, _filter_card_move_rules(s, src, _dedupe_actions(moves)))
    charged = p.kind == "P" and int(p.statuses.get("charged_until_ply", -1)) > s.ply_count
    if charged:
        dr = -1 if color == WHITE else 1
        for distance in (1, 2, 3):
            dst = _idx(r + dr * distance, c)
            if dst is None or s.board[dst] is not None:
                break
            _push_pawn_destination(s, moves, src, dst)
        return sixth_filter_card_move_rules(s, src, _filter_card_move_rules(s, src, _dedupe_actions(moves)))

    def step_moves(directions: Iterable[tuple[int, int]], can_capture: bool = True) -> None:
        for dr, dc in directions:
            dst = _idx(r + dr, c + dc)
            if dst is None:
                continue
            target = s.board[dst]
            if target is None:
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst)})
            elif can_capture and target.color == opponent(color) and _can_be_captured(s, target):
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst)})

    orth = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    diag = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
    knight = [(2, 1), (2, -1), (-2, 1), (-2, -1), (1, 2), (1, -2), (-1, 2), (-1, -2)]
    king_dirs = orth + diag

    if p.kind in {"S", "PR"}:
        # Seed and Prisoner pieces use a restricted pawn move: one forward step
        # or a diagonal capture, without double-step, en-passant, or promotion.
        dr = -1 if color == WHITE else 1
        one = _idx(r + dr, c)
        if one is not None and s.board[one] is None:
            moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(one)})
        for dc in (-1, 1):
            dst = _idx(r + dr, c + dc)
            if dst is not None and s.board[dst] is not None and s.board[dst].color == enemy and _can_be_captured(s, s.board[dst]):
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst)})
    elif p.kind == "D":
        # Checker-specific diagonal steps/jumps are appended by batch-four helper.
        pass
    elif p.kind == "P":
        dr = -1 if color == WHITE else 1
        if _pending_effect(s, "reverse-pawns", owner=opponent(color)) is not None and _pending_effect(s, "reverse-pawns", owner=opponent(color)).get("target_color") == color:
            dr = -dr
        start_r = 6 if color == WHITE else 1
        promotion_row = 0 if color == WHITE else 7
        one = _idx(r + dr, c)
        if one is not None and s.board[one] is None:
            _push_pawn_destination(s, moves, src, one)
            two = _idx(r + 2 * dr, c)
            if r == start_r and two is not None and s.board[two] is None:
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(two)})
                # Sprint allows an unmoved pawn on its home rank to move three
                # squares if the first two squares and destination are all clear.
                three = _idx(r + 3 * dr, c)
                if (not p.has_moved and card_in_hand(s, color, "sprint") is not None
                        and three is not None and s.board[three] is None):
                    moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(three),
                                  "special": "pawn_sprint_triple_step"})
        for dc in (-1, 1):
            dst = _idx(r + dr, c + dc)
            if dst is None:
                continue
            target = s.board[dst]
            if target is not None and target.color == opponent(color) and _can_be_captured(s, target):
                _push_pawn_destination(s, moves, src, dst)
            elif dst == s.ep_square:
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "en_passant": True})
        # Retreat adds the ordinary one-square pawn movement pattern in the
        # opposite direction, without double-step or en-passant rights.
        if card_in_hand(s, color, "retreat") is not None:
            back = -dr
            backward = _idx(r + back, c)
            if backward is not None and s.board[backward] is None:
                _push_pawn_destination(s, moves, src, backward)
            for dc in (-1, 1):
                dst = _idx(r + back, c + dc)
                if dst is None:
                    continue
                target = s.board[dst]
                if target is not None and target.color == opponent(color) and _can_be_captured(s, target):
                    _push_pawn_destination(s, moves, src, dst)
        # Leap applies only when an opposing pawn directly blocks this pawn;
        # the destination beyond it must be empty and the blocking pawn is not captured.
        if card_in_hand(s, color, "leap") is not None and one is not None:
            blocker = s.board[one]
            beyond = _idx(r + 2 * dr, c)
            if (blocker is not None and blocker.kind == "P" and blocker.color == opponent(color)
                    and beyond is not None and s.board[beyond] is None):
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(beyond),
                              "special": "pawn_leap"})
    elif p.kind in {"DR", "PEG", "LC", "IDOL", "JESTER", "NM", "MIS", "CD", "BB", "BEAR", "BR", "WH", "WIZ",
                    "PROT", "SLIME", "TRICK", "UNDEAD", "CAMP", "HEDGE", "PRIN", "BIGB", "BRUTUS",
                    "CLOCK", "PARROT", "OCTO", "WIND", "MGIRL", "VIP", "MED"}:
        # Variant movement is appended by the card-port extension layer below.
        pass
    elif p.kind in {"N", "AS"}:
        if p.kind == "N" and card_in_hand(s, color, "knightmate") is not None:
            step_moves(king_dirs)
        else:
            step_moves(knight)
    elif p.kind == "B":
        _append_slide(s, src, color, diag, moves)
    elif p.kind == "R":
        _append_slide(s, src, color, orth, moves)
        # Rocket: each rook gains Amazon (queen + knight) movement on its first move.
        if not p.has_moved and card_in_hand(s, color, "rocket") is not None:
            _append_slide(s, src, color, diag, moves)
            step_moves(knight)
    elif p.kind == "Q":
        _append_slide(s, src, color, orth + diag, moves)
    elif p.kind == "K" or p.kind == "M":
        step_moves(king_dirs)
        if p.kind == "K":
            moves.extend(_castling_moves(s, src))
            if card_in_hand(s, color, "knightmate") is not None:
                step_moves(knight)
            learned = set(p.extra.get("imperial_studies_kinds", []))
            if "N" in learned: step_moves(knight)
            if "B" in learned: _append_slide(s, src, color, diag, moves)
            if "R" in learned: _append_slide(s, src, color, orth, moves)
            if "Q" in learned: _append_slide(s, src, color, orth + diag, moves)
    elif p.kind == "A":  # Amazon = queen + knight
        _append_slide(s, src, color, orth + diag, moves)
        step_moves(knight)
    elif p.kind == "C":  # Chancellor = rook + knight
        _append_slide(s, src, color, orth, moves)
        step_moves(knight)
    elif p.kind == "L":  # Archbishop = bishop + knight
        _append_slide(s, src, color, diag, moves)
        step_moves(knight)
    elif p.kind == "G":  # Killer; bounded bishop movement
        _append_slide(s, src, color, diag, moves, max_steps=2)
    elif p.kind == "O":  # Beacon king-moves, but cannot capture
        step_moves(king_dirs, can_capture=False)
    elif p.kind == "F":  # Alfil: leaps exactly two squares diagonally.
        for dr, dc in diag:
            dst = _idx(r + 2 * dr, c + 2 * dc)
            if dst is not None and _empty_or_enemy(s, src, dst, color):
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst)})
    elif p.kind == "Y":  # Camel: leaps three by one, preserving square colour.
        camel = [(3, 1), (3, -1), (-3, 1), (-3, -1), (1, 3), (1, -3), (-1, 3), (-1, -3)]
        for dr, dc in camel:
            dst = _idx(r + dr, c + dc)
            if dst is not None and _empty_or_enemy(s, src, dst, color):
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst)})
    elif p.kind == "H":  # Grasshopper: slide on a queen ray, then hop one blocker.
        for dr, dc in orth + diag:
            found_blocker = False
            for distance in range(1, 8):
                dst = _idx(r + dr*distance, c + dc*distance)
                if dst is None:
                    break
                occupant = s.board[dst]
                if not found_blocker:
                    if occupant is None:
                        moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst)})
                        continue
                    found_blocker = True
                    continue
                if occupant is None:
                    moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "grasshopper"})
                elif occupant.color == opponent(color) and _can_be_captured(s, occupant):
                    moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "grasshopper"})
                break
    elif p.kind == "W":  # Reaper: king steps plus alfil (two-square diagonal) leaps.
        step_moves(king_dirs)
        for dr, dc in diag:
            dst = _idx(r + 2*dr, c + 2*dc)
            if dst is not None and _empty_or_enemy(s, src, dst, color):
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst)})
    else:
        raise NotImplementedError(f"Movement is not implemented for piece kind {p.kind!r}")

    # Transport Tower lets any allied non-tower piece move to an empty square adjacent to it.
    for tower_sq, tower in s.all_pieces(color):
        if tower.kind != "T":
            continue
        tr, tc = _xy(tower_sq)
        for dr, dc in king_dirs:
            dst = _idx(tr + dr, tc + dc)
            if dst is None or s.board[dst] is not None:
                continue
            if not any(m.get("to") == i_to_sq(dst) for m in moves):
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst),
                              "special": "transport"})
    # Reversal swaps rook/bishop ray movement for the owner's next move.
    if _pending_effect(s, "reversal", owner=color) is not None and p.kind in {"R", "B"}:
        swapped_dirs = diag if p.kind == "R" else orth
        moves = []
        _append_slide(s, src, color, swapped_dirs, moves)
    rush_until = p.statuses.get("promotion_rush_until_turn_count")
    if rush_until is not None and s.turns_taken.get(color, 0) < int(rush_until):
        rush_moves: list[dict[str, Any]] = []
        _append_slide(s, src, color, orth + diag, rush_moves)
        for m in rush_moves:
            if s.piece_at(m["to"]) is None:
                m["special"] = "promotion_rush_quiet"
                moves.append(m)
    # Locust Swarm: unmoved allied rooks/minors may make one grasshopper-like
    # move, while their ordinary movement remains available.
    if card_in_hand(s, color, "locust-swarm") is not None and not p.has_moved and p.kind in {"R", "B", "N"}:
        for dr, dc in orth + diag:
            blocker_seen = False
            for dist in range(1, 8):
                j = _idx(r + dr*dist, c + dc*dist)
                if j is None: break
                q = s.board[j]
                if not blocker_seen:
                    if q is None:
                        continue
                    blocker_seen = True
                    continue
                if q is None or (q.color == opponent(color) and _can_be_captured(s, q)):
                    moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(j), "special": "locust_swarm"})
                break
    from .card_ports_batch4 import fourth_piece_move_extensions
    from .card_ports_batch5 import fifth_piece_move_extensions
    from .card_ports_batch6 import sixth_piece_move_extensions, sixth_filter_card_move_rules
    moves = fourth_piece_move_extensions(s, src, moves)
    moves = fifth_piece_move_extensions(s, src, moves)
    moves = sixth_piece_move_extensions(s, src, moves)
    moves = _extend_piece_moves(s, src, moves)
    # Geneva Convention prevents an opposing queen from capturing pawns owned
    # by the side holding the passive card. The pawn remains a ray blocker.
    if p.kind == "Q":
        moves = [m for m in moves if not (
            (target := s.board[sq_to_i(m["to"])]) is not None
            and target.kind == "P" and target.color in COLORS
            and target.color != color
            and card_in_hand(s, target.color, "geneva-convention") is not None
        )]
    # Killer King can travel along a rook ray only when the destination is the enemy king.
    if p.kind == "K" and card_in_hand(s, color, "killer-king") is not None:
        enemy_king = s.locate_kings().get(opponent(color))
        if enemy_king is not None:
            kr, kc = _xy(enemy_king)
            for dr, dc in orth:
                for distance in range(1, 8):
                    dst = _idx(r + dr*distance, c + dc*distance)
                    if dst is None: break
                    occupant = s.board[dst]
                    if occupant is not None:
                        if dst == enemy_king and _can_be_captured(s, occupant):
                            moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "killer_king"})
                        break
    # Long En Passant extends the file-distance limit, but still requires the
    # normal en-passant target and victim pawn to be present.
    if p.kind == "P" and card_in_hand(s, color, "long-en-passant") is not None and s.ep_square is not None:
        captured_idx = s.ep_square + (8 if color == WHITE else -8)
        captured = s.board[captured_idx] if 0 <= captured_idx < 64 else None
        if captured is not None and captured.kind == "P" and captured.color == opponent(color) and _xy(src)[0] == _xy(captured_idx)[0]:
            if s.board[s.ep_square] is None:
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(s.ep_square), "en_passant": True, "special": "long_en_passant"})
    # One-turn En Passant Bang permits a horizontal capture of an adjacent piece.
    if p.kind == "P" and _pending_effect(s, "en-passant-bang", owner=color) is not None:
        for dc in (-1, 1):
            dst = _idx(r, c + dc)
            if dst is not None and s.board[dst] is not None and s.board[dst].color == opponent(color) and _can_be_captured(s, s.board[dst]):
                moves.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst), "special": "en_passant_bang"})
    return sixth_filter_card_move_rules(s, src, _filter_card_move_rules(s, src, _dedupe_actions(moves)))


def piece_can_capture_square(s: State, src: int, dst: int) -> bool:
    """Return whether the current source piece has a generated capture to ``dst``.

    This deliberately delegates to the canonical move generator so card-specific
    movement modifiers, protection, and capture restrictions agree with search.
    """
    if not (0 <= src < 64 and 0 <= dst < 64):
        return False
    p, target = s.board[src], s.board[dst]
    if p is None or target is None or p.color not in COLORS or target.color != opponent(p.color):
        return False
    return any(move.get("to") == i_to_sq(dst) for move in _piece_moves(s, src))


def _push_pawn_destination(s: State, moves: list[dict[str, Any]], src: int, dst: int) -> None:
    """Append an ordinary or card-accelerated pawn move, including promotion choices."""
    pawn = s.board[src]
    if pawn is None or pawn.kind != "P" or pawn.color not in COLORS:
        raise ValueError("pawn destination helper requires a pawn source")
    row, _ = _xy(dst)
    last_row = 0 if pawn.color == WHITE else 7
    early = card_in_hand(s, pawn.color, "early-promotion") is not None
    fast = card_in_hand(s, pawn.color, "fast-growth") is not None
    advance = min(7, (2 if early else 0) + (3 if fast else 0))
    active_row = advance if pawn.color == WHITE else 7 - advance
    reaches_advanced = row <= active_row if pawn.color == WHITE else row >= active_row
    field_promotion = card_in_hand(s, pawn.color, "field-promotion") is not None and int(pawn.statuses.get("capture_count", 0)) >= 2
    promotes = row == last_row or ((early or fast) and reaches_advanced) or field_promotion
    base = {"type": "move", "from": i_to_sq(src), "to": i_to_sq(dst)}
    if not promotes:
        moves.append(base)
        return
    # Fast Growth restricts promotions on the advanced rank to minor pieces.
    # On the actual final rank normal promotion choices remain available.
    choices = ("B", "N") if fast and row != last_row else ("Q", "R", "B", "N", "A") if card_in_hand(s, pawn.color, "final-weapon") is not None else ("Q", "R", "B", "N")
    if card_in_hand(s, pawn.color, "mutation") is not None and not (fast and row != last_row):
        choices = tuple(choices) + ("G",)
    recycler = card_in_hand(s, pawn.color, "recycling")
    if recycler is not None and recycler.get("used", False):
        inventory = set(recycler.get("captured_piece_kinds", []))
        choices = tuple(k for k in choices if k in inventory)
    for kind in choices:
        x = dict(base)
        x["promotion"] = kind
        moves.append(x)


def _castling_moves(s: State, king_sq: int) -> list[dict[str, Any]]:
    king = s.board[king_sq]
    if king is None or king.kind != "K" or king.has_moved:
        return []
    color = king.color
    if color == WHITE and king_sq == sq_to_i("e1"):
        specs = [("K", "h1", "g1", ("f1", "g1"), "f1"),
                 ("Q", "a1", "c1", ("d1", "c1", "b1"), "d1")]
    elif color == BLACK and king_sq == sq_to_i("e8"):
        specs = [("k", "h8", "g8", ("f8", "g8"), "f8"),
                 ("q", "a8", "c8", ("d8", "c8", "b8"), "d8")]
    else:
        return []
    out = []
    for right, rook_sq, dst_sq, empty_squares, rook_dst in specs:
        rook = s.piece_at(rook_sq)
        if right not in s.castling or rook is None or rook.kind != "R" or rook.color != color or rook.has_moved:
            continue
        if all(s.piece_at(sq) is None for sq in empty_squares):
            out.append({"type": "move", "from": i_to_sq(king_sq), "to": dst_sq, "special": "castle",
                        "rook_from": rook_sq, "rook_to": rook_dst})
    return out


def _dedupe_actions(actions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen = set()
    out = []
    for action in actions:
        # Generated action values are JSON scalars; tuple keys avoid repeated JSON
        # encoding/decoding work in the move-generator hot path.
        key = json.dumps(action, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        if key not in seen:
            seen.add(key)
            out.append(action)
    return out


def _same_ray(a: int, b: int) -> bool:
    ar, ac = _xy(a); br, bc = _xy(b)
    return ar == br or ac == bc or abs(ar-br) == abs(ac-bc)


def _ray_clear(s: State, a: int, b: int) -> bool:
    ar, ac = _xy(a); br, bc = _xy(b)
    dr = (br > ar) - (br < ar); dc = (bc > ac) - (bc < ac)
    r, c = ar + dr, ac + dc
    while (r, c) != (br, bc):
        if s.board[r * 8 + c] is not None:
            return False
        r += dr; c += dc
    return True


def _move_distance(a: int, b: int) -> int:
    ar, ac = _xy(a); br, bc = _xy(b)
    return max(abs(ar-br), abs(ac-bc))


def _card_value(kind: str) -> int:
    return {"P": 1, "M": 1, "N": 3, "B": 3, "F": 3, "Y": 3,
            "R": 5, "Q": 9, "A": 9, "C": 7, "L": 7, "G": 4,
            "H": 5, "K": 100}.get(kind, 4)


def _square_parity(square: int) -> int:
    r, c = _xy(square)
    return (r + c) & 1


def _active_card_actions(s: State) -> list[dict[str, Any]]:
    from .cards import CARD_META
    out: list[dict[str, Any]] = []
    color = s.turn
    for card in s.card_instances(color):
        cid = card.get("id")
        if cid not in CARD_META or not card_is_available(s, color, cid):
            continue
        if cid in {"blizzard", "ice-king"}:
            out.append({"type": "use_card", "card_id": cid})
        elif cid in {"barrier", "transfer_tower", "transmission-tower", "beacon", "killer"}:
            target_kinds = {"barrier": {"R"}, "transfer_tower": {"R"},
                            "transmission-tower": {"R"}, "beacon": {"R"}, "killer": {"B"}}[cid]
            for sq, p in s.all_pieces(color):
                if p.kind in target_kinds:
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(sq)})
        elif cid == "man":
            for sq, p in s.all_pieces():
                if p.kind in MINOR_PIECES:
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(sq)})
        elif cid == "archbishop":
            knights = [i_to_sq(sq) for sq, p in s.all_pieces(color) if p.kind == "N"]
            bishops = [i_to_sq(sq) for sq, p in s.all_pieces(color) if p.kind == "B"]
            for n in knights:
                for b in bishops:
                    out.append({"type": "use_card", "card_id": cid, "knight": n, "target": b})
        elif cid == "chancellor":
            knights = [i_to_sq(sq) for sq, p in s.all_pieces(color) if p.kind == "N"]
            rooks = [i_to_sq(sq) for sq, p in s.all_pieces(color) if p.kind == "R"]
            for n in knights:
                for r in rooks:
                    out.append({"type": "use_card", "card_id": cid, "knight": n, "target": r})
        elif cid == "blockade":
            out.append({"type": "use_card", "card_id": cid})
        elif cid == "seal":
            for sq, p in s.all_pieces(opponent(color)):
                if p.kind != "K":
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(sq)})
        elif cid in {"breakthrough-order", "horse-riding", "last-resistance", "royal-command",
                     "taunt", "black-hole", "ice-sheet", "overtake", "traitor", "pawn-storm", "ultimatum", "disassembly", "bishop-infiltration"}:
            if cid == "traitor" and not any(p.color == opponent(color) and p.kind != "K" and p.has_moved for _, p in s.all_pieces()):
                continue
            if cid == "pawn-storm":
                import itertools
                eligible = []
                dr = -1 if color == WHITE else 1
                for sq, p in s.all_pieces(color):
                    if p.kind != "P":
                        continue
                    r, c = _xy(sq); dst = _idx(r + dr, c)
                    if dst is not None and s.board[dst] is None:
                        eligible.append(i_to_sq(sq))
                for size in range(1, len(eligible) + 1):
                    for subset in itertools.combinations(eligible, size):
                        out.append({"type": "use_card", "card_id": cid, "targets": list(subset)})
            else:
                out.append({"type": "use_card", "card_id": cid})
        elif cid in {"royal-shield", "cleanup", "bribe", "homecoming", "outpost"}:
            for sq, p in s.all_pieces(color):
                if cid == "royal-shield" and p.kind != "K":
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(sq)})
                elif cid == "cleanup" and p.kind != "K":
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(sq)})
                elif cid == "bribe" and p.kind == "N":
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(sq)})
                elif cid == "homecoming":
                    origin = p.extra.get("origin_square")
                    if origin and origin != i_to_sq(sq) and s.piece_at(origin) is None:
                        out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(sq), "to": origin})
                elif cid == "outpost" and p.kind != "K":
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(sq)})
        elif cid in {"disarm", "severance", "empty-lunchbox"}:
            for sq, p in s.all_pieces(opponent(color)):
                if cid == "disarm" and p.kind != "K":
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(sq)})
                elif cid == "severance" and p.kind in {"R", "B", "Q"}:
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(sq)})
                elif cid == "empty-lunchbox" and p.kind != "K":
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(sq)})
        elif cid == "extinction":
            for sq, p in s.all_pieces(color):
                if p.kind in {"N", "B"}:
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(sq)})
        elif cid == "stake":
            for sq, p in s.all_pieces(color):
                if p.kind != "K":
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(sq)})
        elif cid == "amazon":
            queens = [i_to_sq(i) for i, p in s.all_pieces(color) if p.kind == "Q"]
            knights = [i_to_sq(i) for i, p in s.all_pieces(color) if p.kind == "N"]
            for q in queens:
                for n in knights:
                    out.append({"type": "use_card", "card_id": cid, "queen": q, "knight": n})
        elif cid == "barricade":
            for r in range(8):
                for c in range(8):
                    for dr, dc in ((0, 1), (1, 0)):
                        cells = [_idx(r + k*dr, c + k*dc) for k in range(3)]
                        if all(i is not None and s.board[i] is None for i in cells):
                            out.append({"type": "use_card", "card_id": cid,
                                        "squares": [i_to_sq(i) for i in cells]})
        elif cid == "basic-training":
            for i, p in s.all_pieces(color):
                if p.kind not in {"P", "K", "COVER", "X"}:
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(i)})
        elif cid == "castling":
            kings = [(i, p) for i, p in s.all_pieces(color) if p.kind == "K"]
            rooks = [(i, p) for i, p in s.all_pieces(color) if p.kind == "R"]
            for ki, _ in kings:
                for ri, _ in rooks:
                    if ki != ri and _same_ray(ki, ri) and _ray_clear(s, ki, ri):
                        out.append({"type": "use_card", "card_id": cid,
                                    "king": i_to_sq(ki), "rook": i_to_sq(ri)})
        elif cid == "chain":
            import itertools
            enemies = [(i, p) for i, p in s.all_pieces(opponent(color)) if p.kind != "K"]
            for (i, _), (j, _) in itertools.combinations(enemies, 2):
                if _move_distance(i, j) <= 2:
                    out.append({"type": "use_card", "card_id": cid,
                                "targets": [i_to_sq(i), i_to_sq(j)]})
        elif cid == "charge":
            for i, p in s.all_pieces(color):
                if p.kind == "P":
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(i)})
        elif cid == "cleanup-sacrifice":
            for i, p in s.all_pieces(color):
                if p.kind == "K":
                    continue
                same = [j for j, q in s.all_pieces(opponent(color)) if q.kind == p.kind and q.kind != "K"]
                # The source resolves the enemy removal randomly; only expose a
                # deterministic action when exactly one such enemy exists.
                if len(same) == 1:
                    out.append({"type": "use_card", "card_id": cid,
                                "target": i_to_sq(i), "enemy_target": i_to_sq(same[0])})
        elif cid in {"armistice", "collapse", "conscription", "conveyor", "cool-guy",
                     "en-passant-bang", "gale", "highway", "insight", "monochrome-chess",
                     "reverse-pawns", "snipe", "socialism", "zugzwang", "fleeting-dream"}:
            if cid == "en-passant-bang" and not any(p.kind == "P" for _, p in s.all_pieces(color)):
                continue
            if cid == "reverse-pawns" and not any(p.kind == "P" for _, p in s.all_pieces(opponent(color))):
                continue
            if cid == "snipe" and not any(p.kind == "B" for _, p in s.all_pieces(color)):
                continue
            out.append({"type": "use_card", "card_id": cid})
        elif cid == "emergency-evacuation":
            import itertools
            dr = 1 if color == WHITE else -1
            eligible = []
            for i, p in s.all_pieces(color):
                if p.kind == "K":
                    continue
                r, c = _xy(i); dst = _idx(r + dr, c)
                if dst is not None and s.board[dst] is None:
                    eligible.append(i_to_sq(i))
            for size in range(1, min(3, len(eligible)) + 1):
                for subset in itertools.combinations(eligible, size):
                    out.append({"type": "use_card", "card_id": cid, "targets": list(subset)})
        elif cid == "exile":
            for i, p in s.all_pieces(opponent(color)):
                origin = p.extra.get("origin_square")
                if p.kind != "K" and origin and s.piece_at(origin) is None:
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(i), "to": origin})
        elif cid == "grasshopper":
            for i, p in s.all_pieces(color):
                if p.kind in {"N", "B"}:
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(i)})
        elif cid == "inertia":
            for i, p in s.all_pieces(opponent(color)):
                if p.kind in {"R", "B", "Q"}:
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(i)})
        elif cid == "judgment":
            candidates = [(i, p, int(p.statuses.get("capture_count", 0))) for i, p in s.all_pieces() if p.kind != "K"]
            maximum = max((count for _, _, count in candidates), default=0)
            if maximum > 0:
                out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)}
                            for i, _, count in candidates if count == maximum)
        elif cid == "sacrifice":
            import itertools
            own = [(i, p) for i, p in s.all_pieces(color) if p.kind != "K"]
            for (i, p), (j, q) in itertools.permutations(own, 2):
                if _card_value(p.kind) > _card_value(q.kind):
                    out.append({"type": "use_card", "card_id": cid,
                                "sacrifice": i_to_sq(i), "protect": i_to_sq(j)})
        elif cid == "scarecrow":
            for i, p in s.all_pieces(color):
                if p.kind != "K":
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(i)})
        elif cid == "suicide-bomber":
            for i, p in s.all_pieces(color):
                if p.kind in {"P", "G"}:
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(i)})
        elif cid == "twins":
            import itertools
            own = [(i, p) for i, p in s.all_pieces(color) if p.kind != "K"]
            for (i, _), (j, _) in itertools.combinations(own, 2):
                out.append({"type": "use_card", "card_id": cid, "targets": [i_to_sq(i), i_to_sq(j)]})
        elif cid in {"relay", "solidarity"}:
            own = [(i, p) for i, p in s.all_pieces(color)
                   if p.kind != "K" and (cid != "solidarity" or p.kind in {"N", "B", "L", "C"})]
            if any(_same_ray(i, j) for n, (i, _) in enumerate(own) for j, _ in own[n+1:]):
                out.append({"type": "use_card", "card_id": cid})
        elif cid == "greek-gift":
            for i, p in s.all_pieces(color):
                if p.kind == "B":
                    out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(i)})
        elif cid == "brainwash":
            for i, p in s.all_pieces(color):
                if p.kind == "K": continue
                for j, q in s.all_pieces(opponent(color)):
                    if q.kind != "K" and _card_value(p.kind) > _card_value(q.kind):
                        out.append({"type": "use_card", "card_id": cid,
                                    "sacrifice": i_to_sq(i), "target": i_to_sq(j)})
        elif cid == "ascension":
            queens = [i_to_sq(i) for i, p in s.all_pieces(color) if p.kind == "Q"]
            empties = [i_to_sq(i) for i, p in enumerate(s.board) if p is None]
            for q in queens:
                for dst in empties:
                    out.append({"type": "use_card", "card_id": cid, "queen": q, "to": dst})
        elif cid == "joker":
            for other in s.card_instances(color):
                oid = other.get("id")
                if oid != cid and other.get("used", False) and not CARD_META.get(oid, {}).get("passive", False):
                    out.append({"type": "use_card", "card_id": cid, "target_card": oid})
        elif cid == "elephant-escape":
            # Passive: handled by add_acquired_card_effects.
            continue
        elif cid in {"final-weapon", "synchronization", "d4", "killer-king", "long-en-passant"}:
            continue
        elif cid == "e4" or cid == "symmetry" or cid == "loyalist":
            # These are encoded as turn-consuming special moves, not no-turn card actions.
            continue
    from .card_ports_batch3 import third_batch_actions
    from .card_ports_batch4 import fourth_batch_actions
    from .card_ports_batch5 import fifth_batch_actions
    from .card_ports_batch6 import sixth_batch_actions
    out.extend(third_batch_actions(s))
    out.extend(fourth_batch_actions(s))
    out.extend(fifth_batch_actions(s))
    out.extend(sixth_batch_actions(s))
    return _dedupe_actions(out)


def generate_actions(
    s: State, validate_cards: bool = True, *, respect_terminal: bool = True
) -> list[dict[str, Any]]:
    if s.outcome is not None:
        return []
    # Public action enumeration should return no actions once the position is terminal
    # (e.g. threefold/50-move draw). Search calls this with respect_terminal=False only
    # after it has independently run its terminal check, avoiding duplicate hashing.
    if respect_terminal and check_terminal(s.clone(), check_no_actions=False) is not None:
        return []
    if validate_cards:
        validate_state(s, strict_cards=True)
    moves: list[dict[str, Any]] = []
    for sq, p in s.all_pieces(s.turn):
        moves.extend(_piece_moves(s, sq))
    moves.extend(_active_card_actions(s))
    # Forced interactive resolutions (e.g. Trolley) must be chosen before board actions.
    if any(m.get("type") == "trolley_response" for m in moves):
        return [m for m in moves if m.get("type") == "trolley_response"]
    return _dedupe_actions(moves)


def add_acquired_card_effects(s: State) -> None:
    """Apply immediate deterministic passive effects whose target is unambiguous."""
    if card_in_hand(s, WHITE, "iqp") is not None:
        _remove_starting_c_and_e_pawns(s, BLACK)
    if card_in_hand(s, BLACK, "iqp") is not None:
        _remove_starting_c_and_e_pawns(s, WHITE)
    for color in COLORS:
        if card_in_hand(s, color, "last-stand") is not None:
            for _, p in s.all_pieces(color):
                if p.kind == "P":
                    p.kind = "G"
                    p.has_moved = True
        if card_in_hand(s, color, "conversion") is not None:
            for _, p in s.all_pieces(color):
                if p.kind == "N":
                    p.kind = "B"
        if card_in_hand(s, color, "mongolian-gambit") is not None:
            for _, p in s.all_pieces(color):
                if p.kind != "K":
                    p.kind = "N"
        if card_in_hand(s, color, "queen-cavalry") is not None:
            for i, p in list(s.all_pieces(color)):
                if p.kind == "P" and i % 8 == 3:
                    p.kind = "N"
        if card_in_hand(s, color, "martyrdom") is not None:
            for i, p in list(s.all_pieces(color)):
                if p.kind == "B":
                    s.board[i] = None
                elif p.kind == "P":
                    p.statuses["protected_until_move"] = True
        if card_in_hand(s, color, "frontline-response") is not None:
            for _, p in s.all_pieces(color):
                if p.kind == "R" and not p.has_moved:
                    p.statuses["frontline_rook_protection"] = True
        if card_in_hand(s, color, "pawn-chain") is not None:
            for _, p in s.all_pieces(opponent(color)):
                if p.kind == "P":
                    p.statuses["bound"] = True
        if card_in_hand(s, color, "blue-jeans") is not None:
            # The source description removes major pieces globally. In this port
            # major pieces means queens and rooks; bishops/knights are minors.
            for i, p in list(s.all_pieces()):
                if p.kind in {"Q", "R"}:
                    s.board[i] = None
        if card_in_hand(s, color, "elephant-escape") is not None:
            row = 5 if color == WHITE else 2  # rank three from each side's perspective
            for col in (0, 7):
                idx = row*8 + col
                if s.board[idx] is None:
                    s.board[idx] = Piece("F", color, uid=f"elephant-escape-{color}-{idx}")
    from .card_ports_batch4 import initialize_fourth_passives
    from .card_ports_batch5 import initialize_fifth_passives
    from .card_ports_batch6 import initialize_sixth_passives
    initialize_fourth_passives(s)
    initialize_fifth_passives(s)
    initialize_sixth_passives(s)


def _remove_starting_c_and_e_pawns(s: State, color: str) -> None:
    row = 6 if color == WHITE else 1
    for file_ in (2, 4):  # c- and e-pawn original squares only
        idx = row * 8 + file_
        p = s.board[idx]
        if p and p.color == color and p.kind == "P":
            s.board[idx] = None


def apply_action(s: State, action: dict[str, Any], validate_cards: bool = True,
                 check_no_actions: bool = True) -> State:
    if s.outcome is not None:
        raise ValueError("Cannot apply an action to a terminal state")
    if validate_cards:
        validate_state(s, strict_cards=True)
    if not isinstance(action, dict):
        raise TypeError("action must be a JSON object")
    if validate_cards:
        # Accept compact user input (e.g. {type, from, to}), but resolve it to the
        # canonical generated action before execution so castling/en-passant metadata
        # cannot be omitted or forged and irrelevant fields cannot change semantics.
        legal = generate_actions(s, validate_cards=True)
        canonical = next((candidate for candidate in legal if _action_matches(action, candidate)), None)
        if canonical is None:
            raise ValueError(f"Action is not legal in this state: {action}")
        action = canonical
    typ = action.get("type")
    child = s.clone()
    mover = s.turn
    if typ == "move":
        _apply_move(child, action)
        _finish_turn(child, mover, check_no_actions=check_no_actions, before_state=s)
    elif typ == "trolley_response":
        from .card_ports_batch6 import apply_trolley_response
        if not apply_trolley_response(child, action):
            raise ValueError("No trolley decision is pending for this side")
        current_key = child.position_key()
        child.append_history(current_key)
        check_terminal(child, check_no_actions=False, _current_key=current_key)
    elif typ == "use_card":
        _apply_card(child, action)
        cid = action.get("card_id")
        if cid in {"switcheroo", "substitution"}:
            # These effects explicitly consume the current move.
            child.ply_count += 1
            child.halfmove_clock += 1
            child.turns_taken[mover] = child.turns_taken.get(mover, 0) + 1
            if mover == BLACK: child.fullmove_number += 1
            child.turn = opponent(mover)
            _finish_turn(child, mover, check_no_actions=check_no_actions, before_state=s)
        else:
            process_automatic_effects(child)
            current_key = child.position_key()
            check_terminal(child, check_no_actions=check_no_actions, _current_key=current_key)
            child.append_history(current_key)
    else:
        raise ValueError(f"Unknown action type: {typ!r}; expected move or use_card")
    return child


def _action_matches(requested: dict[str, Any], candidate: dict[str, Any]) -> bool:
    """Compare a user-supplied compact action with one generated legal action."""
    typ = candidate.get("type")
    if requested.get("type") != typ:
        return False
    if typ == "move":
        allowed = {"type", "from", "to", "promotion", "special", "en_passant", "rook_from", "rook_to", "capture_square"}
        if set(requested) - allowed:
            return False
        for key in ("from", "to"):
            if requested.get(key) != candidate.get(key):
                return False
        # Promotion choice changes the resulting position and is therefore mandatory.
        if requested.get("promotion") != candidate.get("promotion"):
            return False
        # Derived metadata may be omitted in compact input; if supplied, it must match.
        for key in ("special", "en_passant", "rook_from", "rook_to", "capture_square"):
            if key in requested:
                lhs = bool(requested[key]) if key == "en_passant" else requested[key]
                rhs = bool(candidate.get(key, False)) if key == "en_passant" else candidate.get(key)
                if lhs != rhs:
                    return False
        return True
    if typ == "trolley_response":
        return requested.get("choice") == candidate.get("choice") and set(requested) <= {"type", "choice"}
    if typ == "use_card":
        allowed = {"type", "card_id", "target", "knight", "to", "targets", "queen", "king", "rook", "bishop",
                   "squares", "enemy_target", "sacrifice", "protect", "target_card", "file", "choice"}
        if set(requested) - allowed or requested.get("card_id") != candidate.get("card_id"):
            return False
        fields = allowed - {"type", "card_id"}
        return all(requested.get(key) == candidate.get(key) for key in fields if key in requested or key in candidate)
    return False


def _apply_move(s: State, action: dict[str, Any]) -> None:
    mover = s.turn
    src = sq_to_i(action["from"])
    dst = sq_to_i(action["to"])
    p = s.board[src]
    if p is None or p.color != s.turn:
        raise ValueError(f"No {s.turn} piece on {action['from']}")
    candidates = _piece_moves(s, src)
    # Exact action comparison, but accept omitted derived fields for ordinary moves.
    matching = [m for m in candidates if m.get("to") == action["to"] and
                m.get("promotion") == action.get("promotion") and
                m.get("special") == action.get("special") and
                m.get("en_passant", False) == action.get("en_passant", False)]
    if not matching:
        raise ValueError(f"Illegal movement for the implemented rules: {action}")
    if action.get("special") in {"relay_swap", "solidarity_swap"}:
        other = s.board[dst]
        expected_kind = "solidarity" if action["special"] == "solidarity_swap" else "relay"
        if other is None or other.color != mover or other.kind == "K":
            raise ValueError("Swap move requires an allied non-king piece on the destination")
        if expected_kind == "solidarity" and (p.kind not in {"N", "B", "L", "C"} or other.kind not in {"N", "B", "L", "C"}):
            raise ValueError("Solidarity can swap only allied minor pieces")
        s.board[src], s.board[dst] = other, p
        p.has_moved = other.has_moved = True
        s.pending = [e for e in s.pending if not (e.get("kind") == expected_kind and e.get("owner") == mover)]
        s.ep_square = None; s.halfmove_clock += 1; s.ply_count += 1
        s.turns_taken[mover] = s.turns_taken.get(mover, 0) + 1
        if mover == BLACK: s.fullmove_number += 1
        s.turn = opponent(mover)
        return
    if action.get("special") == "mistake_reversed_capture":
        # The deterministic outcome of a capture reversed by a Mistake card.
        # The destination defender remains, while the attempted attacker vanishes.
        s.board[src] = None
        s.ep_square = None
        s.halfmove_clock = 0
        s.ply_count += 1
        s.turns_taken[mover] = s.turns_taken.get(mover, 0) + 1
        if mover == BLACK:
            s.fullmove_number += 1
        s.turn = opponent(mover)
        return
    was_pawn = p.kind == "P"
    was_charged = int(p.statuses.get("charged_until_ply", -1)) > s.ply_count
    original_kind = p.kind
    target = s.board[dst]
    captured_piece = target
    is_capture = target is not None
    if action.get("special") in {"checker_jump", "radical_charge"}:
        capture_square = action.get("capture_square")
        if not isinstance(capture_square, str):
            raise ValueError("Jump capture requires capture_square")
        captured_idx = sq_to_i(capture_square)
        jumped = s.board[captured_idx]
        if jumped is None or jumped.color != opponent(mover) or target is not None:
            raise ValueError("Jump capture must leap over an enemy into an empty square")
        if action.get("special") == "radical_charge":
            sr, sc = _xy(src); cr, cc = _xy(captured_idx); tr, tc = _xy(dst)
            orthogonally_jumped = abs(sr-cr) + abs(sc-cc) == 1
            straight_landing = (abs(tr-sr) == 2 and tc == sc) or (abs(tc-sc) == 2 and tr == sr)
            if p.kind != "N" or not p.statuses.get("radical_charge") or not orthogonally_jumped or not straight_landing:
                raise ValueError("Radical Charge requires a marked knight to jump an adjacent enemy")
        s.board[captured_idx] = None
        captured_piece = jumped
        is_capture = True
    if is_capture and captured_piece is not None:
        # Keep per-piece capture history for Chameleon Mutation and owned capture
        # inventories for Recycling. This is part of the state and hence hashing.
        p.extra.setdefault("captured_kinds", []).append(captured_piece.kind)
        for card in s.card_instances(mover, "recycling"):
            card.setdefault("captured_piece_kinds", []).append(captured_piece.kind)
    if action.get("en_passant"):
        captured_idx = dst + (8 if s.turn == WHITE else -8)
        captured = s.board[captured_idx]
        if captured is None or captured.kind != "P" or captured.color != opponent(s.turn):
            raise ValueError("Invalid en-passant state")
        s.board[captured_idx] = None
        captured_piece = captured
        is_capture = True
    if captured_piece and captured_piece.kind == "K" and captured_piece.color == opponent(s.turn):
        # Democracy prevents king capture from ending the game; its owner loses
        # only when every allied pawn is gone. This also covers non-destination
        # captures such as the Radical Charge jump.
        if card_in_hand(s, captured_piece.color, "democracy") is None:
            s.outcome = {"result": "win", "winner": s.turn, "reason": "king_captured"}
    if action.get("special") == "castle":
        s.pending.append({"kind": "last_castle", "color": mover, "king_from": action["from"],
                          "king_to": action["to"], "rook_from": action["rook_from"],
                          "rook_to": action["rook_to"], "expires_at_ply": s.ply_count + 2})
        rook_from = sq_to_i(action["rook_from"])
        rook_to = sq_to_i(action["rook_to"])
        rook = s.board[rook_from]
        if rook is None or rook.kind != "R" or rook.color != s.turn:
            raise ValueError("Invalid castling rook")
        rook.has_moved = True
        s.board[rook_to] = rook
        s.board[rook_from] = None
        _remove_castling_rights(s, rook_from, rook)
    s.board[src] = None
    if action.get("promotion"):
        allowed_promotions = {"Q", "R", "B", "N"}
        if card_in_hand(s, mover, "final-weapon") is not None:
            allowed_promotions.add("A")
        if card_in_hand(s, mover, "mutation") is not None:
            allowed_promotions.add("G")
        if p.kind != "P" or action["promotion"] not in allowed_promotions:
            raise ValueError("Invalid promotion")
        promoted_extra = deepcopy(p.extra)
        promoted_extra["promoted_from_pawn"] = True
        promoted_color = p.statuses.get("spy_owner", p.color)
        p = Piece(action["promotion"], promoted_color, has_moved=True, statuses=deepcopy(p.statuses), uid=p.uid, extra=promoted_extra)
        p.statuses.pop("spy_owner", None)
        if action["promotion"] == "Q" and card_in_hand(s, mover, "coronation") is not None:
            p.statuses["protected_until_turn_count"] = s.turns_taken.get(mover, 0) + 2
    p.has_moved = True
    p.statuses.pop("protected_until_move", None)
    p.statuses.pop("frontline_rook_protection", None)
    p.statuses.pop("evasion_charges", None)
    stake_until = p.statuses.get("staked_until_turn_count")
    if stake_until is not None and s.turns_taken.get(mover, 0) + 1 >= int(stake_until):
        p.statuses.pop("staked_until_turn_count", None)
        p.statuses["protected_until_move"] = True
    p.extra["last_moved_ply"] = s.ply_count + 1
    s.board[dst] = p
    if original_kind == "K" and captured_piece is not None and card_in_hand(s, mover, "imperial-studies") is not None:
        learned_kind = captured_piece.kind
        if learned_kind in {"N", "B", "R", "Q"}:
            learned = set(p.extra.get("imperial_studies_kinds", []))
            learned.add(learned_kind)
            p.extra["imperial_studies_kinds"] = sorted(learned)
    from .card_ports_batch4 import fourth_after_move
    from .card_ports_batch5 import fifth_after_move
    from .card_ports_batch6 import sixth_after_move
    fourth_after_move(s, mover, src, dst, p, captured_piece, original_kind)
    fifth_after_move(s, mover, src, dst, p, captured_piece, original_kind, is_capture)
    sixth_after_move(s, mover, src, dst, p, captured_piece, original_kind, is_capture)
    # Mutation's Killer promotion also spawns an additional Killer when possible.
    if action.get("promotion") == "G" and card_in_hand(s, mover, "mutation") is not None:
        empties = [i for i, q in enumerate(s.board) if q is None]
        if empties:
            nearest = min(empties, key=lambda i: (_move_distance(dst, i), i))
            s.board[nearest] = Piece("G", mover, has_moved=True, uid=f"mutation-{s.ply_count}-{nearest}")
    # Record the destination for Rule Bombs and the ray/path for Roller.
    for event in s.pending:
        if event.get("kind") == "rule-bombs": event["trigger_square"] = i_to_sq(dst)
        if event.get("kind") == "roller" and event.get("owner") == mover and original_kind == "R":
            sr, sc = _xy(src); tr, tc = _xy(dst)
            dr = 0 if sr == tr else (1 if tr > sr else -1)
            dc = 0 if sc == tc else (1 if tc > sc else -1)
            path=[]; rr,cc=sr+dr,sc+dc
            while (rr,cc)!=(tr,tc) and 0<=rr<8 and 0<=cc<8:
                path.append(i_to_sq(rr*8+cc)); rr+=dr; cc+=dc
            event["path"] = path
    if captured_piece is not None and captured_piece.kind == "P" and captured_piece.color in COLORS:
        s.pending.append({"kind": "pawn_captured_marker", "color": captured_piece.color,
                          "captured_at_ply": s.ply_count + 1,
                          "valid_owner_turn_count": s.turns_taken.get(captured_piece.color, 0) + 1})
    if action.get("special") == "portal":
        portal = _pending_effect(s, "portal")
        if portal:
            ends = portal.get("squares", [])
            dest = action["to"]
            if len(ends) == 2 and dest in ends:
                other = ends[1] if dest == ends[0] else ends[0]
                if s.piece_at(other) is None:
                    s.board[dst] = None
                    s.board[sq_to_i(other)] = p
                    dst = sq_to_i(other)
    # Poisoned Pawn freezes a captor for two plies. Trojan Horse kills its captor
    # and leaves an allied pawn on the trapped knight's square.
    if captured_piece is not None and captured_piece.statuses.get("poisoned_pawn_owner") in COLORS:
        p.statuses["frozen_until_ply"] = s.ply_count + 3
    if captured_piece is not None and captured_piece.statuses.get("trojan_horse"):
        s.board[dst] = Piece("P", captured_piece.color, has_moved=False,
                             uid=f"trojan-pawn-{s.ply_count}-{dst}")
    # Reaper counts allied pieces captured while adjacent to the Reaper.
    if captured_piece is not None and captured_piece.color in COLORS:
        for ri, reaper in s.all_pieces(captured_piece.color):
            if reaper.kind == "W":
                rr, rc = _xy(ri); cr, cc = _xy(dst)
                if max(abs(rr-cr), abs(rc-cc)) <= 1:
                    reaper.statuses["reaper_adjacent_losses"] = int(reaper.statuses.get("reaper_adjacent_losses", 0)) + 1
    # Count captures on the surviving moving piece for Saturation and Field Promotion.
    if is_capture:
        p.statuses["capture_count"] = int(p.statuses.get("capture_count", 0)) + 1
        if card_in_hand(s, mover, "cool-guy") is not None:
            p.statuses["cannot_capture_until_quiet_move"] = True
    else:
        p.statuses.pop("cannot_capture_until_quiet_move", None)
    if was_charged:
        p.statuses.pop("charged_until_ply", None)
        if not action.get("promotion"):
            s.board[dst] = None
    if captured_piece is not None and captured_piece.color in COLORS and captured_piece.color != mover:
        if card_in_hand(s, captured_piece.color, "vigilance") is not None:
            allied_king = s.locate_kings()[captured_piece.color]
            if allied_king is not None:
                s.board[allied_king].statuses["protected_until_ply"] = s.ply_count + 3
    # Transcendence promotes the capturing allied unit through the piece-value
    # ladder, excluding queens and variant units as specified by the source card.
    if is_capture and p.color == mover and _pending_effect(s, "transcendence", owner=mover) is not None:
        evolution = {"P": "N", "N": "R", "B": "R", "R": "Q"}
        if original_kind in evolution:
            p.kind = evolution[original_kind]
    # Assembly upgrades a rook capturing an enemy bishop, or a bishop capturing
    # an enemy rook, to a queen after the capture has resolved.
    if captured_piece is not None and card_in_hand(s, mover, "assembly") is not None:
        if (original_kind == "R" and captured_piece.kind == "B") or (original_kind == "B" and captured_piece.kind == "R"):
            p.kind = "Q"
    # Field Promotion triggers as soon as the second capture is completed.
    if p.kind == "P" and card_in_hand(s, mover, "field-promotion") is not None and int(p.statuses.get("capture_count", 0)) >= 2:
        p.kind = "Q"
    # Queen Afterimage leaves a queen on the source square after a queen captures a queen.
    if original_kind == "Q" and captured_piece is not None and captured_piece.kind == "Q" and card_in_hand(s, mover, "queen-afterimage") is not None:
        s.board[src] = Piece("Q", mover, has_moved=True, uid=f"afterimage-{s.ply_count}-{src}", extra={"created_by": "queen-afterimage"})
    # Twins: after a linked piece moves, swap it with its linked partner.
    twin_uid = p.statuses.get("twin_partner_uid")
    if twin_uid and s.board[dst] is p:
        partner_idx = next((i for i, q in s.all_pieces(mover) if q.uid == twin_uid), None)
        if partner_idx is not None and partner_idx != dst:
            partner = s.board[partner_idx]
            s.board[dst], s.board[partner_idx] = partner, p
            p.has_moved = True
            if partner is not None: partner.has_moved = True
    # A captured Suicide Bomber explodes in a 3x3 area, removing every occupant
    # including the capturing piece and kings; terminal adjudication follows later.
    if captured_piece is not None and captured_piece.statuses.get("suicide_bomber"):
        cr, cc = _xy(dst)
        for rr in range(max(0, cr-1), min(7, cr+1)+1):
            for col in range(max(0, cc-1), min(7, cc+1)+1):
                s.board[rr*8+col] = None
    _apply_move_release_seal(s, s.turn, p)
    if action.get("special") in {"card_e4", "card_symmetry", "loyalist"}:
        card_id = {"card_e4": "e4", "card_symmetry": "symmetry", "loyalist": "loyalist"}[action["special"]]
        card = card_in_hand(s, mover, card_id)
        if card is None or card.get("used", False):
            raise ValueError(f"Special movement requires unused {card_id} card")
        card["used"] = True
    # Disassembly resolves after a queen's move: bishop at its destination, rook at origin.
    if original_kind == "Q" and _pending_effect(s, "disassembly", owner=mover):
        s.board[src] = Piece("R", mover, has_moved=True, uid=f"disassembly-rook-{s.ply_count}-{src}", extra={"origin_square": i_to_sq(src)})
        if s.board[dst] is not None and s.board[dst].color == mover:
            s.board[dst].kind = "B"
        s.pending = [e for e in s.pending if not (e.get("kind") == "disassembly" and e.get("owner") == mover)]
    # Black Hole removes any piece that lands in the center 2x2 after the movement.
    if _pending_effect(s, "black-hole") is not None and i_to_sq(dst) in {"d4", "e4", "d5", "e5"}:
        s.board[dst] = None
    _remove_castling_rights(s, src, p)
    _remove_castling_rights(s, dst, target)
    s.ep_square = None
    if was_pawn and abs(dst - src) == 16 and action.get("special") not in {"pawn_leap", "pawn_sprint_triple_step"}:
        s.ep_square = (dst + src) // 2
    if was_pawn or is_capture:
        s.halfmove_clock = 0
    else:
        s.halfmove_clock += 1
    # Track same-piece streaks per side for Exhaustion and Moving.
    streak = next((e for e in s.pending if e.get("kind") == "exhaustion_tracker" and e.get("color") == mover), None)
    if streak is None:
        streak = {"kind": "exhaustion_tracker", "color": mover, "uid": p.uid, "streak": 1}
        s.pending.append(streak)
    elif streak.get("uid") == p.uid:
        streak["streak"] = int(streak.get("streak", 0)) + 1
    else:
        streak["uid"] = p.uid; streak["streak"] = 1
    if card_in_hand(s, mover, "moving") is not None and int(streak.get("streak", 1)) >= 5:
        p.statuses["evasion_charges"] = max(1, int(p.statuses.get("evasion_charges", 0)))
    # Rook Lift grants a same-turn extra move after a quiet move to a corner.
    if original_kind == "R" and card_in_hand(s, mover, "rook-lift") is not None and not is_capture and dst in {0, 7, 56, 63}:
        p.statuses["retain_turn_after_move"] = True
    # A minor-piece underpromotion grants a same-turn second move.
    if was_pawn and action.get("promotion") in {"B", "N"} and card_in_hand(s, mover, "underpromotion") is not None:
        p.statuses["retain_turn_after_move"] = True
    if was_pawn and card_in_hand(s, mover, "resolve") is not None:
        marker = next((e for e in s.pending
                       if e.get("kind") == "pawn_captured_marker"
                       and e.get("color") == mover
                       and int(e.get("valid_owner_turn_count", -1)) == s.turns_taken.get(mover, 0) + 1), None)
        if marker is not None:
            p.statuses["retain_turn_after_move"] = True
            s.pending.remove(marker)
    s.ply_count += 1
    s.turns_taken[s.turn] = s.turns_taken.get(s.turn, 0) + 1
    if s.turn == BLACK:
        s.fullmove_number += 1
    s.turn = opponent(s.turn)
    # End/start hooks are handled once by _finish_turn after this structural update.

def _remove_castling_rights(s: State, square: int, p: Optional[Piece]) -> None:
    if p is None:
        return
    rights = set(s.castling)
    sq = i_to_sq(square)
    if p.kind == "K":
        rights -= {"K", "Q"} if p.color == WHITE else {"k", "q"}
    elif p.kind == "R":
        mapping = {"h1": "K", "a1": "Q", "h8": "k", "a8": "q"}
        if sq in mapping:
            rights.discard(mapping[sq])
    order = "KQkq"
    s.castling = "".join(c for c in order if c in rights)


def _finish_turn(s: State, mover: str, check_no_actions: bool = True, before_state: Optional[State] = None) -> None:
    # Order: movement -> ply/turn increment -> end event -> expiration -> automatic events
    # -> next turn-start event -> check accounting -> repetition/draw/immobility adjudication.
    if s.outcome is not None:
        s.append_history(s.position_key())
        return
    retained = next((p for _, p in s.all_pieces(mover) if p.statuses.get("retain_turn_after_move") and int(p.extra.get("last_moved_ply", -1)) == s.ply_count), None)
    if retained is not None:
        retained.statuses.pop("retain_turn_after_move", None)
        s.turn = mover
        s.turns_taken[mover] = max(0, s.turns_taken.get(mover, 0) - 1)
    _process_turn_end(s, mover)
    if s.outcome is not None:
        s.append_history(s.position_key())
        return
    _expire_timed_effects(s)
    process_automatic_effects(s)
    if any(card.get("id") in {"penta-check", "penta_check"} for side in COLORS for card in s.cards.get(side, [])):
        _record_check_after_move(s, mover, before_state=before_state)
    if s.outcome is None and s.turn != mover:
        process_turn_start(s, s.turn)
    current_key = s.position_key()
    s.append_history(current_key)
    check_terminal(s, check_no_actions=check_no_actions, _current_key=current_key)


def _apply_batch_card(s: State, cid: str, action: dict[str, Any], owner: str) -> bool:
    """Apply extension-card ports; return False for cards handled elsewhere."""
    enemy = opponent(owner)
    from .card_ports_batch3 import THIRD_BATCH_IDS, apply_third_batch_card
    from .card_ports_batch4 import FOURTH_BATCH_IDS, apply_fourth_batch_card
    from .card_ports_batch5 import FIFTH_BATCH_IDS, apply_fifth_batch_card
    from .card_ports_batch6 import SIXTH_BATCH_IDS, apply_sixth_batch_card
    if cid in SIXTH_BATCH_IDS:
        return apply_sixth_batch_card(s, cid, action, owner)
    if cid in FIFTH_BATCH_IDS:
        return apply_fifth_batch_card(s, cid, action, owner)
    if cid in FOURTH_BATCH_IDS:
        return apply_fourth_batch_card(s, cid, action, owner)
    if cid in THIRD_BATCH_IDS:
        return apply_third_batch_card(s, cid, action, owner)
    if cid == "amazon":
        qi, ni = sq_to_i(action["queen"]), sq_to_i(action["knight"])
        q, n = s.board[qi], s.board[ni]
        if not q or q.kind != "Q" or q.color != owner or not n or n.kind != "N" or n.color != owner:
            raise ValueError("Amazon requires an allied queen and knight")
        s.board[ni] = None; q.kind = "A"; q.has_moved = True
    elif cid == "armistice":
        s.pending.append({"kind": cid, "owner": owner, "expires_at_ply": s.ply_count + 2})
    elif cid == "barricade":
        squares = action.get("squares")
        if not isinstance(squares, list) or len(squares) != 3 or len(set(squares)) != 3:
            raise ValueError("Barricade needs three distinct empty squares")
        cells = [sq_to_i(x) for x in squares]
        coords = [_xy(i) for i in cells]
        same_row = len({r for r, _ in coords}) == 1 and sorted(c for _, c in coords) == list(range(min(c for _, c in coords), min(c for _, c in coords)+3))
        same_col = len({c for _, c in coords}) == 1 and sorted(r for r, _ in coords) == list(range(min(r for r, _ in coords), min(r for r, _ in coords)+3))
        if not (same_row or same_col) or any(s.board[i] is not None for i in cells):
            raise ValueError("Barricade squares must be three contiguous empty squares in a line")
        for i in cells:
            s.board[i] = Piece("COVER", None, expires_at_ply=s.ply_count + 6,
                               uid=f"barricade-{s.ply_count}-{i}")
    elif cid == "basic-training":
        i = sq_to_i(action["target"]); p = s.board[i]
        if p is None or p.color != owner or p.kind in {"P", "K", "X", "COVER"}:
            raise ValueError("Basic Training targets an allied non-pawn, non-king piece")
        p.statuses["learns_pawn_move"] = True
    elif cid == "castling":
        ki, ri = sq_to_i(action["king"]), sq_to_i(action["rook"])
        king, rook = s.board[ki], s.board[ri]
        if not king or king.kind != "K" or king.color != owner or not rook or rook.kind != "R" or rook.color != owner:
            raise ValueError("Castling requires an allied king and rook")
        if ki == ri or not _same_ray(ki, ri) or not _ray_clear(s, ki, ri):
            raise ValueError("Castling pieces must face one another on a clear rank, file, or diagonal")
        s.board[ki], s.board[ri] = rook, king
        king.has_moved = rook.has_moved = True
        _remove_castling_rights(s, ki, king); _remove_castling_rights(s, ri, rook)
    elif cid == "chain":
        targets = action.get("targets")
        if not isinstance(targets, list) or len(targets) != 2 or targets[0] == targets[1]:
            raise ValueError("Chain requires two distinct enemy squares")
        i, j = map(sq_to_i, targets); a, b = s.board[i], s.board[j]
        if not a or not b or a.color != enemy or b.color != enemy or a.kind == "K" or b.kind == "K" or _move_distance(i, j) > 2:
            raise ValueError("Chain targets two enemy non-kings at most two squares apart")
        a.uid = a.uid or f"chain-{s.ply_count}-{i}"; b.uid = b.uid or f"chain-{s.ply_count}-{j}"
        a.statuses["chain_partner_uid"] = b.uid; b.statuses["chain_partner_uid"] = a.uid
    elif cid == "charge":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.kind != "P" or p.color != owner:
            raise ValueError("Charge targets an allied pawn")
        p.statuses["charged_until_ply"] = s.ply_count + 1
    elif cid == "cleanup-sacrifice":
        i, j = sq_to_i(action["target"]), sq_to_i(action["enemy_target"])
        a, b = s.board[i], s.board[j]
        if not a or a.color != owner or a.kind == "K" or not b or b.color != enemy or b.kind != a.kind or b.kind == "K":
            raise ValueError("Cleanup Sacrifice requires allied/enemy non-kings of the same kind")
        s.board[i] = None; s.board[j] = None
    elif cid == "collapse":
        s.pending.append({"kind": cid, "owner": owner,
                          "expires_at_turn_count": s.turns_taken.get(owner, 0) + 1})
    elif cid == "conscription":
        row = 6 if owner == WHITE else 1
        created = 0
        for col in (2, 3, 4, 5):
            idx = row * 8 + col
            if s.board[idx] is None:
                s.board[idx] = Piece("P", owner, has_moved=False, uid=f"conscription-{s.ply_count}-{idx}")
                created += 1
        if not created:
            raise ValueError("Conscription requires an empty central square on the second rank")
    elif cid == "conveyor":
        s.pending.append({"kind": cid, "owner": owner, "persistent": True})
    elif cid == "cool-guy":
        s.pending.append({"kind": cid, "owner": owner, "persistent": True})
    elif cid == "emergency-evacuation":
        targets = action.get("targets")
        if not isinstance(targets, list) or not 1 <= len(targets) <= 3 or len(set(targets)) != len(targets):
            raise ValueError("Emergency Evacuation requires one to three distinct pieces")
        dr = 1 if owner == WHITE else -1
        moves = []
        for square in targets:
            i = sq_to_i(square); p = s.board[i]
            if not p or p.color != owner or p.kind == "K": raise ValueError("Evacuation targets allied non-kings")
            r, c = _xy(i); dst = _idx(r + dr, c)
            if dst is None or s.board[dst] is not None: raise ValueError("Evacuation destination must be empty")
            moves.append((i, dst, p))
        for i, dst, p in moves:
            s.board[i] = None; p.has_moved = True
            p.statuses["no_capture_until_turn_count"] = s.turns_taken.get(owner, 0) + 1
            s.board[dst] = p
    elif cid == "en-passant-bang":
        if not any(p.kind == "P" and p.color == owner for _, p in s.all_pieces()):
            raise ValueError("En Passant Bang requires an allied pawn")
        s.pending.append({"kind": cid, "owner": owner, "expires_at_ply": s.ply_count + 1})
    elif cid == "exile":
        i, destination = sq_to_i(action["target"]), action.get("to")
        p = s.board[i]
        if not p or p.color != enemy or p.kind == "K" or not destination or p.extra.get("origin_square") != destination or s.piece_at(destination) is not None:
            raise ValueError("Exile requires an enemy non-king with a recorded empty origin square")
        s.board[i] = None; p.has_moved = True; p.statuses["protected_until_move"] = True
        s.board[sq_to_i(destination)] = p
    elif cid == "gale":
        s.pending.append({"kind": cid, "owner": owner, "due_ply": s.ply_count + 3})
    elif cid == "grasshopper":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind not in {"N", "B"}:
            raise ValueError("Grasshopper converts an allied minor piece")
        p.kind = "H"; p.has_moved = True
    elif cid == "highway":
        s.pending.append({"kind": cid, "owner": owner, "persistent": True})
    elif cid == "inertia":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != enemy or p.kind not in {"R", "B", "Q"}:
            raise ValueError("Inertia targets an enemy rook, bishop, or queen")
        p.statuses["cannot_move_one_square"] = True
    elif cid == "insight":
        positive = {"protected", "protected_until_move", "protected_until_ply", "protected_until_turn_count",
                    "frontline_rook_protection", "evasion_charges", "parry_charges", "nullification"}
        negative = {"bound", "frozen_until_ply", "cannot_capture_until_turn_count", "staked_until_turn_count",
                    "max_slide_until_turn_count", "no_capture_until_turn_count", "cannot_move_one_square",
                    "empty_lunchbox_due_ply", "ultimatum_due_ply", "charged_until_ply"}
        for _, p in s.all_pieces(enemy):
            for key in list(p.statuses):
                if key in positive: p.statuses.pop(key, None)
        for _, p in s.all_pieces(owner):
            for key in list(p.statuses):
                if key in negative: p.statuses.pop(key, None)
        s.pending = [e for e in s.pending if not (e.get("owner") == enemy and e.get("kind") in {"armistice", "taunt", "ice-sheet", "black-hole"})]
    elif cid == "judgment":
        i = sq_to_i(action["target"]); p = s.board[i]
        eligible = [(j, q) for j, q in s.all_pieces() if q.kind != "K"]
        maximum = max((int(q.statuses.get("capture_count", 0)) for _, q in eligible), default=0)
        if not p or p.kind == "K" or int(p.statuses.get("capture_count", 0)) != maximum or maximum <= 0:
            raise ValueError("Judgment targets a non-king tied for the highest positive capture count")
        s.board[i] = None
    elif cid == "monochrome-chess":
        for _, p in s.all_pieces():
            if p.kind == "N": p.kind = "Y"
        s.pending.append({"kind": cid, "owner": owner, "persistent": True})
    elif cid == "reverse-pawns":
        if not any(p.kind == "P" and p.color == enemy for _, p in s.all_pieces()):
            raise ValueError("Reverse Pawns requires an enemy pawn")
        s.pending.append({"kind": cid, "owner": owner, "target_color": enemy,
                          "expires_at_turn_count": s.turns_taken.get(enemy, 0) + 3})
    elif cid == "sacrifice":
        sacrifice_i, protect_i = sq_to_i(action["sacrifice"]), sq_to_i(action["protect"])
        sacrificial, protected = s.board[sacrifice_i], s.board[protect_i]
        if not sacrificial or sacrificial.color != owner or sacrificial.kind == "K" or not protected or protected.color != owner or protected.kind == "K":
            raise ValueError("Sacrifice requires two allied non-king pieces")
        if _card_value(sacrificial.kind) <= _card_value(protected.kind):
            raise ValueError("The sacrificed piece must be more valuable than the protected piece")
        s.board[sacrifice_i] = None
        protected.statuses["protected_until_turn_count"] = s.turns_taken.get(owner, 0) + 3
    elif cid == "scarecrow":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind == "K": raise ValueError("Scarecrow sacrifices an allied non-king")
        s.board[i] = None
        s.pending.append({"kind": cid, "owner": owner, "square": i_to_sq(i), "due_ply": s.ply_count + 3})
    elif cid == "snipe":
        if not any(p.kind == "B" and p.color == owner for _, p in s.all_pieces()):
            raise ValueError("Snipe requires an allied bishop")
        s.pending.append({"kind": cid, "owner": owner, "expires_at_ply": s.ply_count + 1})
    elif cid == "socialism":
        if not any(p.color == enemy and p.kind != "K" for _, p in s.all_pieces()):
            raise ValueError("Socialism requires an enemy non-king")
        s.pending.append({"kind": cid, "owner": owner, "target_color": enemy,
                          "expires_at_turn_count": s.turns_taken.get(enemy, 0) + 1})
    elif cid == "suicide-bomber":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind not in {"P", "G"}:
            raise ValueError("Suicide Bomber targets an allied pawn or fanatic")
        p.statuses["suicide_bomber"] = True
    elif cid == "twins":
        targets = action.get("targets")
        if not isinstance(targets, list) or len(targets) != 2 or targets[0] == targets[1]:
            raise ValueError("Twins needs two distinct allied pieces")
        i, j = map(sq_to_i, targets); a, b = s.board[i], s.board[j]
        if not a or not b or a.color != owner or b.color != owner or a.kind == "K" or b.kind == "K":
            raise ValueError("Twins targets two allied non-kings")
        a.uid = a.uid or f"twins-{s.ply_count}-{i}"; b.uid = b.uid or f"twins-{s.ply_count}-{j}"
        a.statuses["twin_partner_uid"] = b.uid; b.statuses["twin_partner_uid"] = a.uid
    elif cid == "zugzwang":
        if not s.locate_kings()[enemy] is not None:
            raise ValueError("Zugzwang requires an enemy king")
        s.pending.append({"kind": cid, "owner": owner, "target_color": enemy,
                          "expires_at_turn_count": s.turns_taken.get(enemy, 0) + 1})
    elif cid == "fleeting-dream":
        for _, p in s.all_pieces(enemy):
            if p.extra.get("promoted_from_pawn"):
                p.kind = "P"; p.extra.pop("promoted_from_pawn", None)
    elif cid in {"relay", "solidarity"}:
        allowed = {"N", "B", "L", "C"} if cid == "solidarity" else None
        pairs = [(i, p) for i, p in s.all_pieces(owner) if p.kind != "K" and (allowed is None or p.kind in allowed)]
        if not any(_same_ray(i, j) for n, (i, _) in enumerate(pairs) for j, _ in pairs[n+1:]):
            raise ValueError(f"{cid} requires at least two aligned allied pieces")
        s.pending.append({"kind": cid, "owner": owner, "expires_at_ply": s.ply_count + 1})
    elif cid == "greek-gift":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind != "B": raise ValueError("Greek Gift sacrifices an allied bishop")
        s.board[i] = None
        s.pending.append({"kind": cid, "owner": owner, "due_owner_turn_count": s.turns_taken.get(owner, 0) + 1})
    elif cid == "brainwash":
        i, j = sq_to_i(action["sacrifice"]), sq_to_i(action["target"])
        a, b = s.board[i], s.board[j]
        if not a or a.color != owner or a.kind == "K" or not b or b.color != enemy or b.kind == "K" or _card_value(a.kind) <= _card_value(b.kind):
            raise ValueError("Brainwash sacrifices a more valuable allied piece to convert a weaker enemy")
        s.board[i] = None; b.color = owner; b.statuses["brainwashed"] = True
    elif cid == "ascension":
        qi, destination = sq_to_i(action["queen"]), action.get("to")
        q = s.board[qi]
        if not q or q.kind != "Q" or q.color != owner or not destination or s.piece_at(destination) is not None:
            raise ValueError("Ascension requires an allied queen and empty landing square")
        s.board[qi] = None
        s.pending.append({"kind": cid, "owner": owner, "square": destination,
                          "due_ply": s.ply_count + 3, "piece": {**q.to_dict(), "kind": "Q", "color": owner}})
    elif cid == "joker":
        target_id = action.get("target_card")
        target = next((x for x in s.card_instances(owner, target_id) if x.get("used", False)), None)
        if not target or target_id == cid:
            raise ValueError("Joker must target another used card")
        target["used"] = False
    else:
        return False
    return True


def _apply_card(s: State, action: dict[str, Any]) -> None:
    cid = action.get("card_id")
    from .cards import CARD_META
    meta = CARD_META.get(cid)
    if meta is None or not meta.get("implemented", False):
        raise NotImplementedError(f"Card {cid!r} has no verified handler; it is not treated as a no-op")
    if not card_is_available(s, s.turn, cid):
        raise ValueError(f"Card {cid!r} is not available")
    card = card_in_hand(s, s.turn, cid)
    assert card is not None
    owner = s.turn
    # A Nullification charge cancels a targeted opposing card effect once.
    if cid in {"assassin"}:
        pass
    else:
        targets = []
        for field in ("target", "enemy_target", "queen", "king", "rook", "knight", "to"):
            value = action.get(field)
            if isinstance(value, str) and re.fullmatch(r"[a-h][1-8]", value): targets.append(value)
        for field in ("targets", "squares"):
            value = action.get(field)
            if isinstance(value, list): targets.extend(x for x in value if isinstance(x, str) and re.fullmatch(r"[a-h][1-8]", x))
        cancelled = False
        for square in targets:
            piece = s.piece_at(square)
            if piece is not None and piece.color != owner and int(piece.statuses.get("nullification_charges", 0)) > 0:
                piece.statuses["nullification_charges"] -= 1
                if piece.statuses["nullification_charges"] <= 0: piece.statuses.pop("nullification_charges", None)
                s.pending.append({"kind":"nullified_card", "card_id":cid, "target":square, "owner":owner})
                cancelled = True
                break
        if cancelled:
            card["used"] = True
            return
    if _apply_batch_card(s, cid, action, owner):
        card["used"] = True
        return
    if cid in {"blizzard", "ice-king"}:
        for _, p in s.all_pieces():
            if p.kind == "K":
                p.statuses["frozen_until_ply"] = s.ply_count + 3
    elif cid == "barrier":
        idx = sq_to_i(action["target"])
        p = s.board[idx]
        if p is None or p.color != owner or p.kind != "R":
            raise ValueError("Barrier requires a friendly rook")
        _remove_castling_rights(s, idx, p)
        p.kind = "X"
        p.has_moved = True
    elif cid in {"transfer_tower", "transmission-tower"}:
        idx = sq_to_i(action["target"])
        p = s.board[idx]
        if p is None or p.color != owner or p.kind != "R":
            raise ValueError("Transfer Tower requires a friendly rook")
        _remove_castling_rights(s, idx, p)
        p.kind = "T"
        p.has_moved = True
    elif cid == "beacon":
        idx = sq_to_i(action["target"])
        p = s.board[idx]
        if p is None or p.color != owner or p.kind != "R":
            raise ValueError("Beacon requires a friendly rook")
        _remove_castling_rights(s, idx, p)
        p.kind = "O"
        p.has_moved = True
    elif cid == "killer":
        idx = sq_to_i(action["target"])
        p = s.board[idx]
        if p is None or p.color != owner or p.kind != "B":
            raise ValueError("Killer requires a friendly bishop")
        p.kind = "G"
        p.has_moved = True
    elif cid == "man":
        idx = sq_to_i(action["target"])
        p = s.board[idx]
        if p is None or p.kind not in MINOR_PIECES:
            raise ValueError("Man targets a bishop or knight in this implementation")
        p.kind = "M"
        p.has_moved = True
    elif cid == "archbishop":
        n_idx, target_idx = sq_to_i(action["knight"]), sq_to_i(action["target"])
        n, target = s.board[n_idx], s.board[target_idx]
        if not n or n.kind != "N" or n.color != owner or not target or target.kind != "B" or target.color != owner:
            raise ValueError("Archbishop requires a friendly knight and bishop")
        s.board[n_idx] = None
        target.kind = "L"
        target.has_moved = True
    elif cid == "chancellor":
        n_idx, target_idx = sq_to_i(action["knight"]), sq_to_i(action["target"])
        n, target = s.board[n_idx], s.board[target_idx]
        if not n or n.kind != "N" or n.color != owner or not target or target.kind != "R" or target.color != owner:
            raise ValueError("Chancellor requires a friendly knight and rook")
        s.board[n_idx] = None
        target.kind = "C"
        target.has_moved = True
    elif cid == "blockade":
        kings = s.locate_kings()
        king_idx = kings[owner]
        if king_idx is None:
            raise ValueError("Cannot place blockade without a friendly king")
        r, c = _xy(king_idx)
        for dr, dc in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]:
            dst = _idx(r + dr, c + dc)
            if dst is not None and s.board[dst] is None:
                s.board[dst] = Piece("COVER", None, expires_at_ply=s.ply_count + 3,
                                     uid=f"cover-{s.ply_count}-{dst}")
    elif cid == "seal":
        idx = sq_to_i(action["target"])
        p = s.board[idx]
        if p is None or p.color != opponent(owner) or p.kind == "K":
            raise ValueError("Seal targets a non-king enemy piece")
        s.pending.append({"kind": "seal", "owner": owner, "target_uid": p.uid,
                          "target_square": action["target"],
                          "bind_on_turn_count": s.turns_taken.get(owner, 0) + 1})
    elif cid == "breakthrough-order":
        s.pending.append({"kind": cid, "owner": owner, "expires_at_ply": s.ply_count + 1})
    elif cid == "horse-riding":
        s.pending.append({"kind": cid, "owner": owner, "expires_at_ply": s.ply_count + 1})
    elif cid == "overtake":
        s.pending.append({"kind": cid, "owner": owner, "expires_at_ply": s.ply_count + 1})
    elif cid == "bishop-infiltration":
        s.pending.append({"kind": cid, "owner": owner, "target_color": owner,
                          "expires_at_turn_count": s.turns_taken.get(owner, 0) + 3})
    elif cid == "black-hole":
        s.pending.append({"kind": cid, "owner": owner, "persistent": True})
    elif cid == "ice-sheet":
        target_color = opponent(owner)
        s.pending.append({"kind": cid, "owner": owner, "target_color": target_color,
                          "expires_at_turn_count": s.turns_taken.get(target_color, 0) + 3})
    elif cid == "royal-command":
        s.pending.append({"kind": cid, "owner": owner,
                          "expires_at_turn_count": s.turns_taken.get(owner, 0) + 2})
    elif cid == "taunt":
        target_color = opponent(owner)
        s.pending.append({"kind": cid, "owner": owner, "target_color": target_color,
                          "expires_at_turn_count": s.turns_taken.get(target_color, 0) + 1})
    elif cid == "last-resistance":
        king_idx = s.locate_kings()[owner]
        if king_idx is None:
            raise ValueError("Last Resistance requires an allied king")
        king = s.board[king_idx]
        king.statuses["protected_until_turn_count"] = s.turns_taken.get(owner, 0) + 3
    elif cid == "royal-shield":
        idx = sq_to_i(action["target"]); p = s.board[idx]
        if p is None or p.color != owner or p.kind == "K":
            raise ValueError("Royal Shield requires an allied non-king piece")
        p.statuses["protected_until_move"] = True
    elif cid == "disarm":
        idx = sq_to_i(action["target"]); p = s.board[idx]
        if p is None or p.color != opponent(owner) or p.kind == "K":
            raise ValueError("Disarm requires a non-king enemy target")
        p.statuses["cannot_capture_until_turn_count"] = s.turns_taken.get(p.color, 0) + 1
    elif cid == "cleanup":
        idx = sq_to_i(action["target"]); p = s.board[idx]
        if p is None or p.color != owner or p.kind == "K":
            raise ValueError("Cleanup may remove an allied non-king piece only")
        s.board[idx] = None
    elif cid == "extinction":
        idx = sq_to_i(action["target"]); p = s.board[idx]
        if p is None or p.color != owner or p.kind not in {"N", "B"}:
            raise ValueError("Extinction targets an allied bishop or knight")
        doomed = p.kind
        for i, q in list(s.all_pieces()):
            if q.kind == doomed:
                s.board[i] = None
    elif cid == "bribe":
        idx = sq_to_i(action["target"]); p = s.board[idx]
        if p is None or p.color != owner or p.kind != "N":
            raise ValueError("Bribe targets an allied knight")
        p.kind = "A"
        p.statuses["temporary_original_kind"] = "N"
        p.statuses["temporary_until_turn_count"] = s.turns_taken.get(owner, 0) + 3
    elif cid == "homecoming":
        idx = sq_to_i(action["target"]); p = s.board[idx]
        destination = action.get("to")
        if p is None or p.color != owner or not destination or s.piece_at(destination) is not None:
            raise ValueError("Homecoming requires an allied piece and empty recorded origin")
        if p.extra.get("origin_square") != destination:
            raise ValueError("Homecoming destination must match the piece's recorded origin_square")
        s.board[idx] = None
        p.has_moved = True
        s.board[sq_to_i(destination)] = p
    elif cid == "severance":
        idx = sq_to_i(action["target"]); p = s.board[idx]
        if p is None or p.color != opponent(owner) or p.kind not in {"R", "B", "Q"}:
            raise ValueError("Severance targets an enemy rook, bishop or queen")
        p.statuses["max_slide_until_turn_count"] = s.turns_taken.get(p.color, 0) + 2
    elif cid == "stake":
        idx = sq_to_i(action["target"]); p = s.board[idx]
        if p is None or p.color != owner or p.kind == "K":
            raise ValueError("Stake targets an allied non-king piece")
        p.statuses["staked_until_turn_count"] = s.turns_taken.get(owner, 0) + 4
    elif cid == "outpost":
        idx = sq_to_i(action["target"]); p = s.board[idx]
        if p is None or p.color != owner or p.kind == "K":
            raise ValueError("Outpost targets an allied non-king piece")
        p.statuses["protected_until_move"] = True
    elif cid == "empty-lunchbox":
        idx = sq_to_i(action["target"]); p = s.board[idx]
        if p is None or p.color != opponent(owner) or p.kind == "K":
            raise ValueError("Empty Lunchbox targets a non-king enemy piece")
        p.statuses["empty_lunchbox_owner"] = owner
        p.statuses["empty_lunchbox_due_ply"] = s.ply_count + 3
    elif cid == "traitor":
        eligible = [(i, p) for i, p in s.all_pieces(opponent(owner)) if p.kind != "K" and p.has_moved]
        if not eligible:
            raise ValueError("Traitor requires an enemy non-king piece that has moved")
        values = {"P": 1, "M": 1, "N": 3, "B": 3, "R": 5, "Q": 9, "A": 9, "C": 7, "L": 7, "G": 4}
        idx, p = min(eligible, key=lambda ip: (values.get(ip[1].kind, 4), ip[0]))
        p.color = owner
        p.statuses["converted_by_traitor"] = True
    elif cid == "pawn-storm":
        targets = action.get("targets")
        if not isinstance(targets, list) or not targets or len(set(targets)) != len(targets):
            raise ValueError("Pawn Storm requires a nonempty unique target list")
        dr = -1 if owner == WHITE else 1
        for square in targets:
            idx = sq_to_i(square); p = s.board[idx]
            if p is None or p.color != owner or p.kind != "P":
                raise ValueError("Pawn Storm targets allied pawns only")
            r, c = _xy(idx); dst = _idx(r + dr, c)
            if dst is None or s.board[dst] is not None:
                raise ValueError(f"Pawn Storm forward square is not empty for {square}")
        for square in targets:
            idx = sq_to_i(square); p = s.board[idx]
            r, c = _xy(idx); dst = _idx(r + dr, c)
            s.board[idx] = None; p.has_moved = True
            p.statuses["no_capture_until_turn_count"] = s.turns_taken.get(owner, 0) + 1
            s.board[dst] = p
        s.ep_square = None
    elif cid == "disassembly":
        if not any(p.kind == "Q" and p.color == owner for _, p in s.all_pieces()):
            raise ValueError("Disassembly requires an allied queen")
        s.pending.append({"kind": "disassembly", "owner": owner, "expires_at_ply": s.ply_count + 1})
    elif cid == "ultimatum":
        for _, p in s.all_pieces():
            if p.kind != "K":
                p.statuses["ultimatum_due_ply"] = s.ply_count + 4
                p.statuses["ultimatum_marked_ply"] = s.ply_count
    else:
        raise NotImplementedError(f"Missing action handler for {cid!r}")
    card["used"] = True


def _process_turn_end(s: State, mover: str) -> None:
    """End-of-turn hooks for the currently implemented cards/pieces."""
    s.pending = [e for e in s.pending if not (
        e.get("kind") == "pawn_captured_marker" and e.get("color") == mover
        and int(e.get("valid_owner_turn_count", 10**9)) <= s.turns_taken.get(mover, 0)
    )]
    # Crown: the piece standing on the objective is immobile while claiming it.
    for event in list(s.pending):
        if event.get("kind") == "crown":
            square = event.get("square")
            piece = s.piece_at(square) if square else None
            if piece is not None and piece.color == mover:
                event["holder"] = mover
                if int(event.get("last_counted_turn", -1)) != s.turns_taken.get(mover, 0):
                    event["hold_turns"] = int(event.get("hold_turns", 0)) + 1
                    event["last_counted_turn"] = s.turns_taken.get(mover, 0)
                if int(event.get("hold_turns", 0)) >= 10:
                    s.outcome = {"result": "win", "winner": mover, "reason": "crown_control"}
                    return
            elif piece is None:
                event["holder"] = None; event["hold_turns"] = 0
    # Othello converts contiguous enemy lines bracketed by mover pieces.
    for event in list(s.pending):
        if event.get("kind") != "othello" or event.get("owner") != mover:
            continue
        rays = [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]
        to_flip: set[int] = set()
        for src, piece in s.all_pieces(mover):
            r, c = _xy(src)
            for dr, dc in rays:
                cells=[]; rr,cc=r+dr,c+dc
                while 0 <= rr < 8 and 0 <= cc < 8:
                    j=rr*8+cc; q=s.board[j]
                    if q is None or q.color is None: break
                    if q.color == mover:
                        if cells: to_flip.update(cells)
                        break
                    cells.append(j); rr+=dr; cc+=dc
        for i in to_flip:
            if s.board[i] is not None: s.board[i].color = mover
        s.pending.remove(event)
    # Rule Bombs: entering a marked square detonates its cross-shaped blast.
    for event in list(s.pending):
        if event.get("kind") == "rule-bombs":
            # The movement hook stores the just-resolved destination for this ply.
            dst = event.pop("trigger_square", None)
            if dst in event.get("squares", []):
                center = sq_to_i(dst); r,c=_xy(center)
                blast={center}
                for dr,dc in ((1,0),(-1,0),(0,1),(0,-1)):
                    j=_idx(r+dr,c+dc)
                    if j is not None: blast.add(j)
                for j in blast: s.board[j]=None
                s.pending.remove(event)
    # Periodic Collapse removes the border after each twentieth complete move.
    if s.ply_count and s.ply_count % 40 == 0:
        if any(e.get("kind") == "periodic-collapse" for e in s.pending):
            border=set(range(8)) | set(range(56,64)) | {r*8 for r in range(8)} | {r*8+7 for r in range(8)}
            for i in border: s.board[i]=None
    # Capture the Flag: retain an invader on the opposite flag for a full turn to win.
    for event in list(s.pending):
        if event.get("kind") != "capture-the-flag": continue
        flags={WHITE:event.get("white_flag"), BLACK:event.get("black_flag")}
        invader=None
        for flag_owner, square in flags.items():
            p=s.piece_at(square) if square else None
            if p is not None and p.color == opponent(flag_owner): invader=p.color
        if invader is None:
            event["invader"] = None; event["invader_since_ply"] = None
        elif event.get("invader") != invader:
            event["invader"] = invader; event["invader_since_ply"] = s.ply_count
        elif event.get("invader_since_ply") is not None and s.ply_count-int(event["invader_since_ply"]) >= 2:
            s.outcome = {"result":"win", "winner":invader, "reason":"capture_the_flag"}; return
    # Revolving Door rotates all occupants adjacent to each marked rook clockwise.
    for center, door in list(s.all_pieces()):
        if not door.statuses.get("revolving_door"): continue
        r,c=_xy(center)
        ring=[]
        for dr,dc in ((-1,-1),(-1,0),(-1,1),(0,1),(1,1),(1,0),(1,-1),(0,-1)):
            j=_idx(r+dr,c+dc)
            if j is not None: ring.append(j)
        if len(ring) > 1:
            old=[s.board[j] for j in ring]
            for idx, square in enumerate(ring): s.board[square]=old[(idx-1)%len(old)]
    # Roller lays a temporary highway on the squares traversed by the latest rook move.
    for event in list(s.pending):
        if event.get("kind") == "roller" and event.get("owner") == mover:
            if event.get("path"):
                s.pending.append({"kind":"highway", "owner":mover, "squares":event["path"], "expires_at_ply":s.ply_count+2})
            s.pending.remove(event)
    # Resolve's first pawn action after any pawn capture keeps the same player's turn.
    # Captured-pawn marker is consumed after being used by the movement routine.
    # Collapse removes the current outer ring after the owner's next completed move.
    for effect in list(s.pending):
        if effect.get("kind") == "collapse" and effect.get("owner") == mover and s.turns_taken.get(mover, 0) >= int(effect.get("expires_at_turn_count", 10**9)):
            for i in set(list(range(8)) + list(range(56, 64)) + [r*8 for r in range(8)] + [r*8+7 for r in range(8)]):
                s.board[i] = None
            s.pending.remove(effect)
    # Conveyor rotates all perimeter occupants one cell clockwise after every ply.
    if any(e.get("kind") == "conveyor" for e in s.pending):
        ring = list(range(8)) + [r*8+7 for r in range(1,7)] + list(range(63,55,-1)) + [r*8 for r in range(6,0,-1)]
        old = [s.board[i] for i in ring]
        for idx, square in enumerate(ring): s.board[square] = old[(idx-1) % len(ring)]
    # Greek Gift resolves at the owner's next turn end, sacrificing a bishop already done on activation.
    for effect in list(s.pending):
        if effect.get("kind") == "greek-gift" and effect.get("owner") == mover and s.turns_taken.get(mover, 0) >= int(effect.get("due_owner_turn_count", 10**9)):
            king_sq = s.locate_kings().get(opponent(mover))
            if king_sq is not None:
                kr, kc = _xy(king_sq)
                for rr in range(max(0, kr-1), min(7, kr+1)+1):
                    for cc in range(max(0, kc-1), min(7, kc+1)+1):
                        i = rr*8+cc; q = s.board[i]
                        if q is not None and q.kind == "P" and q.color == opponent(mover): s.board[i] = None
            s.pending.remove(effect)
    # Killer automatically captures the enemy king at its turn end if a legal
    # bounded-diagonal capture is currently available.
    king_sq = s.locate_kings()[opponent(mover)]
    if king_sq is not None:
        for src, p in list(s.all_pieces(mover)):
            if p.kind != "G" or int(p.statuses.get("frozen_until_ply", -1)) > s.ply_count:
                continue
            if any(m.get("to") == i_to_sq(king_sq) for m in _piece_moves(s, src)):
                s.board[src] = None
                s.board[king_sq] = p
                p.has_moved = True
                s.outcome = {"result": "win", "winner": mover, "reason": "killer_auto_capture"}
                break
    from .card_ports_batch5 import fifth_turn_end
    from .card_ports_batch6 import sixth_turn_end
    fifth_turn_end(s, mover)
    sixth_turn_end(s, mover)


def _expire_timed_effects(s: State) -> None:
    # Delayed deployments and explosions are resolved only at their due ply.
    for effect in list(s.pending):
        due = effect.get("due_ply")
        if due is None or s.ply_count < int(due):
            continue
        kind = effect.get("kind")
        if kind == "ascension":
            square = effect.get("square")
            if square and s.piece_at(square) is None and isinstance(effect.get("piece"), dict):
                s.board[sq_to_i(square)] = _piece_from_dict(effect["piece"])
            elif isinstance(effect.get("piece"), dict):
                # If the marked landing square has become occupied, land on the
                # closest empty square (distance, then algebraic-index tie break).
                empty = [i for i, p in enumerate(s.board) if p is None]
                if empty:
                    dest = min(empty, key=lambda i: (_move_distance(sq_to_i(square), i), i))
                    s.board[dest] = _piece_from_dict(effect["piece"])
            s.pending.remove(effect)
        elif kind == "scarecrow":
            square = effect.get("square")
            if square and s.piece_at(square) is None:
                i = sq_to_i(square)
                s.board[i] = Piece("COVER", None, uid=f"scarecrow-{s.ply_count}-{i}")
            s.pending.remove(effect)
        elif kind == "gale":
            majors = {"Q", "R", "B", "A", "C", "L", "H"}
            to_remove = []
            for i, p in s.all_pieces():
                if p.kind not in majors:
                    continue
                r, c = _xy(i)
                neighbour_major = False
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        if dr == dc == 0: continue
                        j = _idx(r+dr, c+dc)
                        if j is not None and s.board[j] is not None and s.board[j].kind in majors:
                            neighbour_major = True
                if not neighbour_major: to_remove.append(i)
            for i in to_remove: s.board[i] = None
            s.pending.remove(effect)
    for i, p in enumerate(s.board):
        if p is None:
            continue
        if p.expires_at_ply is not None and s.ply_count >= int(p.expires_at_ply):
            s.board[i] = None
            continue
        until = p.statuses.get("frozen_until_ply")
        if until is not None and s.ply_count >= int(until):
            p.statuses.pop("frozen_until_ply", None)
        due = p.statuses.get("empty_lunchbox_due_ply")
        if due is not None and s.ply_count >= int(due):
            owner = p.statuses.get("empty_lunchbox_owner")
            king = s.locate_kings().get(owner) if owner in COLORS else None
            r, c = _xy(i)
            adjacent = False
            if king is not None:
                kr, kc = _xy(king)
                adjacent = max(abs(kr-r), abs(kc-c)) <= 1
            if not adjacent:
                s.board[i] = None
                continue
            p.statuses.pop("empty_lunchbox_due_ply", None)
            p.statuses.pop("empty_lunchbox_owner", None)
        temporary_until = p.statuses.get("temporary_until_turn_count")
        if temporary_until is not None and p.color in COLORS and s.turns_taken.get(p.color, 0) >= int(temporary_until):
            p.kind = p.statuses.pop("temporary_original_kind", p.kind)
            p.statuses.pop("temporary_until_turn_count", None)
        ultimatum_due = p.statuses.get("ultimatum_due_ply")
        if ultimatum_due is not None and s.ply_count >= int(ultimatum_due):
            marked_at = int(p.statuses.get("ultimatum_marked_ply", -1))
            last_moved = int(p.extra.get("last_moved_ply", -1))
            if p.kind != "K" and last_moved <= marked_at:
                s.board[i] = None
                continue
            p.statuses.pop("ultimatum_due_ply", None)
            p.statuses.pop("ultimatum_marked_ply", None)
    # Pending one-turn effects expire only after the move they enabled has resolved.
    kept = []
    for effect in s.pending:
        if effect.get("expires_at_ply") is not None and s.ply_count >= int(effect["expires_at_ply"]):
            continue
        owner = effect.get("owner")
        target_color = effect.get("target_color")
        if effect.get("expires_at_turn_count") is not None:
            if target_color in COLORS:
                if s.turns_taken.get(target_color, 0) >= int(effect["expires_at_turn_count"]):
                    continue
            elif owner in COLORS and s.turns_taken.get(owner, 0) >= int(effect["expires_at_turn_count"]):
                continue
        kept.append(effect)
    s.pending = kept


def process_automatic_effects(s: State) -> None:
    # Active Beacon: becomes activated when >=6 adjacent cells are occupied, removes
    # all non-king neighboring pieces, and wins if it survives three plies.
    for src, p in list(s.all_pieces()):
        if p.kind != "O":
            continue
        r, c = _xy(src)
        neighbours = [j for dr, dc in [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]
                      if (j := _idx(r+dr,c+dc)) is not None]
        occupied = [j for j in neighbours if s.board[j] is not None]
        if not p.statuses.get("beacon_activated") and len(occupied) >= 6:
            p.statuses["beacon_activated"] = True
            p.statuses["beacon_activated_at_ply"] = s.ply_count
            for j in occupied:
                q = s.board[j]
                if q is not None and q.kind != "K":
                    s.board[j] = None
        if p.statuses.get("beacon_activated") and p.color in COLORS:
            if s.ply_count - int(p.statuses["beacon_activated_at_ply"]) >= 3:
                s.outcome = {"result": "win", "winner": p.color, "reason": "beacon_survived"}
                return


def process_turn_start(s: State, color: str) -> None:
    from .card_ports_batch4 import fourth_turn_start
    from .card_ports_batch5 import fifth_turn_start
    from .card_ports_batch6 import sixth_turn_start
    fifth_turn_start(s, color)
    fourth_turn_start(s, color)
    sixth_turn_start(s, color)
    if s.outcome is not None:
        return
    # Timed deterministic card resolutions.
    for event in list(s.pending):
        if event.get("kind") == "icbm" and event.get("owner") == color and s.turns_taken.get(color, 0) >= int(event.get("due_owner_turn_count", 10**9)):
            source = next((i for i, p in s.all_pieces(color) if p.uid == event.get("source_uid")), None)
            target = next((i for i, p in s.all_pieces(opponent(color)) if p.uid == event.get("target_uid")), None)
            if source is not None: s.board[source] = None
            center = target if target is not None else (sq_to_i(event["target_square"]) if event.get("target_square") else None)
            if center is not None:
                cr, cc = _xy(center)
                for rr in range(max(0, cr-1), min(7, cr+1)+1):
                    for col in range(max(0, cc-1), min(7, cc+1)+1): s.board[rr*8+col] = None
            s.pending.remove(event)
    for event in list(s.pending):
        if event.get("kind") == "revelation" and s.ply_count >= int(event.get("due_ply", 10**9)):
            def material(side: str) -> int:
                return sum(_card_value(p.kind) for _, p in s.all_pieces(side) if p.kind != "K")
            white_score, black_score = material(WHITE), material(BLACK)
            s.outcome = ({"result": "draw", "reason": "revelation_material_tie"} if white_score == black_score else
                         {"result": "win", "winner": WHITE if white_score > black_score else BLACK, "reason": "revelation_material"})
            s.pending.remove(event)
            return
    for event in list(s.pending):
        if event.get("kind") == "crown":
            square = event.get("square")
            piece = s.piece_at(square) if square else None
            if piece is None:
                event["holder"] = None; event["hold_turns"] = 0
            elif piece.color in COLORS:
                if event.get("holder") == piece.color:
                    if s.turns_taken.get(color, 0) > int(event.get("last_counted_turn", -1)) and color == piece.color:
                        event["hold_turns"] = int(event.get("hold_turns", 0)) + 1
                        event["last_counted_turn"] = s.turns_taken.get(color, 0)
                else:
                    event["holder"] = piece.color; event["hold_turns"] = 0
            if int(event.get("hold_turns", 0)) >= 10:
                s.outcome = {"result": "win", "winner": event["holder"], "reason": "crown_control"}
                return
    # Encouragement: allied pieces adjacent to the king receive a protection window.
    king_sq = s.locate_kings().get(color)
    if king_sq is not None and card_in_hand(s, color, "encouragement") is not None:
        kr, kc = _xy(king_sq)
        for i, p in s.all_pieces(color):
            r, c = _xy(i)
            if max(abs(kr-r), abs(kc-c)) <= 1:
                p.statuses["protected_until_turn_count"] = max(
                    int(p.statuses.get("protected_until_turn_count", 0)), s.turns_taken.get(color, 0) + 2)
    # Penta Check: win at the start of the owner's turn after checking the enemy
    # king at least five times. Counts are updated immediately after each move,
    # before the opponent's turn-start hooks run.
    if card_in_hand(s, color, "penta-check") is not None or card_in_hand(s, color, "penta_check") is not None:
        if s.check_count.get(color, 0) >= 5 and s.locate_kings()[opponent(color)] is not None:
            s.outcome = {"result": "win", "winner": color, "reason": "penta_check_condition"}
            return
    # Hope wins if the player starts a turn with <= 2 allied pieces including king.
    if card_in_hand(s, color, "hope") is not None:
        count = sum(1 for _, p in s.all_pieces(color))
        if count <= 2 and s.locate_kings()[color] is not None:
            s.outcome = {"result": "win", "winner": color, "reason": "hope_condition"}
            return
    # Delayed Seal binds its target on the caster's next turn start. It is released
    # when another allied piece makes a move (handled in _apply_move below).
    for event in list(s.pending):
        if event.get("kind") != "seal" or event.get("owner") != color:
            continue
        if s.turns_taken.get(color, 0) >= int(event.get("bind_on_turn_count", 0)):
            target = next(((i, p) for i, p in s.all_pieces() if p.uid == event.get("target_uid")), None)
            if target is not None:
                target[1].statuses["bound"] = True
                target[1].statuses["bound_by"] = color
            s.pending.remove(event)


def _is_king_attacked_by(s: State, attacker: str) -> bool:
    enemy_king = s.locate_kings()[opponent(attacker)]
    return enemy_king is not None and any(
        piece_can_capture_square(s, src, enemy_king) for src, _ in s.all_pieces(attacker)
    )


def _record_check_after_move(s: State, mover: str, before_state: Optional[State] = None) -> None:
    # Penta Check counts a new check event (not every consecutive ply during
    # which the king remains under attack), matching the source engine's
    # before/after transition test. This Python port uses its current direct
    # attack model; full variant-aware source parity remains unverified.
    if card_in_hand(s, mover, "penta-check") is None and card_in_hand(s, mover, "penta_check") is None:
        return
    attacked_now = _is_king_attacked_by(s, mover)
    attacked_before = _is_king_attacked_by(before_state, mover) if before_state is not None else False
    if attacked_now and not attacked_before:
        s.check_count[mover] = min(5, s.check_count.get(mover, 0) + 1)


def _special_victory_winners(s: State) -> dict[str, list[str]]:
    """Evaluate the independently ported passive victory rules.

    These predicates are sourced from the card descriptions and checked against
    the corresponding legacy-bundle helpers where applicable. They are a strict
    subset of the full V19 simultaneous-victory priority engine.
    """
    winners: dict[str, list[str]] = {WHITE: [], BLACK: []}
    kings = s.locate_kings()
    for color in COLORS:
        enemy_king = kings[opponent(color)]
        if card_in_hand(s, color, "bina-mate") is not None and enemy_king is not None:
            attackers = sum(1 for sq, p in s.all_pieces(color) if piece_can_capture_square(s, sq, enemy_king))
            if attackers >= 2:
                winners[color].append("bina_mate")
        for _, reaper in s.all_pieces(color):
            if reaper.kind == "W" and int(reaper.statuses.get("reaper_adjacent_losses", 0)) >= 2:
                winners[color].append("reaper")
                break
        if _pending_effect(s, "macho-chess", owner=color) is not None:
            king = kings[color]
            target_row = 0 if color == WHITE else 7
            if king is not None and _xy(king)[0] == target_row:
                winners[color].append("macho_chess")
        if card_in_hand(s, color, "racing-king") is not None:
            king = kings[color]
            target_row = 0 if color == WHITE else 7
            if king is not None and _xy(king)[0] == target_row:
                winners[color].append("racing_king")
        if card_in_hand(s, color, "religious-victory") is not None:
            own_bishops = sum(1 for _, p in s.all_pieces(color) if p.kind == "B")
            enemy_bishops = sum(1 for _, p in s.all_pieces(opponent(color)) if p.kind == "B")
            if own_bishops - enemy_bishops >= 3:
                winners[color].append("religious_victory")
        if card_in_hand(s, color, "gomoku") is not None:
            for col in range(8):
                run = 0
                for row in range(8):
                    piece = s.board[row * 8 + col]
                    if piece is not None and piece.color == color:
                        run += 1
                        if run >= 5:
                            winners[color].append("gomoku")
                            break
                    else:
                        run = 0
                if "gomoku" in winners[color]:
                    break
        if card_in_hand(s, color, "highlander") is not None:
            own = [p for _, p in s.all_pieces(color)]
            kinds = [p.kind for p in own]
            # Current V19 text specifies at least four kinds including a king,
            # with no duplicate piece type among that side's surviving pieces.
            if len(kinds) >= 4 and "K" in kinds and len(set(kinds)) == len(kinds):
                winners[color].append("highlander")
    return winners


def check_terminal(s: State, check_no_actions: bool = True, _current_key: Optional[str] = None) -> Optional[dict[str, Any]]:
    if s.outcome is not None:
        return s.outcome
    kings = s.locate_kings()
    # Democracy replaces king-capture loss with the condition that all allied pawns
    # have been removed. It is checked before ordinary missing-king adjudication.
    for color in COLORS:
        if card_in_hand(s, color, "democracy") is not None and not any(p.kind == "P" for _, p in s.all_pieces(color)):
            s.outcome = {"result": "win", "winner": opponent(color), "reason": "democracy_all_pawns_captured"}
            return s.outcome
    white_democracy_alive = card_in_hand(s, WHITE, "democracy") is not None and kings[WHITE] is None and any(p.kind == "P" for _, p in s.all_pieces(WHITE))
    black_democracy_alive = card_in_hand(s, BLACK, "democracy") is not None and kings[BLACK] is None and any(p.kind == "P" for _, p in s.all_pieces(BLACK))
    if kings[WHITE] is None and not white_democracy_alive and kings[BLACK] is None and not black_democracy_alive:
        s.outcome = {"result": "draw", "reason": "both_kings_missing"}
    elif kings[WHITE] is None and not white_democracy_alive:
        s.outcome = {"result": "win", "winner": BLACK, "reason": "king_captured"}
    elif kings[BLACK] is None and not black_democracy_alive:
        s.outcome = {"result": "win", "winner": WHITE, "reason": "king_captured"}
    if s.outcome is not None:
        return s.outcome
    special_winners = _special_victory_winners(s)
    active_winners = [color for color in COLORS if special_winners[color]]
    if len(active_winners) == 2:
        s.outcome = {"result": "draw", "reason": "simultaneous_special_victory", "conditions": special_winners}
        return s.outcome
    if len(active_winners) == 1:
        winner = active_winners[0]
        s.outcome = {"result": "win", "winner": winner, "reason": special_winners[winner][0], "conditions": special_winners}
        return s.outcome
    # A state-in API is given an already resolved position at the start of the
    # side-to-move's turn, so turn-start win conditions must be checked even
    # when the caller did not arrive through apply_action().
    if (card_in_hand(s, s.turn, "penta-check") is not None or card_in_hand(s, s.turn, "penta_check") is not None) and s.check_count.get(s.turn, 0) >= 5:
        s.outcome = {"result": "win", "winner": s.turn, "reason": "penta_check_condition"}
        return s.outcome
    if s.halfmove_clock >= 100:
        s.outcome = {"result": "draw", "reason": "fifty_move_rule"}
        return s.outcome
    key = _current_key or s.position_key()
    previous = s.history + ([key] if not s.history or s.history[-1] != key else [])
    if previous.count(key) >= 3:
        s.outcome = {"result": "draw", "reason": "threefold_repetition"}
        return s.outcome
    # In this state-in/best-move-out engine, every node is a resolved playable position.
    if check_no_actions:
        from .cards import assert_cards_supported
        assert_cards_supported(s)
        if not generate_actions(s, validate_cards=False, respect_terminal=False):
            s.outcome = {"result": "win", "winner": opponent(s.turn), "reason": "no_legal_actions"}
            return s.outcome
    return None


def _apply_move_release_seal(s: State, mover: str, moved_piece: Piece) -> None:
    for _, p in s.all_pieces():
        if p.statuses.get("bound_by") == mover and moved_piece is not p:
            p.statuses.pop("bound", None)
            p.statuses.pop("bound_by", None)


def legal_moves_for_piece(s: State, square: str) -> list[dict[str, Any]]:
    idx = sq_to_i(square)
    p = s.board[idx]
    if p is None:
        return []
    if p.color != s.turn:
        return []
    return _piece_moves(s, idx)


def export_json(s: State, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(s.to_dict(), f, ensure_ascii=False, indent=2)
