"""Fifth batch of locally tested ports for the supplied Augment Chess catalog.

The module keeps card IDs explicit and uses deterministic resolutions where the
source rule calls for randomness. Deterministic selection is a search-friendly
approximation; it is not a claim of exact browser RNG parity.
"""
from __future__ import annotations
from hashlib import blake2b
from itertools import combinations
from typing import Any

FIFTH_BATCH_IDS = frozenset({
    "acceleration", "baby-bear", "big-rook", "black-box", "calling-card",
    "chess-344200", "chess-960", "chimera", "clone", "constitutional-monarchy",
    "desperado", "diagonal-chess", "dice", "dragon", "dutch", "feudal-contract",
    "football", "hallucination", "idol", "injury", "jester", "knightmaster",
    "local-conscription", "london-system", "mad-horse", "merchant-guild", "missionary",
    "mistake", "mistake-card", "monster", "necromancy", "ordination", "otherworld",
    "palace", "panic", "pegasus", "premove", "prophecy", "quantum-mechanics",
    "queens-gambit",
})


def _pick(state: Any, key: str, items: list[Any], count: int = 1) -> list[Any]:
    """Stable deterministic sample without importing a non-reproducible RNG."""
    if not items or count <= 0:
        return []
    start = int.from_bytes(blake2b((state.state_hash() + ":" + key).encode(), digest_size=8).digest(), "big") % len(items)
    return (items[start:] + items[:start])[:min(count, len(items))]


def _empties(s: Any) -> list[str]:
    from .engine import i_to_sq
    return [i_to_sq(i) for i, p in enumerate(s.board) if p is None]


def _pieces_of_kind(s: Any, side: str, kinds: set[str]) -> list[str]:
    from .engine import i_to_sq
    return [i_to_sq(i) for i, p in s.all_pieces(side) if p.kind in kinds]


def fifth_batch_actions(s: Any) -> list[dict[str, Any]]:
    from .engine import card_is_available, opponent, i_to_sq
    from .cards import CARD_META
    side, enemy = s.turn, opponent(s.turn)
    out: list[dict[str, Any]] = []
    for card in s.card_instances(side):
        cid = card.get("id")
        if cid not in FIFTH_BATCH_IDS or not card_is_available(s, side, cid):
            continue
        if CARD_META.get(cid, {}).get("activation") == "PASSIVE":
            continue
        if cid in {"acceleration", "black-box", "chess-344200", "chess-960", "diagonal-chess",
                   "dice", "football", "hallucination", "mistake", "mistake-card",
                   "monster", "otherworld", "palace", "prophecy", "quantum-mechanics"}:
            out.append({"type": "use_card", "card_id": cid})
        elif cid == "baby-bear":
            out.extend({"type": "use_card", "card_id": cid, "target": sq} for sq in _pieces_of_kind(s, side, {"Q"}))
        elif cid == "chimera":
            out.extend({"type": "use_card", "card_id": cid, "target": sq} for sq in _pieces_of_kind(s, side, {"Q", "R", "B"}))
        elif cid in {"constitutional-monarchy", "jester", "local-conscription"}:
            out.extend({"type": "use_card", "card_id": cid, "target": sq} for sq in _pieces_of_kind(s, side, {"Q"}))
        elif cid == "desperado":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces(side) if p.kind != "K")
        elif cid == "dragon":
            out.extend({"type": "use_card", "card_id": cid, "target": sq} for sq in _pieces_of_kind(s, side, {"R"}))
        elif cid == "feudal-contract":
            pawns = _pieces_of_kind(s, side, {"P"})
            guardians = [i_to_sq(i) for i, p in s.all_pieces(side) if p.kind not in {"P", "K"}]
            out.extend({"type": "use_card", "card_id": cid, "target": pawn, "protect": guardian}
                       for pawn in pawns for guardian in guardians if pawn != guardian)
        elif cid == "idol":
            out.extend({"type": "use_card", "card_id": cid, "target": sq} for sq in _pieces_of_kind(s, side, {"Q"}))
        elif cid == "knightmaster":
            out.extend({"type": "use_card", "card_id": cid, "target": sq} for sq in _pieces_of_kind(s, side, {"N"}))
        elif cid in {"missionary", "ordination"}:
            out.extend({"type": "use_card", "card_id": cid, "target": sq} for sq in _pieces_of_kind(s, side, {"B"}))
        elif cid == "necromancy":
            out.extend({"type": "use_card", "card_id": cid, "target": sq} for sq in _pieces_of_kind(s, side, {"P"}))
        elif cid == "panic":
            enemies = [(i, p) for i, p in s.all_pieces(enemy) if p.kind != "K"]
            for (i, _), (j, _) in list(combinations(enemies, 2))[:36]:
                out.append({"type": "use_card", "card_id": cid, "targets": [i_to_sq(i), i_to_sq(j)]})
        elif cid == "pegasus":
            out.extend({"type": "use_card", "card_id": cid, "target": sq} for sq in _pieces_of_kind(s, side, {"R"}))
        elif cid == "premove":
            candidates = [i_to_sq(i) for i, p in s.all_pieces(side) if p.kind != "K"]
            # A selected piece is queued to make a best available quiet move after
            # the opponent's next action; cap combinations to keep search branching finite.
            for size in range(1, min(3, len(candidates)) + 1):
                out.extend({"type": "use_card", "card_id": cid, "targets": list(xs)}
                           for xs in list(combinations(candidates, size))[:12])
    return out


