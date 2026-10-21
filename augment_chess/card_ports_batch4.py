"""Fourth batch of deterministic, locally tested card ports.

These handlers are deliberately explicit. Random source effects are resolved via a
stable state-derived choice so search is repeatable; this is an approximation to the
source game's RNG and is not advertised as browser-runtime equivalence.
"""
from __future__ import annotations
from hashlib import blake2b
from itertools import combinations
import json
from typing import Any

FOURTH_BATCH_IDS = frozenset({
    "apprentice-knights", "assassin", "backward-knight", "camouflage-color",
    "checker", "eastern-policy", "evasion", "fanatical-ritual", "file-surge",
    "freeze", "frenzy", "ghost", "guard", "herald", "holdout", "hook",
    "horde", "imperial-studies", "iron-monarch", "capture-the-flag",
    "infiltration", "hypocrisy", "parry", "platform", "siege-ram", "berserker",
    "mutation", "counterattack", "metal", "grappler", "don-quixote", "wanted",
    "grudge", "standard-bearer", "siren", "thief", "black-magic", "witch-trial",
    "paladin", "lobster",
})


def _stable_pick(state: Any, key: str, items: list[Any], n: int = 1) -> list[Any]:
    if not items or n <= 0:
        return []
    token = state.state_hash() + ":" + key
    digest = blake2b(token.encode(), digest_size=16).digest()
    start = int.from_bytes(digest, "big") % len(items)
    ordered = items[start:] + items[:start]
    return ordered[:min(n, len(ordered))]


def _empty_squares(s: Any) -> list[str]:
    from .engine import i_to_sq
    return [i_to_sq(i) for i, p in enumerate(s.board) if p is None]


def fourth_batch_actions(s: Any) -> list[dict[str, Any]]:
    from .engine import card_is_available, i_to_sq, opponent
    color, enemy = s.turn, opponent(s.turn)
    own, foe = list(s.all_pieces(color)), list(s.all_pieces(enemy))
    out: list[dict[str, Any]] = []
    for card in s.card_instances(color):
        cid = card.get("id")
        if cid not in FOURTH_BATCH_IDS or not card_is_available(s, color, cid):
            continue
        if cid in {"camouflage-color", "evasion", "fanatical-ritual", "freeze", "platform", "black-magic"}:
            out.append({"type": "use_card", "card_id": cid})
        elif cid == "assassin":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind == "N")
        elif cid == "eastern-policy":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind in {"N", "B"})
        elif cid == "frenzy":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind == "P")
        elif cid == "hook":
            queens = [i_to_sq(i) for i, p in own if p.kind == "Q"]
            rooks = [i_to_sq(i) for i, p in own if p.kind == "R"]
            out.extend({"type": "use_card", "card_id": cid, "queen": q, "rook": r} for q in queens for r in rooks if q != r)
        elif cid == "lobster":
            empties = _empty_squares(s)
            # Cap branching while keeping deterministic representative placements.
            for sq in empties[:24]:
                out.append({"type": "use_card", "card_id": cid, "target": sq})
        elif cid == "parry":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind != "K")
        elif cid == "siege-ram":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind == "R")
        elif cid == "berserker":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind == "R")
        elif cid == "counterattack":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind == "P")
        elif cid == "metal":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind in {"R", "B", "Q"})
        elif cid == "grappler":
            queens = [i_to_sq(i) for i, p in own if p.kind == "Q"]
            minors = [i_to_sq(i) for i, p in own if p.kind in {"N", "B"}]
            out.extend({"type": "use_card", "card_id": cid, "queen": q, "sacrifice": m} for q in queens for m in minors if q != m)
        elif cid == "don-quixote":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind == "R")
        elif cid == "standard-bearer":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind == "P")
        elif cid == "siren":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind == "Q")
        elif cid == "witch-trial":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in foe if p.kind != "K")
        elif cid == "paladin":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind == "N")
        elif cid == "capture-the-flag":
            whites = [sq for sq in _empty_squares(s) if sq[1] == "1"]
            blacks = [sq for sq in _empty_squares(s) if sq[1] == "8"]
            if whites and blacks:
                out.append({"type": "use_card", "card_id": cid, "squares": [whites[0], blacks[0]]})
        elif cid == "hypocrisy":
            # Four selected empty squares; provide bounded candidate sets for search.
            empties = _empty_squares(s)
            center_order = sorted(empties, key=lambda sq: (abs("abcdefgh".index(sq[0])-3.5)+abs(int(sq[1])-4.5), sq))
            candidates = center_order[:10]
            if len(candidates) >= 4:
                for squares in list(combinations(candidates, 4))[:32]:
                    out.append({"type": "use_card", "card_id": cid, "squares": list(squares)})
    return out


