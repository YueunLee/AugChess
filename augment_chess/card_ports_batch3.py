"""Third deterministic extension-card batch for the independent Python engine.

This module only contains IDs with executable state transitions and regression
coverage. It deliberately does not emulate probabilistic source effects as if
those were deterministic.
"""
from __future__ import annotations
from itertools import combinations
from typing import Any

THIRD_BATCH_IDS = frozenset({
    "alekhine-machine-gun", "bina-mate", "canceling", "chameleon-mutation",
    "crown", "death-squad", "democracy", "eagle", "encouragement",
    "exhaustion", "icbm", "knightmate", "last-stand", "log", "macho-chess",
    "othello", "periodic-collapse", "poisoned-pawn", "portal", "portal-gun",
    "promotion-rush", "recycling", "revelation", "spy", "substitution",
    "switcheroo", "reversal", "transcendence", "trojan-horse", "reaper",
    "rook-lift", "moving", "rule-bombs", "resolve", "locust-swarm",
    "underpromotion", "revolving-door", "roller", "high-ground", "nullification",
})


def _coords(sq: int) -> tuple[int, int]:
    return sq // 8, sq % 8


def _idx(r: int, c: int) -> int | None:
    return r * 8 + c if 0 <= r < 8 and 0 <= c < 8 else None


