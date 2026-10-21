"""Sixth/final batch of card ports for the supplied v19 catalog.

Random outcomes use deterministic state-hash-based selection so search is reproducible.
These ports implement the documented local semantics and fail closed for invalid targets;
source-browser RNG equivalence remains a separate concern.
"""
from __future__ import annotations
from hashlib import blake2b
from itertools import combinations
from typing import Any
from copy import deepcopy

SIXTH_BATCH_IDS = frozenset({
    "qxe1", "radical-charge", "random-roulette", "reformation", "reposition",
    "rule-ticket", "schrodinger-pawns", "stealth", "submerge", "summon-colossus",
    "trolley", "underground-bunker", "vanish", "vip", "vortex", "white-box",
    "windmill", "winter-kingdom", "wizard", "suspicious-potion", "magic-girl",
    "replay", "slime", "trickster", "undead", "campfire", "hedgehog", "recurrence",
    "princess", "miracle", "big-bishop", "false-start", "brutus", "clockwork",
    "parrot", "octopus", "chess-n-pow-30", "taboo", "medium", "file-conveyor",
})
DISABLED_SOURCE_IDS = frozenset({"qxe1", "summon-colossus", "underground-bunker"})


def _pick(s: Any, key: str, items: list[Any], count: int = 1) -> list[Any]:
    if not items or count <= 0:
        return []
    start = int.from_bytes(blake2b((s.state_hash() + ":" + key).encode(), digest_size=8).digest(), "big") % len(items)
    return (items[start:] + items[:start])[:min(count, len(items))]


def _sq(i: int) -> str:
    from .engine import i_to_sq
    return i_to_sq(i)


def _empty(s: Any) -> list[int]:
    return [i for i, p in enumerate(s.board) if p is None]


def _pieces(s: Any, color: str, kinds: set[str] | None = None) -> list[tuple[int, Any]]:
    return [(i, p) for i, p in s.all_pieces(color) if kinds is None or p.kind in kinds]


def _set_transform(p: Any, kind: str, marker: str | None = None) -> None:
    p.kind = kind
    p.has_moved = True
    if marker:
        p.statuses[marker] = True


def _initialize_one(s: Any, owner: str, cid: str, card: dict[str, Any]) -> None:
    from .engine import WHITE, BLACK, Piece, opponent
    if cid == "radical-charge":
        for _, p in s.all_pieces(owner):
            if p.kind == "N": p.statuses["radical_charge"] = True
    elif cid in {"princess", "brutus"}:
        valid = _pieces(s, owner, {"R"})
        picked = _pick(s, f"{cid}:{owner}", valid)
        if picked:
            i, p = picked[0]
            _set_transform(p, "PRIN" if cid == "princess" else "BRUTUS", f"{cid}_origin")
            p.uid = p.uid or f"{cid}-{owner}-{i}"
    elif cid == "big-bishop":
        valid = _pieces(s, owner, {"B"})
        picked = _pick(s, f"{cid}:{owner}", valid)
        if picked:
            i, p = picked[0]
            _set_transform(p, "BIGB", "big_bishop")
            p.statuses["big_bishop_hp"] = 2
            p.statuses["big_bishop_size"] = [2, 2]
            p.uid = p.uid or f"big-bishop-{owner}-{i}"
    elif cid == "false-start":
        # Simultaneously shift all own pieces two rows toward the opponent.
        shift = -2 if owner == WHITE else 2
        current = [(i, p) for i, p in s.all_pieces(owner)]
        occupied_dest = {i + shift * 8 for i, _ in current if 0 <= i + shift * 8 < 64}
        old = {i for i, _ in current}
        assignments: list[tuple[int, int, Any]] = []
        for i, p in current:
            dst = i + shift * 8
            if 0 <= dst < 64 and (s.board[dst] is None or dst in old) and dst not in assignments:
                assignments.append((i, dst, p))
        # Moving from the back rank forward by two can cause a conflict with the
        # pawn rank; resolve from the advanced side outward and leave invalid items put.
        proposed: dict[int, tuple[int, Any]] = {}
        for i, dst, p in assignments:
            if dst not in proposed:
                proposed[dst] = (i, p)
        for i, _, _ in assignments:
            s.board[i] = None
        for dst, (src, p) in proposed.items():
            s.board[dst] = p
            p.has_moved = True
        card["passive_initialized"] = True
    elif cid == "white-box":
        # Deterministic passive-card sample from the locally implemented pool.
        pool = ["radical-charge", "princess", "big-bishop", "false-start", "brutus"]
        picked = _pick(s, f"white-box:{owner}", pool)
        chosen = picked[0] if picked else "radical-charge"
        card["white_box_manifested"] = chosen
        shadow = {"id": chosen, "used": False, "available_from_turn": 0,
                  "passive_initialized": False, "clone_copy": True}
        s.cards[owner].append(shadow)
        _initialize_one(s, owner, chosen, shadow)
    elif cid in {"qxe1", "summon-colossus", "underground-bunker"}:
        # These cards are explicitly disabled in the supplied source catalog.
        card["disabled_by_source"] = True
    card["passive_initialized"] = True