def initialize_fourth_passives(s: Any) -> None:
    """Apply one-shot acquisition effects. Each instance carries an idempotence bit."""
    from .engine import COLORS, Piece, WHITE, BLACK, i_to_sq, sq_to_i, opponent
    for color in COLORS:
        for card in s.card_instances(color):
            cid = card.get("id")
            if cid not in FOURTH_BATCH_IDS or card.get("passive_initialized"):
                continue
            passive_ids = {"apprentice-knights", "checker", "file-surge", "ghost", "guard", "herald",
                           "holdout", "horde", "imperial-studies", "iron-monarch", "infiltration",
                           "wanted", "grudge", "thief", "mutation", "backward-knight"}
            if cid not in passive_ids:
                continue
            own = list(s.all_pieces(color))
            if cid == "apprentice-knights":
                start_row = 6 if color == WHITE else 1
                for col in (1, 6):
                    i = start_row * 8 + col
                    p = s.board[i]
                    if p and p.kind == "P" and p.color == color:
                        p.kind = "S"
                        p.statuses["seed_owner"] = color
            elif cid == "checker":
                # Four checkers are deployed on the nearest empty cells of the owner's
                # third and fourth ranks. Checker movement is implemented by kind D.
                rows = (5, 4) if color == WHITE else (2, 3)
                for row in rows:
                    for col in range(8):
                        i = row * 8 + col
                        if s.board[i] is None:
                            s.board[i] = Piece("D", color, has_moved=False,
                                               uid=f"checker-{color}-{s.ply_count}-{i}")
                            break
                    if sum(1 for _, p in s.all_pieces(color) if p.kind == "D") >= 4:
                        break
                while sum(1 for _, p in s.all_pieces(color) if p.kind == "D") < 4:
                    empties = [i for i, p in enumerate(s.board) if p is None]
                    if not empties: break
                    i = empties[0]
                    s.board[i] = Piece("D", color, uid=f"checker-{color}-{s.ply_count}-{i}")
            elif cid == "ghost":
                for _, p in own:
                    if p.kind == "P": p.statuses["ghost_pawn"] = True
            elif cid == "guard":
                king = s.locate_kings()[color]
                if king is not None:
                    col = king % 8
                    for i, p in own:
                        if p.kind == "P" and i % 8 == col:
                            p.kind = "G"; p.statuses["guard_from_pawn"] = True
            elif cid == "herald":
                rooks = [(i, p) for i, p in own if p.kind == "R"]
                chosen = _stable_pick(s, f"{cid}:{color}", rooks)
                if chosen:
                    chosen[0][1].kind = "W"
                    chosen[0][1].statuses["herald"] = True
            elif cid == "holdout":
                pawns = [(i, p) for i, p in own if p.kind == "P"]
                chosen = _stable_pick(s, f"{cid}:{color}", pawns)
                if chosen:
                    chosen[0][1].statuses["holdout_due_turn_count"] = s.turns_taken.get(color, 0) + 28
            elif cid == "horde":
                for _, p in own:
                    if p.kind not in {"K", "P"}:
                        p.kind = "P"
                        p.statuses["horde_converted"] = True
                        p.has_moved = True
            elif cid == "infiltration":
                card["infiltration_enabled"] = True
            elif cid == "wanted":
                sliders = [(i, p) for i, p in s.all_pieces(opponent(color)) if p.kind in {"R", "B", "Q"}]
                chosen = _stable_pick(s, f"{cid}:{color}", sliders)
                if chosen:
                    chosen[0][1].statuses["wanted_by"] = color
                    chosen[0][1].statuses["protected_until_ply"] = s.ply_count + 1
            elif cid == "grudge":
                eligible = [(i, p) for i, p in own if p.kind not in {"K", "P"}]
                chosen = _stable_pick(s, f"{cid}:{color}", eligible)
                if chosen: chosen[0][1].statuses["grudge"] = True
            elif cid == "thief":
                queens = [(i, p) for i, p in own if p.kind == "Q"]
                chosen = _stable_pick(s, f"{cid}:{color}", queens)
                if chosen:
                    p = chosen[0][1]; p.kind = "H"; p.statuses["thief"] = True
            elif cid == "mutation":
                card["mutation_enabled"] = True
            else:
                # Rule-style passives with no one-time board edits are represented by
                # their card ID and consumed by move/turn hooks below.
                card["passive_initialized"] = True
            card["passive_initialized"] = True