def third_batch_actions(s: Any) -> list[dict[str, Any]]:
    """Generate concrete selectable actions for deterministic cards in this batch."""
    from .engine import COLORS, WHITE, BLACK, opponent, i_to_sq, sq_to_i, card_is_available
    from .engine import _card_value
    out: list[dict[str, Any]] = []
    color = s.turn
    enemy = opponent(color)
    own = list(s.all_pieces(color))
    foe = list(s.all_pieces(enemy))
    for card in s.card_instances(color):
        cid = card.get("id")
        if cid not in THIRD_BATCH_IDS or not card_is_available(s, color, cid):
            continue
        if cid in {"alekhine-machine-gun", "eagle", "othello", "periodic-collapse", "portal",
                   "recycling", "revelation", "macho-chess", "rule-bombs", "high-ground",
                   "transcendence", "roller"}:
            if cid == "alekhine-machine-gun":
                qs = [(i, p) for i, p in own if p.kind == "Q"]
                rs = [(i, p) for i, p in own if p.kind == "R"]
                if any((q[0] // 8 == r1[0] // 8 == r2[0] // 8 or q[0] % 8 == r1[0] % 8 == r2[0] % 8)
                       for q in qs for r1, r2 in combinations(rs, 2)):
                    out.append({"type": "use_card", "card_id": cid})
            elif cid == "eagle":
                if any(p.kind == "N" for _, p in own):
                    out.append({"type": "use_card", "card_id": cid})
            elif cid == "othello":
                if any(p.color == enemy for _, p in foe): out.append({"type": "use_card", "card_id": cid})
            elif cid == "rule-bombs":
                out.append({"type": "use_card", "card_id": cid})
            elif cid == "high-ground":
                out.append({"type": "use_card", "card_id": cid})
            elif cid == "transcendence":
                out.append({"type": "use_card", "card_id": cid})
            else:
                out.append({"type": "use_card", "card_id": cid})
        elif cid == "canceling":
            if any(e.get("kind") == "last_castle" and e.get("color") == enemy and s.ply_count < e.get("expires_at_ply", -1) for e in s.pending):
                out.append({"type": "use_card", "card_id": cid})
        elif cid == "crown":
            for sq in ("d4", "e4", "d5", "e5"):
                if s.piece_at(sq) is None and not any(e.get("kind") == "crown" and e.get("square") == sq for e in s.pending):
                    out.append({"type": "use_card", "card_id": cid, "target": sq})
        elif cid == "death-squad":
            files = {i % 8 for i, p in own if p.kind == "P"}
            out.extend({"type": "use_card", "card_id": cid, "file": "abcdefgh"[f]} for f in sorted(files))
        elif cid == "icbm":
            queens = [i_to_sq(i) for i, p in own if p.kind == "Q"]
            enemy_queens = [i_to_sq(i) for i, p in foe if p.kind == "Q"]
            out.extend({"type": "use_card", "card_id": cid, "target": q, "to": t}
                        for q in queens for t in enemy_queens)
        elif cid == "log":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind == "P")
        elif cid == "poisoned-pawn":
            pawns = [i_to_sq(i) for i, p in own if p.kind == "P"]
            for n in range(1, min(3, len(pawns)) + 1):
                out.extend({"type": "use_card", "card_id": cid, "targets": list(xs)} for xs in combinations(pawns, n))
        elif cid == "portal-gun":
            empties = [i_to_sq(i) for i, p in enumerate(s.board) if p is None]
            out.extend({"type": "use_card", "card_id": cid, "squares": [a, b]}
                       for a, b in combinations(empties, 2))
        elif cid == "promotion-rush":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)}
                        for i, p in own if p.kind not in {"P", "K", "COVER", "X"})
        elif cid == "spy":
            pawns = [i_to_sq(i) for i, p in foe if p.kind == "P"]
            for n in range(1, min(2, len(pawns)) + 1):
                out.extend({"type": "use_card", "card_id": cid, "targets": list(xs)} for xs in combinations(pawns, n))
        elif cid == "chameleon-mutation":
            valid = [i_to_sq(i) for i, p in own if p.kind != "K" and p.extra.get("captured_kinds")]
            for n in range(1, min(3, len(valid)) + 1):
                out.extend({"type": "use_card", "card_id": cid, "targets": list(xs)} for xs in combinations(valid, n))
        elif cid == "substitution":
            for i, p in own:
                if p.kind == "K": continue
                for j, q in foe:
                    if q.kind == p.kind and q.kind != "K":
                        out.append({"type": "use_card", "card_id": cid, "target": i_to_sq(i), "enemy_target": i_to_sq(j)})
        elif cid == "switcheroo":
            kings = [i_to_sq(i) for i, p in own if p.kind == "K"]
            pawns = [i_to_sq(i) for i, p in own if p.kind == "P"]
            out.extend({"type": "use_card", "card_id": cid, "king": k, "target": p} for k in kings for p in pawns)
        elif cid == "reversal":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind in {"N", "B"})
        elif cid == "trojan-horse":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind == "N")
        elif cid == "reaper":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind == "Q")
        elif cid == "capture-the-flag":
            # The source effect chooses flags randomly. This local action explicitly
            # supplies one white-home and one black-home square as the realized result.
            white = [f"{f}1" for f in "abcdefgh" if s.piece_at(f"{f}1") is None]
            black = [f"{f}8" for f in "abcdefgh" if s.piece_at(f"{f}8") is None]
            out.extend({"type": "use_card", "card_id": cid, "squares": [w, b]} for w in white for b in black)
        elif cid == "nullification":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind != "K")
        elif cid == "stealth":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind == "B")
        elif cid == "underpromotion":
            if any(p.kind == "P" for _, p in own): out.append({"type": "use_card", "card_id": cid})
        elif cid == "revolving-door":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in own if p.kind == "R")
        elif cid == "rook-lift":
            continue  # Passive effect; not a selectable action.
        elif cid in {"bina-mate", "democracy", "encouragement", "exhaustion", "knightmate", "last-stand", "moving", "resolve", "locust-swarm"}:
            continue  # Passive effects are handled by movement/turn hooks.
    return out