def initialize_sixth_passives(s: Any) -> None:
    from .cards import CARD_META
    for owner in ("white", "black"):
        for card in list(s.card_instances(owner)):
            cid = card.get("id")
            if cid not in SIXTH_BATCH_IDS or card.get("passive_initialized"):
                continue
            if not CARD_META.get(cid, {}).get("enabled", False):
                card["disabled_by_source"] = True
                card["passive_initialized"] = True
                continue
            if CARD_META.get(cid, {}).get("activation") == "PASSIVE":
                _initialize_one(s, owner, cid, card)


def sixth_batch_actions(s: Any) -> list[dict[str, Any]]:
    from .engine import card_is_available, opponent, i_to_sq
    from .cards import CARD_META
    side, enemy = s.turn, opponent(s.turn)
    out: list[dict[str, Any]] = []
    # A trolley victim must choose one of two rails before making a board move.
    trolley = next((e for e in s.pending if e.get("kind") == "trolley" and e.get("victim") == side and not e.get("resolved")), None)
    if trolley:
        return [{"type": "trolley_response", "choice": "small-loss"},
                {"type": "trolley_response", "choice": "large-loss"}]
    for card in s.card_instances(side):
        cid = card.get("id")
        if cid not in SIXTH_BATCH_IDS or not card_is_available(s, side, cid):
            continue
        if CARD_META.get(cid, {}).get("passive"):
            continue
        if cid in {"reformation", "reposition", "rule-ticket", "schrodinger-pawns", "trolley", "vanish", "vortex", "winter-kingdom", "chess-n-pow-30", "replay", "recurrence"}:
            if cid == "rule-ticket":
                for rule in ("reverse-pawns", "reversal", "monochrome-chess", "macho-chess", "highway"):
                    out.append({"type": "use_card", "card_id": cid, "choice": rule})
            else:
                out.append({"type": "use_card", "card_id": cid})
        elif cid == "random-roulette":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)}
                        for i, p in s.all_pieces(side) if p.kind not in {"K", "COVER", "X"})
        elif cid == "stealth":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces(side) if p.kind in {"B", "PROT"})
        elif cid == "submerge":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces(side) if p.kind != "K")
        elif cid == "vip":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces() if p.kind == "P")
        elif cid == "windmill":
            bishops = [i_to_sq(i) for i, p in s.all_pieces(side) if p.kind == "B"]
            rooks = [i_to_sq(i) for i, p in s.all_pieces(side) if p.kind == "R"]
            out.extend({"type": "use_card", "card_id": cid, "target": r, "bishop": b} for r in rooks for b in bishops if r != b)
        elif cid == "wizard":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces(side) if p.kind == "Q")
        elif cid == "suspicious-potion":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces() if p.kind != "K")
        elif cid == "magic-girl":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces(side) if p.kind == "R")
        elif cid == "slime":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces(side) if p.kind == "R")
        elif cid == "trickster":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces(side) if p.kind == "R")
        elif cid == "undead":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces(side) if p.kind == "Q")
        elif cid == "campfire":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces(side) if p.kind in {"N", "B"})
        elif cid == "hedgehog":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces(side) if p.kind == "Q")
        elif cid == "miracle":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces(side) if p.kind == "B")
        elif cid == "clockwork":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces(side) if p.kind in {"N", "B"})
        elif cid == "parrot":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces(side) if p.kind == "R")
        elif cid == "octopus":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces(side) if p.kind == "R")
        elif cid == "taboo":
            queens = [i_to_sq(i) for i, p in s.all_pieces(side) if p.kind == "Q"]
            empties = [i_to_sq(i) for i in _empty(s)]
            out.extend({"type": "use_card", "card_id": cid, "targets": [q, dst]} for q in queens for dst in empties if q != dst)
        elif cid == "medium":
            out.extend({"type": "use_card", "card_id": cid, "target": i_to_sq(i)} for i, p in s.all_pieces(side) if p.kind in {"N", "B"})
        elif cid == "file-conveyor":
            out.extend({"type": "use_card", "card_id": cid, "file": file_} for file_ in "abcdefgh")
    return out