def apply_fourth_batch_card(s: Any, cid: str, action: dict[str, Any], owner: str) -> bool:
    from .engine import Piece, WHITE, BLACK, opponent, i_to_sq, sq_to_i, _xy
    if cid not in FOURTH_BATCH_IDS:
        return False
    enemy = opponent(owner)
    if cid == "assassin":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind != "N": raise ValueError("Assassin targets an allied knight")
        p.kind = "AS"; p.statuses["assassin"] = True
    elif cid == "camouflage-color":
        if not any(e.get("kind") == cid for e in s.pending):
            s.pending.append({"kind": cid, "owner": owner, "persistent": True})
    elif cid == "eastern-policy":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind not in {"N", "B"}: raise ValueError("Eastern Policy targets an allied minor piece")
        p.kind = "PR"; p.statuses["prisoner_owner"] = owner
    elif cid == "evasion":
        candidates = [(i, p) for i, p in s.all_pieces(owner) if p.kind != "K" and int(p.statuses.get("evasion_charges", 0)) == 0]
        chosen = _stable_pick(s, f"evasion:{owner}", candidates)
        if not chosen: raise ValueError("Evasion requires an allied non-king piece")
        chosen[0][1].statuses["evasion_charges"] = 1
    elif cid == "fanatical-ritual":
        candidates = [(i, p) for i, p in s.all_pieces(enemy) if p.kind != "K"]
        chosen = _stable_pick(s, f"fanatical-ritual:{owner}", candidates)
        if not chosen: raise ValueError("Fanatical Ritual requires an enemy non-king piece")
        chosen[0][1].kind = "G"; chosen[0][1].statuses["fanatic"] = True
    elif cid == "freeze":
        candidates = [(i, p) for i, p in s.all_pieces(enemy) if p.kind != "K" and int(p.statuses.get("frozen_until_ply", -1)) <= s.ply_count]
        chosen = _stable_pick(s, f"freeze:{owner}:{s.ply_count}", candidates, 3)
        if not chosen: raise ValueError("Freeze requires at least one unfrozen enemy non-king")
        until = s.ply_count + 6
        for _, p in chosen: p.statuses["frozen_until_ply"] = until
    elif cid == "frenzy":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind != "P": raise ValueError("Frenzy targets an allied pawn")
        p.statuses["frenzy_until_turn_count"] = s.turns_taken.get(owner, 0) + 1
    elif cid == "hook":
        q, r = s.piece_at(action.get("queen")), s.piece_at(action.get("rook"))
        if not q or q.color != owner or q.kind != "Q" or not r or r.color != owner or r.kind != "R":
            raise ValueError("Hook needs an allied queen and an allied rook")
        ri = sq_to_i(action["rook"]); qi = sq_to_i(action["queen"])
        s.board[ri] = None
        q.kind = "H"; q.statuses["hooked"] = True
        assert s.board[qi] is q
    elif cid == "lobster":
        square = action.get("target")
        if not square or s.piece_at(square) is not None: raise ValueError("Lobster requires an empty square")
        i = sq_to_i(square)
        s.board[i] = Piece("G", owner, uid=f"lobster-{s.ply_count}-{i}", statuses={"lobster": True})
    elif cid == "parry":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind == "K": raise ValueError("Parry targets an allied non-king")
        p.statuses["evasion_charges"] = max(1, int(p.statuses.get("evasion_charges", 0)))
        p.statuses["parry_armed"] = True
    elif cid == "platform":
        empties = _empty_squares(s)
        chosen = _stable_pick(s, f"platform:{owner}:{s.ply_count}", empties)
        if not chosen: raise ValueError("Platform requires an empty square")
        s.pending.append({"kind": "platform", "owner": owner, "square": chosen[0], "persistent": True})
    elif cid == "siege-ram":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind != "R": raise ValueError("Siege Ram targets an allied rook")
        p.kind = "H"; p.statuses["siege_ram"] = True
    elif cid == "berserker":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind != "R": raise ValueError("Berserker targets an allied rook")
        p.statuses["berserker"] = True
    elif cid == "counterattack":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind != "P": raise ValueError("Counterattack targets an allied pawn")
        p.statuses["counterattack"] = True
    elif cid == "metal":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind not in {"R", "B", "Q"}: raise ValueError("Metal targets an allied ranged piece")
        p.statuses["metalized"] = True
        p.statuses["protected_until_turn_count"] = s.turns_taken.get(owner, 0) + 2
    elif cid == "grappler":
        q, sacrificial = s.piece_at(action.get("queen")), s.piece_at(action.get("sacrifice"))
        if not q or q.color != owner or q.kind != "Q" or not sacrificial or sacrificial.color != owner or sacrificial.kind not in {"N", "B"}:
            raise ValueError("Grappler needs an allied queen and allied minor piece")
        s.board[sq_to_i(action["sacrifice"])] = None
        q.kind = "H"; q.statuses["grappler"] = True
    elif cid == "don-quixote":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind != "R": raise ValueError("Don Quixote targets an allied rook")
        p.kind = "N"; p.statuses["don_quixote"] = True
    elif cid == "standard-bearer":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind != "P": raise ValueError("Standard Bearer targets an allied pawn")
        p.kind = "F"; p.statuses["standard_bearer"] = True
    elif cid == "siren":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind != "Q": raise ValueError("Siren targets an allied queen")
        p.kind = "A"; p.statuses["siren"] = True
    elif cid == "witch-trial":
        p = s.piece_at(action.get("target"))
        if not p or p.color != enemy or p.kind == "K": raise ValueError("Witch Trial targets an enemy non-king")
        p.statuses["witch_trial_owner"] = owner
        p.statuses["witch_trial_until_ply"] = s.ply_count + 2
    elif cid == "paladin":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind != "N": raise ValueError("Paladin targets an allied knight")
        p.kind = "L"; p.statuses["paladin"] = True
    elif cid == "black-magic":
        king = s.locate_kings()[owner]
        if king is None: raise ValueError("Black Magic requires an allied king")
        r, c = _xy(king)
        options = []
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == dc == 0: continue
                rr, cc = r+dr, c+dc
                if 0 <= rr < 8 and 0 <= cc < 8 and s.board[rr*8+cc] is None:
                    options.append(rr*8+cc)
        if not options: raise ValueError("Black Magic has no empty square adjacent to the king")
        i = min(options)
        s.board[i] = Piece("G", owner, uid=f"black-magic-{s.ply_count}-{i}", statuses={"black_magic_monster": True})
    elif cid == "capture-the-flag":
        squares = action.get("squares")
        if not isinstance(squares, list) or len(squares) != 2 or squares[0] == squares[1]:
            raise ValueError("Capture the Flag needs white/black home-rank squares")
        white_flag, black_flag = squares
        if white_flag[1] != "1" or black_flag[1] != "8" or any(s.piece_at(x) is not None for x in squares):
            raise ValueError("Capture flags must be empty squares on the respective home ranks")
        s.pending.append({"kind": cid, "owner": owner, "white_flag": white_flag, "black_flag": black_flag,
                          "invader": None, "invader_since_ply": None})
    elif cid == "hypocrisy":
        squares = action.get("squares")
        if not isinstance(squares, list) or len(squares) != 4 or len(set(squares)) != 4:
            raise ValueError("Hypocrisy needs four distinct squares")
        for square in squares:
            i = sq_to_i(square)
            if s.board[i] is not None: raise ValueError("Hypocrisy pawn spawn squares must be empty")
        for square in squares:
            i = sq_to_i(square)
            s.board[i] = Piece("P", enemy, has_moved=True, uid=f"hypocrisy-{s.ply_count}-{square}",
                               statuses={"hypocrisy_spawn": owner})
    else:
        return False
    return True