def _layout_home_rank(s: Any, side: str, layout: list[str], label: str) -> None:
    from .engine import WHITE, i_to_sq
    row = 7 if side == WHITE else 0
    squares = [row * 8 + c for c in range(8)]
    pieces = [s.board[i] for i in squares]
    # Only rewrite positions when a full playable home-rank arrangement exists.
    if not all(p is not None and p.color == side and p.kind != "P" for p in pieces):
        return
    for c, kind in enumerate(layout):
        p = pieces[c]
        p.kind = kind
        p.has_moved = False
        p.statuses["opening_layout"] = label
    for c, p in enumerate(pieces):
        s.board[squares[c]] = p


def _chess960_layout(s: Any, side: str) -> list[str]:
    # Select a valid Chess960 lineup by mapping state hash to an integer in [0, 959].
    n = int(s.state_hash()[:8], 16) % 960
    board: list[str | None] = [None] * 8
    board[(n % 4) * 2 + 1] = "B"; n //= 4
    board[(n % 4) * 2] = "B"; n //= 4
    free = [i for i, x in enumerate(board) if x is None]
    board[free[n % 6]] = "Q"; n //= 6
    free = [i for i, x in enumerate(board) if x is None]
    knight_pairs = list(combinations(range(5), 2))
    a, b = knight_pairs[n % 10]
    board[free[a]] = "N"; board[free[b]] = "N"
    free = [i for i, x in enumerate(board) if x is None]
    for i, kind in zip(free, ("R", "K", "R")): board[i] = kind
    return [str(x) for x in board]