def apply_sixth_batch_card(s: Any, cid: str, action: dict[str, Any], owner: str) -> bool:
    from .engine import Piece, WHITE, BLACK, opponent, sq_to_i, i_to_sq, _xy, _idx, _move_distance, _ray_clear, _append_slide
    if cid not in SIXTH_BATCH_IDS:
        return False
    if cid in DISABLED_SOURCE_IDS:
        raise ValueError(f"Card {cid} is disabled in the supplied source catalog")
    enemy = opponent(owner)
    if cid == "radical-charge":
        # Passive initialized when the card enters the state; no manual action.
        raise ValueError("Radical Charge is passive")
    if cid == "random-roulette":
        i = sq_to_i(action["target"]); p = s.board[i]
        if p is None or p.color != owner or p.kind == "K": raise ValueError("Random Roulette targets an allied non-royal piece")
        old_kind = p.kind
        kind = _pick(s, f"roulette:{p.uid}:{s.ply_count}", ["A", "C", "L", "F", "Y", "G", "H", "M", "O", "W"])[0]
        p.kind = kind; p.has_moved = True; p.statuses["roulette_original_kind"] = old_kind
    elif cid == "reformation":
        count = 0
        for _, p in s.all_pieces(owner):
            if p.kind == "B": p.kind = "PROT"; p.has_moved = True; count += 1
        if not count: raise ValueError("Reformation requires an allied bishop")
    elif cid == "reposition":
        if any(e.get("kind") == cid and e.get("owner") == owner for e in s.pending): raise ValueError("Reposition already active")
        s.pending.append({"kind": cid, "owner": owner, "stage": "select-piece", "persistent": True})
    elif cid == "rule-ticket":
        rule = action.get("choice")
        allowed = {"reverse-pawns", "reversal", "monochrome-chess", "macho-chess", "highway"}
        if rule not in allowed: raise ValueError("Rule Ticket requires a supported rule choice")
        s.pending.append({"kind": "rule-ticket", "owner": owner, "choice": rule,
                          "due_owner_turn_count": s.turns_taken.get(owner, 0) + 1, "persistent": True})
    elif cid == "schrodinger-pawns":
        pawns = _pieces(s, owner, {"P"})
        chosen = _pick(s, f"schrodinger:{owner}:{s.ply_count}", [i for i, _ in pawns], 4)
        for i in chosen:
            p = s.board[i]; assert p is not None
            p.statuses["schrodinger_pawn"] = True
            p.statuses["no_capture_until_turn_count"] = s.turns_taken.get(owner, 0) + 1
            p.statuses["quantum_first_observation_fails"] = True
    elif cid == "stealth":
        i = sq_to_i(action["target"]); p = s.board[i]
        if p is None or p.color != owner or p.kind not in {"B", "PROT"}: raise ValueError("Stealth targets an allied bishop")
        p.statuses["stealth_owner"] = owner
        p.statuses["stealth_until_turn_count"] = s.turns_taken.get(owner, 0) + 1
    elif cid == "submerge":
        i = sq_to_i(action["target"]); p = s.board[i]
        if p is None or p.color != owner or p.kind == "K": raise ValueError("Submerge targets an allied non-king")
        p.statuses["submerged_until_ply"] = s.ply_count + 2
        p.statuses["submerged_owner"] = owner
    elif cid == "trolley":
        s.pending.append({"kind": "trolley", "owner": owner, "victim": enemy,
                          "due_turn_count": s.turns_taken.get(enemy, 0), "resolved": False})
    elif cid == "vanish":
        s.pending.append({"kind": cid, "owner": owner, "persistent": True, "started_ply": s.ply_count})
    elif cid == "vip":
        i = sq_to_i(action["target"]); p = s.board[i]
        if p is None or p.kind != "P": raise ValueError("VIP requires a living pawn target")
        p.statuses["vip_owner"] = owner
        p.statuses["vip_due_turn_count"] = s.turns_taken.get(p.color, 0) + 3
    elif cid == "vortex":
        targets = [(i, p) for i, p in s.all_pieces(enemy) if p.kind not in {"P", "K", "COVER", "X"}]
        if len(targets) < 2: raise ValueError("Vortex requires at least two enemy non-pawn non-royal pieces")
        positions = [i for i, _ in targets]
        shuffled = _pick(s, f"vortex:{owner}:{s.ply_count}", positions, len(positions))
        pieces = [p for _, p in targets]
        for i, _ in targets: s.board[i] = None
        for dest, piece in zip(shuffled, pieces): s.board[dest] = piece
    elif cid == "windmill":
        ri, bi = sq_to_i(action["target"]), sq_to_i(action["bishop"])
        rook, bishop = s.board[ri], s.board[bi]
        if not rook or rook.color != owner or rook.kind != "R" or not bishop or bishop.color != owner or bishop.kind != "B" or ri == bi:
            raise ValueError("Windmill requires distinct allied rook and bishop")
        rook.kind = bishop.kind = "WIND"
        rook.statuses["windmill_mode"] = bishop.statuses["windmill_mode"] = "bishop"
        rook.has_moved = bishop.has_moved = True
    elif cid == "winter-kingdom":
        s.pending.append({"kind": cid, "owner": owner, "last_owner_turn": s.turns_taken.get(owner, 0), "persistent": True})
    elif cid == "wizard":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind != "Q": raise ValueError("Wizard converts an allied queen")
        p.kind = "WIZ"; p.has_moved = True
        p.statuses.update({"wizard_mana": 0, "wizard_max_mana": 5, "wizard_origin": "Q"})
    elif cid == "suspicious-potion":
        i = sq_to_i(action["target"]); p = s.board[i]
        if p is None or p.kind == "K": raise ValueError("Suspicious Potion targets a non-royal piece")
        choices = ["protected_until_move", "frozen_until_ply", "charged_until_ply", "cannot_move_one_square"]
        effect = _pick(s, f"potion:{p.uid}:{s.ply_count}", choices)[0]
        if effect == "frozen_until_ply": p.statuses[effect] = s.ply_count + 2
        elif effect == "charged_until_ply": p.statuses[effect] = s.ply_count + 1
        elif effect == "protected_until_move": p.statuses[effect] = True
        else: p.statuses[effect] = True
        p.statuses["suspicious_potion_effect"] = effect
    elif cid == "magic-girl":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind != "R": raise ValueError("Magic Girl converts an allied rook")
        p.kind = "MGIRL"; p.has_moved = True; p.statuses["magic_girl_surge"] = False
    elif cid == "replay":
        logs = [e for e in s.pending if e.get("kind") == "move-log" and e.get("owner") == owner]
        if not logs: raise ValueError("Replay requires a previous move by this side")
        log = max(logs, key=lambda e: int(e.get("move_ply", -1)))
        src, dst = log["from"], log["to"]
        moved = s.piece_at(dst)
        if moved is None or moved.uid != log.get("moved_uid"):
            raise ValueError("Replay target moved or disappeared since its prior move")
        if s.piece_at(src) is not None: raise ValueError("Replay source square is occupied")
        s.put(src, moved); s.put(dst, None)
        captured = log.get("captured_piece")
        if captured and s.piece_at(dst) is None:
            s.put(dst, Piece(captured["kind"], captured.get("color"), bool(captured.get("has_moved", True)),
                             deepcopy(captured.get("statuses", {})), captured.get("uid", "replay-captured"),
                             captured.get("expires_at_ply"), deepcopy(captured.get("extra", {}))))
        s.castling = log.get("castling_before", s.castling)
        s.ep_square = log.get("ep_before", s.ep_square)
        s.pending = [e for e in s.pending if e is not log and e.get("kind") != "move-log"]
    elif cid == "slime":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind != "R": raise ValueError("Slime converts an allied rook")
        p.kind = "SLIME"; p.has_moved = True
    elif cid == "trickster":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind != "R": raise ValueError("Trickster converts an allied rook")
        p.statuses["trickster_move_kind"] = _pick(s, f"trickster:{p.uid}:{s.ply_count}", ["N", "B", "Q"])[0]
        p.kind = "TRICK"; p.has_moved = True
    elif cid == "undead":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind != "Q": raise ValueError("Undead converts an allied queen")
        p.kind = "UNDEAD"; p.has_moved = True; p.statuses["undead"] = True
    elif cid == "campfire":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind not in {"N", "B"}: raise ValueError("Campfire converts a friendly minor")
        p.kind = "CAMP"; p.has_moved = True
    elif cid == "hedgehog":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind != "Q": raise ValueError("Hedgehog converts an allied queen")
        p.kind = "HEDGE"; p.has_moved = True; p.statuses["hedgehog_retaliations"] = 2
    elif cid == "recurrence":
        candidates = [(i, p) for i, p in s.all_pieces(owner) if p.kind not in {"P", "K", "COVER"}]
        picked = _pick(s, f"recurrence:{owner}:{s.ply_count}", candidates)
        if not picked: raise ValueError("Recurrence needs an allied non-pawn non-royal piece")
        picked[0][1].statuses["recurrence"] = True
    elif cid == "miracle":
        i = sq_to_i(action["target"]); bishop = s.board[i]
        if not bishop or bishop.color != owner or bishop.kind != "B": raise ValueError("Miracle needs an allied bishop")
        r, c = _xy(i); converted = []
        for dr, dc in ((1,1),(1,-1),(-1,1),(-1,-1)):
            for step in range(1,8):
                j = _idx(r+dr*step,c+dc*step)
                if j is None: break
                q = s.board[j]
                if q is None: continue
                if q.color == enemy and q.kind != "K": converted.append(j)
                break
        for j in converted:
            s.board[j].color = owner
            s.board[j].statuses["miracle_converted"] = True
        s.board[i] = None
        if not converted: s.pending.append({"kind":"miracle-sacrifice", "owner":owner, "removed_bishop":True})
    elif cid == "clockwork":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind not in {"N", "B"}: raise ValueError("Clockwork targets an allied minor")
        p.kind = "CLOCK"; p.has_moved = True
    elif cid == "parrot":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind != "R": raise ValueError("Parrot converts an allied rook")
        p.kind = "PARROT"; p.has_moved = True
        p.statuses["parrot_move_kind"] = s.pending[-1].get("last_kind", "R") if s.pending else "R"
    elif cid == "octopus":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind != "R": raise ValueError("Octopus converts an allied rook")
        p.kind = "OCTO"; p.has_moved = True
    elif cid == "chess-n-pow-30":
        # Deterministically shuffle each side's 15 non-royals on its two home ranks.
        for side in (WHITE, BLACK):
            rows = (6,7) if side == WHITE else (0,1)
            positions = [r*8+c for r in rows for c in range(8)]
            kings = [(i,p) for i,p in s.all_pieces(side) if p.kind == "K"]
            pieces = [(i,p) for i,p in s.all_pieces(side) if p.kind != "K"]
            if len(pieces) != 15: continue
            squares = [i for i in positions if s.board[i] is None or any(i == kidx for kidx,_ in kings) or any(i == pi for pi,_ in pieces)]
            # Keep the royal piece fixed; map the existing 15 other pieces onto the remaining home squares.
            king_squares = {i for i,_ in kings if i in positions}
            targets = [i for i in positions if i not in king_squares]
            kinds = [p for _,p in pieces]
            perm = _pick(s, f"chess-n-pow-30:{side}:{s.ply_count}", targets, len(targets))
            for i,_ in pieces: s.board[i] = None
            for dest,p in zip(perm, kinds): s.board[dest] = p; p.has_moved = False
        s.pending.append({"kind":"chess-n-pow-30", "owner":owner, "expires_at_ply":s.ply_count + 4, "persistent":True})
    elif cid == "taboo":
        targets = action.get("targets")
        if not isinstance(targets, list) or len(targets) != 2: raise ValueError("Taboo requires a queen square and empty spawn square")
        qi, spawn = sq_to_i(targets[0]), sq_to_i(targets[1])
        q = s.board[qi]
        if not q or q.color != owner or q.kind != "Q" or s.board[spawn] is not None: raise ValueError("Invalid Taboo target squares")
        s.pending.append({"kind":"taboo", "owner":owner, "queen_uid":q.uid, "queen_square":targets[0], "spawn_square":targets[1],
                          "due_owner_turn_count":s.turns_taken.get(owner,0)+1, "persistent":True})
    elif cid == "medium":
        i = sq_to_i(action["target"]); p = s.board[i]
        if not p or p.color != owner or p.kind not in {"N", "B"}: raise ValueError("Medium targets an allied minor")
        p.kind = "MED"; p.has_moved = True
    elif cid == "file-conveyor":
        file_ = action.get("file") or action.get("target", "a1")[0]
        if file_ not in "abcdefgh": raise ValueError("File Conveyor requires a valid file")
        s.pending.append({"kind":cid, "owner":owner, "file":file_, "activate_owner_turn_count":s.turns_taken.get(owner,0)+1, "persistent":True})
    else:
        raise NotImplementedError(f"Sixth batch handler missing for {cid}")
    return True