def fourth_move_hooks(s: Any, *, mover: str, source: int, destination: int,
                      moved_piece: Any, captured_piece: Any, original_kind: str) -> None:
    """State-dependent rules applied during a normal movement transition."""
    from .engine import card_in_hand, opponent, i_to_sq
    src_row, src_col = divmod(source, 8)
    dst_row, dst_col = divmod(destination, 8)
    captured = captured_piece is not None
    # Backward Knight: a backward capture retains the same turn.
    if original_kind in {"N", "AS"} and captured and card_in_hand(s, mover, "backward-knight") is not None:
        if (mover == "white" and dst_row > src_row) or (mover == "black" and dst_row < src_row):
            moved_piece.statuses["retain_turn_after_move"] = True
    # File Surge: a knight reaching either edge file receives a bonus action.
    if original_kind in {"N", "AS"} and dst_col in {0, 7} and card_in_hand(s, mover, "file-surge") is not None:
        moved_piece.statuses["retain_turn_after_move"] = True
    # Iron Monarch: each king capture earns one more move.
    if original_kind == "K" and captured and card_in_hand(s, mover, "iron-monarch") is not None:
        moved_piece.statuses["retain_turn_after_move"] = True
    # Frenzy allows a marked pawn to keep moving after a capture during its active turn.
    if original_kind == "P" and captured and moved_piece.statuses.get("frenzy_until_turn_count") is not None:
        if s.turns_taken.get(mover, 0) < int(moved_piece.statuses["frenzy_until_turn_count"]):
            moved_piece.statuses["retain_turn_after_move"] = True
    # Berserker rooks retain their turn after any capture.
    if original_kind == "R" and captured and moved_piece.statuses.get("berserker"):
        moved_piece.statuses["retain_turn_after_move"] = True
    # A platform is consumed by the first piece that enters its square.
    for event in list(s.pending):
        if event.get("kind") == "platform" and event.get("square") == i_to_sq(destination):
            moved_piece.statuses["retain_turn_after_move"] = True
            s.pending.remove(event)
    # Infiltration: entering the opponent's home rank with no occupied adjacent
    # square grants a one-opponent-ply stealth window.
    if card_in_hand(s, mover, "infiltration") is not None and dst_row == (0 if mover == "white" else 7):
        near = False
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == dc == 0: continue
                rr, cc = dst_row + dr, dst_col + dc
                if 0 <= rr < 8 and 0 <= cc < 8 and s.board[rr*8+cc] is not None:
                    near = True
        if not near:
            moved_piece.statuses["stealth_until_ply"] = s.ply_count + 2
    # Grudge removes a capturing enemy along with the grudge-bearer.
    if captured_piece is not None and captured_piece.statuses.get("grudge"):
        s.board[destination] = None
        s.pending.append({"kind": "grudge_exchange", "owner": captured_piece.color,
                          "attacker_square": i_to_sq(destination), "captured_at_ply": s.ply_count + 1})
    # Counterattack: when the marked pawn is captured, the attacker is removed too.
    if captured_piece is not None and captured_piece.statuses.get("counterattack"):
        s.board[destination] = None
        s.pending.append({"kind": "counterattack_exchange", "owner": captured_piece.color,
                          "captured_at_ply": s.ply_count + 1})
    # A witch-trial target that takes a piece during the marked interval is burned.
    if moved_piece.statuses.get("witch_trial_owner") in {"white", "black"} and captured:
        moved_piece.statuses["witch_trial_guilty"] = True