def initialize_fifth_passives(s: Any) -> None:
    from .engine import COLORS, WHITE, BLACK, Piece, opponent, i_to_sq, sq_to_i
    for owner in COLORS:
        for card in s.card_instances(owner):
            cid = card.get("id")
            if cid not in FIFTH_BATCH_IDS or card.get("passive_initialized"):
                continue
            if cid == "big-rook":
                # Model the 2x2 HP-2 unit as one board occupant with explicit size metadata.
                preferred = ["d4", "e4", "d5", "e5", "c4", "f4", "c5", "f5"]
                square = next((q for q in preferred if s.piece_at(q) is None), None)
                if square:
                    s.put(square, Piece("BR", owner, uid=f"big-rook-{owner}-{s.ply_count}",
                                        statuses={"big_rook_hp": 2, "big_rook_size": [2, 2]}))
            elif cid == "calling-card":
                enemies = [(i, p) for i, p in s.all_pieces(opponent(owner)) if p.kind not in {"P", "K"}]
                chosen = _pick(s, f"calling-card:{owner}", enemies)
                if chosen:
                    chosen[0][1].statuses["calling_card_owner"] = owner
            elif cid == "clone":
                # Clone only passive effects already represented by this Python port.
                own_ids = {x.get("id") for x in s.card_instances(owner)}
                cloned = []
                for enemy_card in s.card_instances(opponent(owner)):
                    eid = enemy_card.get("id")
                    try:
                        from .cards import CARD_META
                        passive = CARD_META.get(eid, {}).get("activation") == "PASSIVE"
                        supported = bool(CARD_META.get(eid, {}).get("implemented"))
                    except Exception:
                        passive = supported = False
                    if passive and supported and eid not in own_ids:
                        cloned.append({**enemy_card, "clone_copy": True, "passive_initialized": True})
                s.cards[owner].extend(cloned)
            elif cid == "dutch":
                # This port's Windmill unit combines short queen rays with king steps.
                for _, p in s.all_pieces(owner):
                    if p.kind in {"R", "N", "B"}:
                        p.kind = "WH"; p.statuses["dutch_windmill"] = True
            elif cid == "injury":
                s.pending.append({"kind": "injury", "owner": owner, "target_color": opponent(owner), "persistent": True})
            elif cid == "london-system":
                # Apply the canonical d4/c3/Bf4/Nf3 setup only where target squares are free.
                setup = (("d2", "d4", "P"), ("c2", "c3", "P"), ("c1", "f4", "B"), ("g1", "f3", "N"))
                if owner == BLACK:
                    setup = tuple((src[0] + str(9-int(src[1])), dst[0] + str(9-int(dst[1])), kind)
                                  for src, dst, kind in setup)
                for src, dst, kind in setup:
                    p = s.piece_at(src)
                    if p and p.color == owner and p.kind == kind and s.piece_at(dst) is None:
                        s.put(src, None); s.put(dst, p); p.has_moved = True
                card["passive_initialized"] = True
            elif cid == "mad-horse":
                s.pending.append({"kind": "mad-horse", "owner": owner, "persistent": True})
            elif cid == "merchant-guild":
                king = s.locate_kings()[owner]
                if king is not None:
                    p = s.board[king]; p.kind = "M"; p.statuses["merchant_guild"] = True; p.statuses["merchant_gold"] = 0
            elif cid == "otherworld":
                pawns = [(i, p) for i, p in s.all_pieces(owner) if p.kind == "P"]
                chosen = _pick(s, f"otherworld:{owner}", pawns)
                if chosen:
                    idx, pawn = chosen[0]
                    s.board[idx] = None
                    s.pending.append({"kind": "otherworld", "owner": owner, "square": i_to_sq(idx),
                                      "due_ply": s.ply_count + 14, "persistent": True})
            elif cid == "queens-gambit":
                queens = [(i, p) for i, p in s.all_pieces(owner) if p.kind == "Q"]
                chosen = _pick(s, f"queens-gambit:{owner}", queens)
                if chosen:
                    qidx, _ = chosen[0]
                    qfile = qidx % 8
                    random_file = int(_pick(s, f"queens-gambit-file:{owner}", list(range(8)))[0])
                    for i, p in s.all_pieces(owner):
                        if p.kind == "P" and i % 8 in {qfile, random_file}:
                            p.statuses["queens_gambit_protected"] = True
                    chosen[0][1].statuses["gambited_queen"] = True
            card["passive_initialized"] = True