def apply_third_batch_card(s: Any, cid: str, action: dict[str, Any], owner: str) -> bool:
    """Apply a third-batch card to a cloned engine state."""
    from .engine import Piece, WHITE, BLACK, COLORS, opponent, sq_to_i, i_to_sq, _xy, _idx
    enemy = opponent(owner)
    if cid not in THIRD_BATCH_IDS:
        return False
    if cid == "canceling":
        event = next((e for e in s.pending if e.get("kind") == "last_castle" and e.get("color") == enemy
                      and s.ply_count < int(e.get("expires_at_ply", -1))), None)
        if event is None: raise ValueError("Canceling requires the opponent's immediately preceding castle")
        k_to, r_to = event["king_to"], event["rook_to"]
        king, rook = s.piece_at(k_to), s.piece_at(r_to)
        if king is None or king.kind != "K" or king.color != enemy or rook is None or rook.kind != "R" or rook.color != enemy:
            raise ValueError("Castled king/rook are no longer at their original destinations")
        s.board[sq_to_i(k_to)] = None; s.board[sq_to_i(r_to)] = None
        s.board[sq_to_i(event["king_from"])] = king
        s.board[sq_to_i(event["rook_from"])] = rook
        king.has_moved = rook.has_moved = False
        s.pending.remove(event)
    elif cid == "chameleon-mutation":
        targets = action.get("targets")
        if not isinstance(targets, list) or not 1 <= len(targets) <= 3 or len(set(targets)) != len(targets):
            raise ValueError("Chameleon Mutation selects one to three distinct allied pieces")
        pieces=[]
        for square in targets:
            p=s.piece_at(square)
            if not p or p.color != owner or p.kind == "K" or not p.extra.get("captured_kinds"):
                raise ValueError("Every Chameleon Mutation target must be an allied non-king with a capture history")
            pieces.append(p)
        for p in pieces:
            new_kind=p.extra["captured_kinds"][-1]
            if new_kind == "K": raise ValueError("A copied king is not supported by this card port")
            p.kind=new_kind
            p.has_moved=True
    elif cid == "alekhine-machine-gun":
        qrs = [(i, p) for i, p in s.all_pieces(owner) if p.kind == "Q"]
        rooks = [(i, p) for i, p in s.all_pieces(owner) if p.kind == "R"]
        trio = None
        for q in qrs:
            for r1, p1 in rooks:
                for r2, p2 in rooks:
                    if r1 >= r2: continue
                    rowcol = [q[0], r1, r2]
                    if len({x // 8 for x in rowcol}) == 1 or len({x % 8 for x in rowcol}) == 1:
                        trio = (q[1], p1, p2); break
                if trio: break
            if trio: break
        if not trio: raise ValueError("Alekhine Machine Gun requires a queen and two aligned rooks")
        for p in trio: p.statuses["protected"] = True
    elif cid == "crown":
        square = action.get("target")
        if square not in {"d4", "e4", "d5", "e5"} or s.piece_at(square) is not None:
            raise ValueError("Crown requires an empty central square")
        if any(e.get("kind") == "crown" for e in s.pending): raise ValueError("Only one crown objective can be active")
        s.pending.append({"kind": "crown", "owner": owner, "square": square, "holder": None, "hold_turns": 0})
    elif cid == "death-squad":
        file_ = action.get("file")
        if file_ not in "abcdefgh": raise ValueError("Death Squad requires a file a-h")
        targets = [(i, p) for i, p in s.all_pieces(owner) if p.kind == "P" and i % 8 == "abcdefgh".index(file_)]
        if not targets: raise ValueError("Death Squad selected file has no allied pawn")
        for _, p in targets: p.kind = "G"; p.has_moved = True
    elif cid == "eagle":
        knights = [(i, p) for i, p in s.all_pieces(owner) if p.kind == "N"]
        empty = [i for i, p in enumerate(s.board) if p is None]
        if len(empty) < len(knights): raise ValueError("Eagle requires one additional empty square per knight")
        for i, p in knights:
            p.kind = "F"; p.has_moved = True
            if not empty: raise ValueError("Eagle has insufficient spawn squares")
            dest = min(empty, key=lambda j: (max(abs(_xy(i)[0]-_xy(j)[0]), abs(_xy(i)[1]-_xy(j)[1])), j))
            empty.remove(dest)
            s.board[dest] = Piece("F", owner, has_moved=False, uid=f"eagle-{s.ply_count}-{dest}")
    elif cid == "icbm":
        source, target = action.get("target"), action.get("to")
        a = s.piece_at(source) if source else None
        b = s.piece_at(target) if target else None
        if not a or a.kind != "Q" or a.color != owner or not b or b.kind != "Q" or b.color != enemy:
            raise ValueError("ICBM requires an allied queen and an enemy queen")
        a.uid = a.uid or f"icbm-source-{s.ply_count}"
        b.uid = b.uid or f"icbm-target-{s.ply_count}"
        s.pending.append({"kind": "icbm", "owner": owner, "source_uid": a.uid,
                          "target_uid": b.uid, "target_square": target,
                          "due_owner_turn_count": s.turns_taken.get(owner, 0) + 1})
    elif cid == "log":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.kind != "P" or p.color != owner: raise ValueError("Log targets an allied pawn")
        s.board[i] = Piece("COVER", None, has_moved=True, uid=f"log-{s.ply_count}-{i}")
    elif cid == "othello":
        s.pending.append({"kind": "othello", "owner": owner, "expires_after_owner_turn": s.turns_taken.get(owner, 0) + 1})
    elif cid == "periodic-collapse":
        if not any(e.get("kind") == cid and e.get("owner") == owner for e in s.pending):
            s.pending.append({"kind": cid, "owner": owner, "persistent": True})
    elif cid == "poisoned-pawn":
        targets = action.get("targets")
        if not isinstance(targets, list) or not 1 <= len(targets) <= 3 or len(set(targets)) != len(targets):
            raise ValueError("Poisoned Pawn selects one to three distinct pawns")
        for sq in targets:
            p = s.piece_at(sq)
            if not p or p.kind != "P" or p.color != owner: raise ValueError("Poisoned Pawn targets allied pawns")
        for sq in targets: s.piece_at(sq).statuses["poisoned_pawn_owner"] = owner
    elif cid == "portal":
        if any(e.get("kind") == "portal" for e in s.pending): raise ValueError("Portal already exists")
        s.pending.append({"kind": "portal", "owner": owner, "squares": ["c3", "f6"], "persistent": True})
    elif cid == "portal-gun":
        squares = action.get("squares")
        if not isinstance(squares, list) or len(squares) != 2 or squares[0] == squares[1]: raise ValueError("Portal Gun needs two different squares")
        if any(s.piece_at(x) is not None for x in squares): raise ValueError("Portal endpoints must be empty")
        s.pending = [e for e in s.pending if e.get("kind") != "portal"]
        s.pending.append({"kind": "portal", "owner": owner, "squares": list(squares), "persistent": True})
    elif cid == "promotion-rush":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind in {"P", "K", "COVER", "X"}: raise ValueError("Promotion Rush targets an allied non-pawn, non-king piece")
        p.statuses["promotion_rush_until_turn_count"] = s.turns_taken.get(owner, 0) + 1
    elif cid == "recycling":
        card = s.card_instances(owner, cid)[0]
        card.setdefault("captured_piece_kinds", [])
        s.pending.append({"kind": "recycling", "owner": owner, "persistent": True})
    elif cid == "revelation":
        if not any(e.get("kind") == cid for e in s.pending):
            s.pending.append({"kind": cid, "owner": owner, "due_ply": s.ply_count + 120})
    elif cid == "spy":
        targets = action.get("targets")
        if not isinstance(targets, list) or not 1 <= len(targets) <= 2 or len(set(targets)) != len(targets):
            raise ValueError("Spy selects one or two distinct enemy pawns")
        for sq in targets:
            p = s.piece_at(sq)
            if not p or p.kind != "P" or p.color != enemy: raise ValueError("Spy targets enemy pawns")
        for sq in targets: s.piece_at(sq).statuses["spy_owner"] = owner
    elif cid == "substitution":
        a, b = s.piece_at(action.get("target")), s.piece_at(action.get("enemy_target"))
        if not a or not b or a.color != owner or b.color != enemy or a.kind == "K" or b.kind != a.kind or b.kind == "K":
            raise ValueError("Substitution swaps same-type non-king pieces across sides")
        i, j = sq_to_i(action["target"]), sq_to_i(action["enemy_target"])
        s.board[i], s.board[j] = b, a
        a.has_moved = b.has_moved = True
    elif cid == "switcheroo":
        king, pawn = s.piece_at(action.get("king")), s.piece_at(action.get("target"))
        if not king or king.kind != "K" or king.color != owner or not pawn or pawn.kind != "P" or pawn.color != owner:
            raise ValueError("Switcheroo requires an allied king and pawn")
        i, j = sq_to_i(action["king"]), sq_to_i(action["target"])
        s.board[i], s.board[j] = pawn, king
        king.has_moved = pawn.has_moved = True
        s.pending.append({"kind": "switcheroo_turn_consumed", "owner": owner})
    elif cid == "reversal":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind not in {"N", "B"}: raise ValueError("Reversal sacrifices an allied minor piece")
        s.board[i] = None
        s.pending.append({"kind": cid, "owner": owner, "expires_at_ply": s.ply_count + 1})
    elif cid == "transcendence":
        s.pending.append({"kind": cid, "owner": owner, "persistent": True})
    elif cid == "trojan-horse":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind != "N": raise ValueError("Trojan Horse targets an allied knight")
        p.statuses["trojan_horse"] = True
    elif cid == "reaper":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind != "Q": raise ValueError("Reaper targets an allied queen")
        p.kind = "W"; p.statuses["reaper_owner"] = owner; p.statuses["reaper_adjacent_losses"] = 0
    elif cid == "macho-chess":
        s.pending.append({"kind": cid, "owner": owner, "persistent": True})
    elif cid == "rook-lift":
        # Passive: effect is evaluated after a quiet rook move to a corner square.
        return False
    elif cid == "moving":
        # Passive: tracking is updated after every movement; the fifth consecutive
        # move gives one capture shield to the repeatedly moved piece.
        return False
    elif cid == "rule-bombs":
        # Three fixed central candidate squares are stored as bombs; each has a
        # cross-shaped blast when entered. This is deterministic for search.
        s.pending.append({"kind": cid, "owner": owner, "squares": ["c4", "d4", "e4"], "persistent": True})
    elif cid == "capture-the-flag":
        squares = action.get("squares")
        if not isinstance(squares, list) or len(squares) != 2 or squares[0] == squares[1]: raise ValueError("Capture the Flag needs two distinct home-rank squares")
        if squares[0][1] != "1" or squares[1][1] != "8": raise ValueError("Capture the Flag needs white home and black home squares")
        if any(s.piece_at(x) is not None for x in squares): raise ValueError("Capture flags must be on empty home-rank squares")
        s.pending.append({"kind": cid, "owner": owner, "white_flag": squares[0], "black_flag": squares[1],
                          "invader": None, "invader_since_ply": None})
    elif cid == "high-ground":
        s.pending.append({"kind": cid, "owner": owner, "squares": [f"{f}{r}" for r in (4, 5) for f in "cdef"], "persistent": True})
    elif cid == "nullification":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind == "K": raise ValueError("Nullification targets an allied non-king")
        p.statuses["nullification_charges"] = int(p.statuses.get("nullification_charges", 0)) + 1
    elif cid == "underpromotion":
        s.pending.append({"kind": cid, "owner": owner, "persistent": True})
    elif cid == "revolving-door":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind != "R": raise ValueError("Revolving Door targets an allied rook")
        p.statuses["revolving_door"] = True
    elif cid == "roller":
        s.pending.append({"kind": cid, "owner": owner, "expires_at_ply": s.ply_count + 1})
    elif cid in {"bina-mate", "democracy", "encouragement", "exhaustion", "knightmate", "last-stand", "resolve", "locust-swarm"}:
        return False
    else:
        return False
    return True