def fourth_turn_start(s: Any, color: str) -> None:
    """Resolve turn-count timers and delayed passive effects for batch four."""
    from .engine import Piece, card_in_hand, opponent
    turn_count = s.turns_taken.get(color, 0)
    for i, p in list(s.all_pieces(color)):
        due = p.statuses.get("holdout_due_turn_count")
        if due is not None and turn_count >= int(due):
            p.kind = "Q"
            p.statuses.pop("holdout_due_turn_count", None)
    # A witch-trial target that committed a capture during the marked interval is removed
    # at its next owner turn; the trial status otherwise expires after the deadline.
    for i, p in list(s.all_pieces(color)):
        if p.statuses.get("witch_trial_guilty") and s.ply_count >= int(p.statuses.get("witch_trial_until_ply", 10**9)):
            s.board[i] = None
            continue
        if p.statuses.get("witch_trial_until_ply") is not None and s.ply_count >= int(p.statuses["witch_trial_until_ply"]):
            p.statuses.pop("witch_trial_owner", None); p.statuses.pop("witch_trial_until_ply", None); p.statuses.pop("witch_trial_guilty", None)
        if p.statuses.get("stealth_until_ply") is not None and s.ply_count >= int(p.statuses["stealth_until_ply"]):
            p.statuses.pop("stealth_until_ply", None)
    # When the enemy captures a pawn whose counterattack is still armed, its attacker
    # was already removed in the main movement hook; keep the exchange event for hashing.
    s.pending = [e for e in s.pending if not (
        e.get("kind") in {"grudge_exchange", "counterattack_exchange"} and
        s.ply_count > int(e.get("captured_at_ply", s.ply_count)) + 2)]