def apply_fifth_batch_card(s: Any, cid: str, action: dict[str, Any], owner: str) -> bool:
    from .engine import Piece, WHITE, BLACK, opponent, sq_to_i, i_to_sq
    if cid not in FIFTH_BATCH_IDS:
        return False
    enemy = opponent(owner)
    if cid == "acceleration":
        s.pending.append({"kind": "acceleration", "owner": owner,
                          "activate_after_ply": s.ply_count + 2, "move_counts": {WHITE: 0, BLACK: 0}, "persistent": True})
    elif cid == "baby-bear":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind != "Q": raise ValueError("Baby Bear sacrifices an allied queen")
        square = action["target"]
        s.put(square, Piece("BB", owner, has_moved=True, uid=f"baby-bear-{s.ply_count}-{square}",
                            statuses={"baby_bear_due_turn": s.turns_taken.get(owner, 0) + 7}))
    elif cid == "black-box":
        from .engine import generate_actions, _apply_card
        candidates = [a for a in generate_actions(s, validate_cards=False)
                      if a.get("type") == "use_card" and a.get("card_id") not in {"black-box", "qxe1"}]
        supported = []
        for candidate in candidates:
            try:
                from .cards import CARD_META
                if CARD_META.get(candidate.get("card_id"), {}).get("implemented"):
                    supported.append(candidate)
            except Exception:
                pass
        chosen = _pick(s, "black-box", supported)
        if not chosen: raise ValueError("Black Box needs another currently playable implemented card")
        _apply_card(s, chosen[0])
    elif cid in {"chess-344200", "chess-960", "diagonal-chess"}:
        for side in (WHITE, BLACK):
            if cid == "chess-960":
                layout = _chess960_layout(s, side)
            elif cid == "diagonal-chess":
                layout = ["B", "N", "R", "Q", "K", "R", "N", "B"]
            else:
                layout = _pick(s, f"chess344200:{side}", ["R", "N", "B", "Q", "K", "B", "N", "R"], 8)
            _layout_home_rank(s, side, layout, cid)
        s.castling = ""
    elif cid == "chimera":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind not in {"Q", "R", "B"}: raise ValueError("Chimera targets an allied major piece")
        p.statuses["chimera"] = True
    elif cid == "constitutional-monarchy":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind != "Q": raise ValueError("Constitutional Monarchy targets a queen")
        p.kind = "M"; p.statuses["constitutional_monarch"] = True
    elif cid == "desperado":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind == "K": raise ValueError("Desperado targets an allied non-king")
        p.statuses["desperado_moves_left"] = 2
    elif cid == "dice":
        kinds = sorted({p.kind for _, p in s.all_pieces(enemy) if p.kind not in {"K", "P"}})
        chosen = _pick(s, "dice-seal", kinds)
        if not chosen: raise ValueError("Dice requires an opposing non-pawn piece type")
        s.pending.append({"kind": "dice-seal", "owner": owner, "target_color": enemy,
                          "piece_kind": chosen[0], "expires_at_turn_count": s.turns_taken.get(enemy, 0) + 2})
    elif cid == "dragon":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind != "R": raise ValueError("Dragon targets an allied rook")
        p.kind = "DR"; p.has_moved = True
    elif cid == "feudal-contract":
        pawn, guardian = s.piece_at(action.get("target")), s.piece_at(action.get("protect"))
        if not pawn or pawn.color != owner or pawn.kind != "P" or not guardian or guardian.color != owner or guardian.kind in {"P", "K"}:
            raise ValueError("Feudal Contract needs an allied pawn and a non-pawn/non-king guardian")
        pawn.statuses["feudal_guardian_uid"] = guardian.uid
    elif cid == "football":
        empties = [sq for sq in _empties(s) if sq in {"d4", "e4", "d5", "e5", "c4", "f4", "c5", "f5"}]
        chosen = _pick(s, "football", empties)
        if not chosen: raise ValueError("Football requires an empty central square")
        sq = chosen[0]
        s.put(sq, Piece("COVER", None, uid=f"football-{s.ply_count}-{sq}", statuses={"football": True}))
    elif cid == "hallucination":
        for _, p in s.all_pieces(owner): p.statuses["hallucinated_as_queen_until_ply"] = s.ply_count + 5
        s.pending.append({"kind": cid, "owner": owner, "expires_at_ply": s.ply_count + 5})
    elif cid == "idol":
        p = s.piece_at(action.get("target"))
        if not p or p.color != owner or p.kind != "Q": raise ValueError("Idol targets an allied queen")
        p.kind = "IDOL"; p.statuses["idol"] = True
    elif cid in {"jester", "knightmaster", "local-conscription", "missionary", "ordination", "pegasus"}:
        p = s.piece_at(action.get("target"))
        allowed = {"jester": ("Q", "JESTER"), "knightmaster": ("N", "NM"),
                   "local-conscription": ("Q", "LC"), "missionary": ("B", "MIS"),
                   "ordination": ("B", "CD"), "pegasus": ("R", "PEG")}
        src, dst = allowed[cid]
        if not p or p.color != owner or p.kind != src: raise ValueError(f"{cid} targets an allied {src}")
        if cid == "missionary":
            square = action["target"]
            empties = [sq for sq in _empties(s) if max(abs(ord(sq[0])-ord(square[0])), abs(int(sq[1])-int(square[1]))) == 1]
            p.kind = "MIS"; p.statuses["missionary"] = True
            for sq in _pick(s, "missionary-deploy:" + square, empties, 1):
                s.put(sq, Piece("MIS", owner, has_moved=True, uid=f"missionary-{s.ply_count}-{sq}"))
        else:
            p.kind = dst; p.statuses[cid.replace("-", "_")] = True
    elif cid == "mistake":
        s.pending.append({"kind": "mistake", "owner": owner, "remaining_captures": 10, "persistent": True})
    elif cid == "mistake-card":
        s.pending.append({"kind": "mistake-card", "owner": owner, "target_color": enemy,
                          "remaining_captures": 1, "persistent": True})
    elif cid == "monster":
        empties = [sq for sq in _empties(s) if sq in {"d4", "e4", "d5", "e5", "c4", "f4", "c5", "f5"}]
        chosen = _pick(s, "monster", empties)
        if not chosen: raise ValueError("Monster needs a central empty square")
        sq = chosen[0]
        s.put(sq, Piece("COVER", None, uid=f"monster-{s.ply_count}-{sq}", statuses={"monster": True}))
        s.pending.append({"kind": "monster", "square": sq, "last_move_ply": s.ply_count, "persistent": True})
    elif cid == "necromancy":
        p = s.piece_at(action.get("target"))
        card = next((c for c in s.card_instances(owner, cid)), None)
        graveyard = (card or {}).get("graveyard", [])
        if not p or p.color != owner or p.kind != "P": raise ValueError("Necromancy targets an allied pawn")
        if not graveyard: raise ValueError("Necromancy requires a captured allied piece in its graveyard")
        kind = graveyard.pop(0)
        p.kind = kind if kind not in {"K", "COVER"} else "N"
        p.statuses["resurrected_until_ply"] = s.ply_count + 8
        p.statuses["resurrected_original_kind"] = "P"
    elif cid == "palace":
        king = s.locate_kings()[enemy]
        if king is None: raise ValueError("Palace requires an opposing king")
        r, c = divmod(king, 8)
        squares = [i_to_sq(rr * 8 + cc) for rr in range(max(0, r-1), min(7, r+1)+1)
                   for cc in range(max(0, c-1), min(7, c+1)+1)]
        s.pending.append({"kind": "palace", "owner": owner, "target_color": enemy, "squares": squares,
                          "expires_at_ply": s.ply_count + 8})
    elif cid == "panic":
        targets = action.get("targets")
        if not isinstance(targets, list) or len(targets) != 2 or len(set(targets)) != 2:
            raise ValueError("Panic requires two distinct opposing pieces")
        pieces = [s.piece_at(sq) for sq in targets]
        if any(not p or p.color != enemy or p.kind == "K" for p in pieces):
            raise ValueError("Panic targets two opposing non-kings")
        empties = _empties(s)
        destinations = _pick(s, "panic:" + ":".join(targets), empties, 2)
        if len(destinations) != 2: raise ValueError("Panic requires two empty destinations")
        saved = list(zip(pieces, destinations))
        for sq in targets: s.put(sq, None)
        for p, sq in saved:
            p.statuses["panic_until_ply"] = s.ply_count + 2
            s.put(sq, p)
    elif cid == "premove":
        targets = action.get("targets")
        if not isinstance(targets, list) or not 1 <= len(targets) <= 3 or len(set(targets)) != len(targets):
            raise ValueError("Premove selects one to three distinct allied pieces")
        for sq in targets:
            p = s.piece_at(sq)
            if not p or p.color != owner or p.kind == "K": raise ValueError("Premove targets allied non-king pieces")
            p.statuses["premove_armed_until_ply"] = s.ply_count + 2
        s.pending.append({"kind": "premove", "owner": owner, "uids": [s.piece_at(sq).uid for sq in targets],
                          "due_ply": s.ply_count + 1, "persistent": True})
    elif cid == "prophecy":
        s.pending.append({"kind": "prophecy", "owner": owner, "due_ply": s.ply_count + 3,
                          "expires_at_ply": s.ply_count + 3, "persistent": True})
    elif cid == "quantum-mechanics":
        s.pending.append({"kind": "quantum-mechanics", "owner": owner, "expires_at_ply": s.ply_count + 3,
                          "persistent": True})
    else:
        return False
    return True