def sixth_piece_move_extensions(s: Any, src: int, moves: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from .engine import _append_slide, _xy, _idx, i_to_sq, opponent, _can_be_captured
    p = s.board[src]
    if p is None or p.color not in {"white", "black"}: return moves
    r, c = _xy(src); color = p.color
    orth = [(1,0),(-1,0),(0,1),(0,-1)]
    diag = [(1,1),(1,-1),(-1,1),(-1,-1)]
    king_dirs = orth + diag
    add: list[dict[str, Any]] = []
    if p.kind in {"PROT", "BIGB", "WIND"}:
        dirs = diag if p.kind in {"PROT","BIGB","WIND"} else diag
        _append_slide(s, src, color, dirs, add, max_steps=3 if p.kind == "PROT" else 7)
    elif p.kind in {"UNDEAD", "HEDGE", "MGIRL"}:
        for dr,dc in king_dirs:
            dst = _idx(r+dr,c+dc)
            if dst is not None and (s.board[dst] is None or (s.board[dst].color == opponent(color) and _can_be_captured(s,s.board[dst]))):
                add.append({"type":"move","from":i_to_sq(src),"to":i_to_sq(dst)})
    elif p.kind == "SLIME":
        for dr,dc in orth:
            dst = _idx(r+3*dr,c+3*dc)
            if dst is None: continue
            # Three-square slider must pass only through empty intermediate cells.
            path=[_idx(r+k*dr,c+k*dc) for k in (1,2)]
            if any(j is None or s.board[j] is not None for j in path): continue
            q=s.board[dst]
            if q is None or (q.color == opponent(color) and _can_be_captured(s,q)):
                add.append({"type":"move","from":i_to_sq(src),"to":i_to_sq(dst)})
    elif p.kind == "CAMP":
        _append_slide(s, src, color, orth, add)
        add=[m for m in add if s.board[_idx(*_xy(__import__('augment_chess.engine',fromlist=['sq_to_i']).sq_to_i(m['to'])))] is None]
    elif p.kind == "CLOCK":
        adjacent_ally=False
        for dr,dc in king_dirs:
            j=_idx(r+dr,c+dc)
            if j is not None and s.board[j] is not None and s.board[j].color == color:
                adjacent_ally=True; break
        if adjacent_ally: _append_slide(s,src,color,orth+diag,add)
    elif p.kind == "OCTO":
        _append_slide(s, src, color, orth+diag, add)
    elif p.kind == "BRUTUS":
        _append_slide(s, src, color, orth, add)
        knight=[(2,1),(2,-1),(-2,1),(-2,-1),(1,2),(1,-2),(-1,2),(-1,-2)]
        for dr,dc in knight:
            j=_idx(r+dr,c+dc)
            if j is not None and (s.board[j] is None or (s.board[j].color==opponent(color) and _can_be_captured(s,s.board[j]))):
                add.append({"type":"move","from":i_to_sq(src),"to":i_to_sq(j)})
    elif p.kind in {"PRIN", "VIP", "MED"}:
        if p.kind == "PRIN" and sum(1 for _,q in s.all_pieces(color)) <= 3:
            for dr,dc in king_dirs:
                j=_idx(r+dr,c+dc)
                if j is not None and (s.board[j] is None or (s.board[j].color==opponent(color) and _can_be_captured(s,s.board[j]))):
                    add.append({"type":"move","from":i_to_sq(src),"to":i_to_sq(j)})
        elif p.kind == "MED": _append_slide(s,src,color,orth,add)
        else: _append_slide(s,src,color,orth+diag,add)
    elif p.kind == "TRICK":
        mode=p.statuses.get("trickster_move_kind","B")
        _append_slide(s,src,color,orth if mode=="R" else diag if mode=="B" else orth+diag,add)
        if mode=="N":
            for dr,dc in [(2,1),(2,-1),(-2,1),(-2,-1),(1,2),(1,-2),(-1,2),(-1,-2)]:
                j=_idx(r+dr,c+dc)
                if j is not None and (s.board[j] is None or (s.board[j].color==opponent(color) and _can_be_captured(s,s.board[j]))): add.append({"type":"move","from":i_to_sq(src),"to":i_to_sq(j)})
    elif p.kind == "PARROT":
        mode=p.statuses.get("parrot_move_kind","R")
        _append_slide(s,src,color,orth if mode=="R" else diag if mode=="B" else orth+diag,add)
    # Radical Charge lets a knight jump over an orthogonally adjacent enemy and land two squares beyond.
    if p.kind == "N" and p.statuses.get("radical_charge"):
        for dr,dc in orth:
            cap=_idx(r+dr,c+dc); dst=_idx(r+2*dr,c+2*dc)
            if cap is not None and dst is not None and s.board[cap] is not None and s.board[cap].color==opponent(color) and _can_be_captured(s,s.board[cap]) and s.board[dst] is None:
                add.append({"type":"move","from":i_to_sq(src),"to":i_to_sq(dst),"special":"radical_charge","capture_square":i_to_sq(cap)})
    # Reposition requires the same selected mover to move twice and forbids captures.
    reposition=next((e for e in s.pending if e.get("kind")=="reposition" and e.get("owner")==color),None)
    if reposition:
        forced=reposition.get("piece_uid")
        if reposition.get("stage")=="second-move" and p.uid != forced:
            return []
        moves=[m for m in moves if s.board[_idx(*_xy(__import__('augment_chess.engine',fromlist=['sq_to_i']).sq_to_i(m['to'])))] is None]
        add=[m for m in add if s.board[__import__('augment_chess.engine',fromlist=['sq_to_i']).sq_to_i(m['to'])] is None]
    if p.statuses.get("submerged_until_ply") is not None and s.ply_count < int(p.statuses["submerged_until_ply"]):
        return []
    return moves + add


def sixth_filter_card_move_rules(s: Any, src: int, moves: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from .engine import sq_to_i, i_to_sq, _idx, _xy
    p=s.board[src]
    if p is None or p.color not in {"white","black"}: return moves
    out=list(moves)
    if p.statuses.get("no_capture_until_turn_count") is not None and s.turns_taken.get(p.color,0) < int(p.statuses["no_capture_until_turn_count"]):
        out=[m for m in out if s.board[sq_to_i(m["to"])] is None and m.get("special")!="radical_charge"]
    # Reposition capture-free restriction applies to all allied units while active.
    if any(e.get("kind")=="reposition" and e.get("owner")==p.color for e in s.pending):
        out=[m for m in out if s.board[sq_to_i(m["to"])] is None and m.get("special")!="radical_charge"]
    # Chess-n-Pow disallows all captures for the first four plies.
    if any(e.get("kind")=="chess-n-pow-30" and s.ply_count < int(e.get("expires_at_ply",0)) for e in s.pending):
        out=[m for m in out if s.board[sq_to_i(m["to"])] is None and m.get("special")!="radical_charge"]
    return out


def sixth_after_move(s: Any, mover: str, src: int, dst: int, p: Any, captured_piece: Any,
                     original_kind: str, is_capture: bool) -> None:
    from .engine import Piece, i_to_sq, _move_distance
    # Remember last move so Replay can restore the moving piece and captured occupant.
    target_dict = captured_piece.to_dict() if captured_piece is not None else None
    s.pending = [e for e in s.pending if not (e.get("kind") == "move-log" and e.get("owner") == mover)]
    s.pending.append({"kind":"move-log", "owner":mover, "from":i_to_sq(src), "to":i_to_sq(dst),
                      "moved_uid":p.uid, "captured_piece":target_dict, "move_ply":s.ply_count+1,
                      "castling_before":s.castling, "ep_before":s.ep_square})
    # Recurrent pieces return on a nearby empty square after being captured.
    if captured_piece is not None and captured_piece.statuses.get("recurrence"):
        empties=[i for i,q in enumerate(s.board) if q is None]
        if empties:
            dest=min(empties,key=lambda i: (_move_distance(dst,i),i))
            revived=Piece(captured_piece.kind,captured_piece.color,True,
                          {k:v for k,v in captured_piece.statuses.items() if k!="recurrence"},
                          f"recurrence-{captured_piece.uid}-{s.ply_count+1}",None,deepcopy(captured_piece.extra))
            s.board[dest]=revived
    # A VIP pawn transforms after three turns of its own side.
    for _, q in list(s.all_pieces()):
        due=q.statuses.get("vip_due_turn_count")
        if due is not None and q.color in {"white","black"} and s.turns_taken.get(q.color,0)+ (1 if q.color==mover else 0) >= int(due):
            q.kind="VIP"; q.statuses.pop("vip_due_turn_count",None); q.statuses["vip_transformed"]=True
    # Reposition first mover is forced to move a second time without capturing.
    for event in list(s.pending):
        if event.get("kind") != "reposition" or event.get("owner") != mover:
            continue
        if event.get("stage") == "select-piece":
            event["stage"] = "second-move"
            event["piece_uid"] = p.uid
            p.statuses["retain_turn_after_move"] = True
        elif event.get("stage") == "second-move" and event.get("piece_uid") == p.uid:
            s.pending.remove(event)


def sixth_turn_start(s: Any, color: str) -> None:
    from .engine import Piece, opponent
    # VIP pawn transformations resolve when the owner's third turn has begun.
    for _, p in list(s.all_pieces(color)):
        due = p.statuses.get("vip_due_turn_count")
        if due is not None and s.turns_taken.get(color, 0) >= int(due):
            p.kind = "VIP"
            p.statuses.pop("vip_due_turn_count", None)
            p.statuses["vip_transformed"] = True
    # Activate queued rule tickets on the owner's next turn.
    for e in list(s.pending):
        if e.get("kind")=="rule-ticket" and e.get("owner")==color and s.turns_taken.get(color,0) >= int(e.get("due_owner_turn_count",10**9)):
            rule=e.get("choice")
            if rule in {"reverse-pawns","reversal","monochrome-chess","macho-chess","highway"}:
                s.pending.append({"kind":rule,"owner":color,"persistent":True})
            s.pending.remove(e)
    # A tunneled unit reappears when its own turn begins after submerging.
    for _, p in list(s.all_pieces(color)):
        until=p.statuses.get("submerged_until_ply")
        if until is not None and s.ply_count >= int(until):
            p.statuses.pop("submerged_until_ply",None); p.statuses.pop("submerged_owner",None)
    # Scheduled taboo sacrifices a queen and summons neutral blockers at two squares.
    for e in list(s.pending):
        if e.get("kind")=="taboo" and e.get("owner")==color and s.turns_taken.get(color,0) >= int(e.get("due_owner_turn_count",10**9)):
            q=next(((i,p) for i,p in s.all_pieces(color) if p.uid==e.get("queen_uid")),None)
            if q:
                qi,queen=q; s.board[qi]=None
                for sq in (e.get("spawn_square"), _sq(qi)):
                    if sq:
                        idx=__import__('augment_chess.engine',fromlist=['sq_to_i']).sq_to_i(sq)
                        if s.board[idx] is None: s.board[idx]=Piece("COVER",None,uid=f"taboo-{s.ply_count}-{idx}",statuses={"taboo_monster":True})
            s.pending.remove(e)
    # End of the three-turn delay promotes VIP to a special queen-like mover; expiry of stealth ends on owner's return.
    for _, p in list(s.all_pieces(color)):
        if p.statuses.get("stealth_owner")==color and s.turns_taken.get(color,0) >= int(p.statuses.get("stealth_until_turn_count",10**9)):
            p.statuses.pop("stealth_owner",None); p.statuses.pop("stealth_until_turn_count",None)


def sixth_turn_end(s: Any, mover: str) -> None:
    from .engine import Piece, sq_to_i
    # Vanish removes one deterministic non-royal piece from each side after every ply.
    if any(e.get("kind")=="vanish" for e in s.pending):
        for side in ("white","black"):
            choices=[(i,p) for i,p in s.all_pieces(side) if p.kind!="K"]
            picked=_pick(s,f"vanish:{side}:{s.ply_count}",choices)
            if picked: s.board[picked[0][0]]=None
    for e in list(s.pending):
        if e.get("kind")=="winter-kingdom":
            count=s.turns_taken.get(e["owner"],0)
            if count and count % 3 == 0 and count != int(e.get("last_owner_turn",-1)):
                chosen=_pick(s,f"winter:{e['owner']}:{count}",[(i,p) for i,p in s.all_pieces()],3)
                for i,p in chosen: p.statuses["frozen_until_ply"]=s.ply_count+6
                e["last_owner_turn"]=count
    # File conveyor moves every piece in the selected file one rank toward the opponent
    # at the owner's next turn end; occupied cells block the moving occupant.
    for e in list(s.pending):
        if e.get("kind")!="file-conveyor": continue
        if e.get("owner")==mover and s.turns_taken.get(mover,0) >= int(e.get("activate_owner_turn_count",10**9)):
            col="abcdefgh".index(e["file"]); dr=-1 if mover=="white" else 1
            for row in (range(1,8) if mover=="white" else range(6,-1,-1)):
                src=row*8+col; p=s.board[src]
                if p is None: continue
                dst=(row+dr)*8+col
                if not (0<=row+dr<8): continue
                target=s.board[dst]
                if target is not None and target.color==p.color: continue
                if target is not None and target.kind=="K": continue
                s.board[dst]=p; s.board[src]=None
                if target is not None and target.color is not None and target.color != p.color: pass
    # The selected trolley route resolves before the victim makes a normal move.
    # Choices are implemented in apply_trolley_response below.


def apply_trolley_response(s: Any, action: dict[str, Any]) -> bool:
    from .engine import _card_value
    event=next((e for e in s.pending if e.get("kind")=="trolley" and e.get("victim")==s.turn and not e.get("resolved")),None)
    if event is None: return False
    choice=action.get("choice")
    if choice not in {"small-loss","large-loss"}: raise ValueError("Invalid trolley response")
    def choose_subset(side: str, low: int, high: int, tag: str) -> list[tuple[int,Any]]:
        candidates=[(i,p) for i,p in s.all_pieces(side) if p.kind!="K"]
        # exhaustive subset search is bounded by at most 30 pieces, but only combinations up to 4 are considered.
        pool=sorted(candidates,key=lambda pair:_card_value(pair[1].kind))[:12]
        best=[]; best_key=None
        for r in range(1,min(4,len(pool))+1):
            for subset in combinations(pool,r):
                total=sum(_card_value(p.kind) for _,p in subset)
                if low<=total<=high:
                    key=(abs(total-(low+high)/2),len(subset),tuple(i for i,_ in subset))
                    if best_key is None or key<best_key: best_key=key; best=list(subset)
        return best
    victim=event["victim"]; owner=event["owner"]
    lost_victim=choose_subset(victim, 3, 4, "small") if choice=="small-loss" else choose_subset(victim,8,11,"large")
    lost_owner=[] if choice=="small-loss" else choose_subset(owner,5,7,"owner")
    for i,p in lost_victim+lost_owner: s.board[i]=None
    s.pending.remove(event)
    return True