def fourth_piece_move_extensions(s: Any, src: int, moves: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Movement modifiers and four new piece geometries: Seed, Assassin, Prisoner, Checker."""
    from .engine import i_to_sq, _idx, _empty_or_enemy, _xy, _can_be_captured, WHITE, BLACK, opponent
    p = s.board[src]
    if p is None or p.color not in {WHITE, BLACK}:
        return moves
    color = p.color
    r, c = _xy(src)
    enemy = opponent(color)
    orth = [(1,0),(-1,0),(0,1),(0,-1)]
    diag = [(1,1),(1,-1),(-1,1),(-1,-1)]
    knight = [(2,1),(2,-1),(-2,1),(-2,-1),(1,2),(1,-2),(-1,2),(-1,-2)]
    # AS moves with knight geometry. It is a distinct transformed type, so other
    # effects may identify it independently.
    if p.kind == "AS":
        for dr, dc in knight:
            dst = _idx(r+dr, c+dc)
            if dst is not None and _empty_or_enemy(s, src, dst, color):
                moves.append({"type":"move", "from":i_to_sq(src), "to":i_to_sq(dst)})
    # Seed: one forward step or a diagonal capture; no double-step or promotion.
    elif p.kind == "S":
        dr = -1 if color == WHITE else 1
        dst = _idx(r+dr, c)
        if dst is not None and s.board[dst] is None:
            moves.append({"type":"move", "from":i_to_sq(src), "to":i_to_sq(dst)})
        for dc in (-1,1):
            dst = _idx(r+dr, c+dc)
            if dst is not None and s.board[dst] is not None and s.board[dst].color == enemy and _can_be_captured(s, s.board[dst]):
                moves.append({"type":"move", "from":i_to_sq(src), "to":i_to_sq(dst)})
    # Prisoner: pawn-like forward motion but cannot double-step or promote.
    elif p.kind == "PR":
        dr = -1 if color == WHITE else 1
        dst = _idx(r+dr, c)
        if dst is not None and s.board[dst] is None:
            moves.append({"type":"move", "from":i_to_sq(src), "to":i_to_sq(dst)})
        for dc in (-1,1):
            dst = _idx(r+dr, c+dc)
            if dst is not None and s.board[dst] is not None and s.board[dst].color == enemy and _can_be_captured(s, s.board[dst]):
                moves.append({"type":"move", "from":i_to_sq(src), "to":i_to_sq(dst)})
    elif p.kind == "D":
        dr = -1 if color == WHITE else 1
        for dc in (-1, 1):
            dst = _idx(r+dr, c+dc)
            if dst is not None and s.board[dst] is None:
                moves.append({"type":"move", "from":i_to_sq(src), "to":i_to_sq(dst)})
            jump = _idx(r+2*dr, c+2*dc)
            if dst is not None and jump is not None and s.board[dst] is not None and s.board[dst].color == enemy and s.board[jump] is None:
                moves.append({"type":"move", "from":i_to_sq(src), "to":i_to_sq(jump), "special":"checker_jump", "capture_square":i_to_sq(dst)})
    # Ghost pawns may move forward through blockers when landing on an empty square.
    if p.kind == "P" and p.statuses.get("ghost_pawn"):
        dr = -1 if color == WHITE else 1
        for distance in range(2, 8):
            dst = _idx(r+dr*distance, c)
            if dst is None: break
            if s.board[dst] is None:
                moves.append({"type":"move", "from":i_to_sq(src), "to":i_to_sq(dst), "special":"ghost_pawn"})
    # Metalized sliders are limited to one square per ray until their protection window ends.
    if p.statuses.get("metalized") and s.turns_taken.get(color, 0) < int(p.statuses.get("protected_until_turn_count", 0)):
        moves[:] = [m for m in moves if m.get("from") != i_to_sq(src) or max(abs(_xy(_square_to_idx(m["to"]))[0]-r), abs(_xy(_square_to_idx(m["to"]))[1]-c)) <= 1]
    return moves


def _square_to_idx(square: str) -> int:
    return (8 - int(square[1])) * 8 + "abcdefgh".index(square[0])


def fourth_after_move(s: Any, mover: str, src: int, dst: int, p: Any, captured: Any, original_kind: str) -> None:
    """Alias kept for call sites that do not need keyword-only arguments."""
    fourth_move_hooks(s, mover=mover, source=src, destination=dst,
                      moved_piece=p, captured_piece=captured, original_kind=original_kind)