def fifth_piece_move_extensions(s: Any, src: int, moves: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from .engine import _append_slide, _idx, _xy, i_to_sq, opponent
    p = s.board[src]
    if p is None or p.color is None:
        return moves
    r, c = _xy(src)
    out = list(moves)
    orth = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    diag = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
    knight = [(2, 1), (2, -1), (-2, 1), (-2, -1), (1, 2), (1, -2), (-1, 2), (-1, -2)]
    def add_step(directions):
        for dr, dc in directions:
            j = _idx(r + dr, c + dc)
            if j is not None and (s.board[j] is None or (s.board[j].color == opponent(p.color))):
                out.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(j)})
    if p.kind in {"DR", "PEG", "LC"}:
        _append_slide(s, src, p.color, orth, out)
        for dr, dc in knight:
            j = _idx(r+dr, c+dc)
            if j is not None and (s.board[j] is None or s.board[j].color == opponent(p.color)):
                out.append({"type": "move", "from": i_to_sq(src), "to": i_to_sq(j)})
    elif p.kind in {"IDOL", "JESTER"}:
        _append_slide(s, src, p.color, orth + diag, out)
    elif p.kind == "NM":
        add_step(orth + diag + knight)
    elif p.kind == "MIS":
        add_step(diag)
    elif p.kind == "CD":
        add_step(diag + orth)
    elif p.kind in {"BB", "BEAR"}:
        add_step(orth + diag + knight)
    elif p.kind == "BR":
        _append_slide(s, src, p.color, orth, out)
        add_step(diag)
    elif p.kind == "WH":
        _append_slide(s, src, p.color, orth + diag, out, max_steps=2)
        add_step(orth + diag)
    elif p.kind == "WIZ":
        _append_slide(s, src, p.color, orth + diag, out)
        add_step(knight)
    elif p.kind == "M" and p.statuses.get("merchant_guild"):
        add_step(orth + diag)
    return out


def fifth_filter_card_move_rules(s: Any, src: int, moves: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from .engine import i_to_sq, sq_to_i, _xy, _move_distance, opponent
    p = s.board[src]
    if p is None or p.color is None:
        return moves
    out = list(moves)
    if p.statuses.get("desperado_moves_left"):
        out = [m for m in out if not (s.piece_at(m["to"]) and s.piece_at(m["to"]).kind == "K")]
    # Hallucination is display-only, but its clock remains in state and expires deterministically.
    # Injury blocks the long orthogonal leaps used by knight-like variant pieces.
    if p.kind in {"AS", "NM"} and any(e.get("kind") == "injury" and e.get("target_color") == p.color
                                          and s.ply_count < int(e.get("expires_at_ply", 10**9)) for e in s.pending):
        out = [m for m in out if not (abs(_xy(src)[0]-_xy(sq_to_i(m["to"]))[0]) == 4 or
                                      abs(_xy(src)[1]-_xy(sq_to_i(m["to"]))[1]) == 4)]
    if any(e.get("kind") == "quantum-mechanics" and e.get("owner") == p.color for e in s.pending):
        out = [m for m in out if s.piece_at(m["to"]) is None]
    # Dice seals one enemy piece type until the target side has taken two turns.
    for event in s.pending:
        if event.get("kind") == "dice-seal" and event.get("target_color") == p.color:
            if s.turns_taken.get(p.color, 0) < int(event.get("expires_at_turn_count", 0)) and p.kind == event.get("piece_kind"):
                return []
    # Deterministic sampling resolves capture-reversal cards reproducibly in search.
    for move in out:
        target = s.piece_at(move["to"])
        if target is None or target.color != opponent(p.color):
            continue
        active = next((e for e in s.pending if
                       (e.get("kind") == "mistake" and int(e.get("remaining_captures", 0)) > 0) or
                       (e.get("kind") == "mistake-card" and e.get("target_color") == p.color and int(e.get("remaining_captures", 0)) > 0)), None)
        if active is not None:
            key = f"{active['kind']}:{p.color}:{move['from']}:{move['to']}:{s.ply_count}"
            draw = int(blake2b((s.state_hash()+key).encode(), digest_size=2).hexdigest(), 16) / 65535.0
            threshold = 0.2 if active["kind"] == "mistake" else 0.5
            if draw < threshold:
                move["special"] = "mistake_reversed_capture"
    return out


def fifth_after_move(s: Any, mover: str, src: int, dst: int, p: Any, captured_piece: Any,
                     original_kind: str, is_capture: bool) -> None:
    from .engine import COLORS, Piece, opponent, i_to_sq, _xy, _idx, _is_king_attacked_by
    if is_capture:
        for event in list(s.pending):
            if event.get("kind") == "mistake" and int(event.get("remaining_captures", 0)) > 0:
                event["remaining_captures"] -= 1
                if event["remaining_captures"] <= 0: s.pending.remove(event)
            elif event.get("kind") == "mistake-card" and event.get("target_color") == mover and int(event.get("remaining_captures", 0)) > 0:
                event["remaining_captures"] -= 1
                if event["remaining_captures"] <= 0: s.pending.remove(event)
    # Save captured allied material for a later Necromancy action.
    if captured_piece is not None and captured_piece.color in COLORS and captured_piece.color != mover:
        for card in s.card_instances(captured_piece.color, "necromancy"):
            card.setdefault("graveyard", []).append(captured_piece.kind)
        if captured_piece.statuses.get("calling_card_owner") in COLORS:
            candidates = [(i, q) for i, q in s.all_pieces(captured_piece.color) if q.kind not in {"P", "K"} and q is not captured_piece]
            chosen = _pick(s, "calling-card-trigger", candidates)
            if chosen: s.board[chosen[0][0]] = None
        if captured_piece.kind == "BR" and int(captured_piece.statuses.get("big_rook_hp", 0)) > 1:
            captured_piece.statuses["big_rook_hp"] = int(captured_piece.statuses["big_rook_hp"]) - 1
            s.board[dst] = captured_piece
            s.board[src] = None
            p.statuses["captured_by_big_rook"] = True
    # A marked feudal pawn's guardian counterattacks when that pawn is captured.
    if captured_piece is not None and captured_piece.color in COLORS and captured_piece.statuses.get("feudal_guardian_uid"):
        guardian_uid = captured_piece.statuses["feudal_guardian_uid"]
        guardian = next(((i, q) for i, q in s.all_pieces(captured_piece.color) if q.uid == guardian_uid), None)
        if guardian:
            attacker = s.board[dst]
            if attacker and attacker.color == mover and attacker.kind != "K":
                s.board[dst] = None
                guardian[1].statuses["feudal_counterattack"] = True
    # The Mad Horse gives a knight a follow-up action after an enemy capture.
    if is_capture and p.kind == "N" and any(e.get("kind") == "mad-horse" and e.get("owner") == mover for e in s.pending):
        p.statuses["retain_turn_after_move"] = True
    # Chimera becomes another major-piece form each time it moves.
    if p.statuses.get("chimera"):
        alternatives = [k for k in ("Q", "R", "B") if k != p.kind]
        chosen = _pick(s, f"chimera:{p.uid}:{s.ply_count}", alternatives)
        if chosen: p.kind = chosen[0]
    # Desperado receives two moves and then disappears after the second.
    if int(p.statuses.get("desperado_moves_left", 0)) > 0:
        left = int(p.statuses["desperado_moves_left"]) - 1
        if left > 0:
            p.statuses["desperado_moves_left"] = left
            p.statuses["retain_turn_after_move"] = True
        else:
            s.board[dst] = None
            p.statuses.pop("desperado_moves_left", None)
    # Idol grants an encore to an allied piece's first adjacent move.
    if not is_capture and not p.statuses.get("idol_encore_used") and not p.has_moved:
        r, c = _xy(dst)
        idols = [q for i, q in s.all_pieces(mover) if q.kind == "IDOL" and
                 max(abs(_xy(i)[0]-r), abs(_xy(i)[1]-c)) <= 1 and q is not p]
        if idols:
            p.statuses["retain_turn_after_move"] = True
            p.statuses["idol_encore_used"] = True
    # Acceleration means a player may make two actions before passing the turn.
    for event in s.pending:
        if event.get("kind") == "acceleration" and s.ply_count + 1 >= int(event.get("activate_after_ply", 0)):
            counts = event.setdefault("move_counts", {side: 0 for side in COLORS})
            counts[mover] = int(counts.get(mover, 0)) + 1
            if counts[mover] % 2 == 1:
                p.statuses["retain_turn_after_move"] = True
                p.extra["last_moved_ply"] = s.ply_count + 1
    # Prophecy wins only if the following three plies contain neither capture nor check.
    for event in list(s.pending):
        if event.get("kind") == "prophecy":
            if is_capture or _is_king_attacked_by(s, mover):
                s.pending.remove(event)
            elif s.ply_count + 1 >= int(event.get("due_ply", 10**9)):
                s.outcome = {"result": "win", "winner": event["owner"], "reason": "prophecy"}
                s.pending.remove(event)
    # Quantum Mechanics teleports the moved piece to a stable empty square and forbids captures.
    for event in list(s.pending):
        if event.get("kind") == "quantum-mechanics" and event.get("owner") == mover:
            empties = [i for i, q in enumerate(s.board) if q is None]
            chosen = _pick(s, f"quantum:{p.uid}:{s.ply_count}", empties)
            if chosen:
                s.board[dst] = None
                s.board[chosen[0]] = p
            s.pending.remove(event)
    # A captured opponent king is not legal for Desperado; other captures are handled by core.


def fifth_turn_start(s: Any, color: str) -> None:
    from .engine import Piece, opponent, sq_to_i
    for card in s.card_instances(color):
        if card.get("id") == "merchant-guild":
            king = next((p for _, p in s.all_pieces(color) if p.statuses.get("merchant_guild")), None)
            if king:
                king.statuses["merchant_gold"] = int(king.statuses.get("merchant_gold", 0)) + 1
                gold = int(king.statuses["merchant_gold"])
                if gold >= 3:
                    targets = [(i, p) for i, p in s.all_pieces(opponent(color)) if p.kind not in {"K", "P"}]
                    chosen = _pick(s, f"merchant-buy:{color}:{s.turns_taken.get(color, 0)}", targets)
                    if chosen:
                        idx, target = chosen[0]
                        s.board[idx] = Piece(target.kind, color, has_moved=True,
                                             uid=f"merchant-bought-{color}-{s.ply_count}-{idx}")
                        king.statuses["merchant_gold"] = gold - 3
    for event in list(s.pending):
        if event.get("kind") == "otherworld" and s.ply_count >= int(event.get("due_ply", 10**9)):
            sq = event.get("square")
            if sq:
                existing = s.piece_at(sq)
                if existing is not None and existing.kind != "K":
                    s.put(sq, None)
                if s.piece_at(sq) is None:
                    s.put(sq, Piece("WIZ", event["owner"], has_moved=True, uid=f"otherworld-wizard-{s.ply_count}"))
                else:
                    empties = _empties(s)
                    chosen = _pick(s, "otherworld-fallback", empties)
                    if chosen: s.put(chosen[0], Piece("WIZ", event["owner"], has_moved=True))
            s.pending.remove(event)
    for i, p in list(s.all_pieces(color)):
        due = p.statuses.get("baby_bear_due_turn")
        if due is not None and s.turns_taken.get(color, 0) >= int(due):
            p.kind = "BEAR"
            p.statuses.pop("baby_bear_due_turn", None)
            p.statuses["bear_evolved"] = True
        expires = p.statuses.get("resurrected_until_ply")
        if expires is not None and s.ply_count >= int(expires):
            p.kind = str(p.statuses.pop("resurrected_original_kind", "P"))
            p.statuses.pop("resurrected_until_ply", None)


def fifth_turn_end(s: Any, mover: str) -> None:
    # Move the neutral monster once every three plies, never onto a king.
    from .engine import Piece, i_to_sq
    for event in list(s.pending):
        if event.get("kind") == "monster" and s.ply_count and s.ply_count % 3 == 0:
            old = event.get("square")
            empties = [sq for sq in _empties(s) if sq != old]
            chosen = _pick(s, f"monster-move:{s.ply_count}", empties)
            if chosen:
                if old: s.put(old, None)
                s.put(chosen[0], Piece("COVER", None, uid=f"monster-{s.ply_count}-{chosen[0]}", statuses={"monster": True}))
                event["square"] = chosen[0]
                event["last_move_ply"] = s.ply_count
    # Expiring display illusions is state-based; clean status fields deterministically.
    for _, p in s.all_pieces():
        if int(p.statuses.get("hallucinated_as_queen_until_ply", -1)) <= s.ply_count:
            p.statuses.pop("hallucinated_as_queen_until_ply", None)
