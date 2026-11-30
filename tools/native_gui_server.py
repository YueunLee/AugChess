#!/usr/bin/env python3
"""Local GUI server for the Native OpenSpiel Augment Chess implementation.

All game transitions are executed by the registered C++ OpenSpiel Game/State.
The JavaScript V19 bundle is not imported by this server and is not used as a
move/card-rule engine.
"""
from __future__ import annotations

import json
import random
import re
import secrets
import sys
import threading
import uuid
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

# In a PyInstaller one-file executable, bundled data is extracted under
# sys._MEIPASS. The script's __file__ is no longer nested below the project
# root, so parents[1] would point outside the extraction directory.
if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    ROOT = Path(sys._MEIPASS).resolve()
else:
    ROOT = Path(__file__).resolve().parents[1]
NATIVE_CPP = ROOT / "ai" / "openspiel" / "native_cpp"
CATALOG_PATH = ROOT / "src" / "data" / "card-catalog-v19.json"
META_PATH = ROOT / "src" / "data" / "card-catalog-v19-meta.json"
GAME_NAME = "augment_chess_v19_native_large_effects_dev"
EXCLUDED_CARDS = {"pawn-storm", "hypocrisy", "emergency-evacuation", "cleanup", "portal-gun", "premove"}

# The editor uses source spellings; the C++ channel uses NormalizeTypeName().
TYPE_TO_NATIVE = {
    "king": "king", "queen": "queen", "rook": "rook", "bishop": "bishop", "knight": "knight", "pawn": "pawn",
    "monster": "monster", "bigRook": "big-rook", "bigBishop": "big-bishop", "berolinaPawn": "berolina-pawn",
    "chancellor": "chancellor", "archbishop": "archbishop", "royalKnight": "royal-knight", "killer": "killer",
    "amazon": "amazon", "cardinal": "cardinal", "pegasus": "unicorn", "camel": "camel", "alfil": "alfil",
    "grasshopper": "grasshopper", "eagle": "alibaba", "hook": "hook", "man": "man", "cannon": "cannon",
    "herald": "herald", "protestant": "protestant", "fanatic": "fanatic", "primeMinister": "prime-minister",
    "jester": "jester", "log": "log", "merchant": "merchant", "offering": "offering",
    "omegaChesstron": "omega-chesstron", "wanderer": "wanderer", "assassin": "assassin", "guard": "guard",
    "reaper": "reaper", "wizard": "wizard", "dragon": "dragon", "windmill": "windmill",
    "knightmaster": "knightmaster", "standardBearer": "standard-bearer", "recruiter": "recruiter", "squire": "squire",
    "checker": "checker", "idol": "idol", "lobster": "lobster", "babyBear": "baby-bear", "bear": "bear",
    "vip": "vip", "crown": "crown", "missionary": "missionary", "siegeRam": "siege-ram", "magicGirl": "magic-girl",
    "berserker": "berserker", "slime": "slime", "siren": "siren", "trickster": "trickster", "undead": "undead",
    "thief": "thief", "paladin": "paladin", "octopus": "octopus", "brutus": "brutus", "clockwork": "clockwork",
    "parrot": "parrot", "grappler": "grappler", "revolvingDoor": "revolving-door", "donQuixote": "don-quixote",
    "medium": "medium", "transmissionTower": "transmission-tower", "barrier": "barrier", "colossus": "colossus",
    "core": "colossus-core", "campfire": "campfire", "princess": "princess", "hedgehog": "hedgehog",
}

BASE_TYPE = {
    "king": "king", "pawn": "pawn", "berolina-pawn": "pawn", "knight": "knight", "assassin": "knight", "knightmaster": "knight",
    "royal-knight": "knight", "guard": "knight", "man": "knight", "killer": "knight", "squire": "knight",
    "bishop": "bishop", "archbishop": "bishop", "alfil": "bishop", "unicorn": "bishop", "camel": "bishop",
    "eagle": "bishop", "alibaba": "bishop", "grasshopper": "bishop", "protestant": "bishop", "cardinal": "bishop",
    "herald": "bishop", "fanatic": "bishop", "missionary": "bishop", "siren": "bishop",
    "rook": "rook", "big-rook": "rook", "transmission-tower": "rook", "windmill": "rook", "cannon": "rook",
    "chancellor": "rook", "revolving-door": "rook", "barrier": "rook", "siege-ram": "rook", "standard-bearer": "rook",
    "queen": "queen", "amazon": "queen", "prime-minister": "queen", "jester": "queen",
    "wizard": "queen", "reaper": "queen", "vip": "queen", "merchant": "queen", "offering": "queen", "wanderer": "queen",
    "omega-chesstron": "queen", "colossus": "queen", "colossus-core": "queen", "big-bishop": "bishop",
    "dragon": "queen", "log": "rook", "baby-bear": "knight", "bear": "rook", "lobster": "knight", "crown": "queen",
    "campfire": "rook", "clockwork": "knight", "monster": "monster", "idol": "queen", "magic-girl": "queen",
    "slime": "queen", "trickster": "knight", "parrot": "knight", "grappler": "rook", "don-quixote": "knight",
    "medium": "queen", "brutus": "rook", "berserker": "knight", "checker": "pawn", "undead": "knight", "thief": "knight",
    "paladin": "knight", "octopus": "queen", "princess": "queen",
    "hedgehog": "queen", "recruiter": "queen", "hook": "queen",
}
BASE_FEN = {"pawn": "p", "knight": "n", "bishop": "b", "rook": "r", "queen": "q", "king": "k", "monster": "@"}
LARGE_2X2 = {"big-rook", "big-bishop", "colossus"}

# Editor flags are converted only where the Native state has an explicit field
# or status. Unknown flags fail closed instead of becoming decorative-only data.
EFFECT_MAP = {
    "sacrificeProtection": ("attr", "sacrificeProtection"),
    "lastResistance": ("attr", "lastResistance"),
    "lastResistance": ("attr", "lastResistance"),
    "coronationProtection": ("status", "coronation-protected"),
    "outpostProtection": ("attr", "outpostProtected"),
    "queensGambitProtection": ("attr", "queensGambitProtection"),
    "nullification": ("attr", "nullification"),
    "recurrence": ("attr", "recurrence"),
    "evasion": ("attr", "evasion"),
    "ghost": ("status", "ghost"),
    "chameleon": ("status", "chameleon"),
    "basicTraining": ("status", "basic-training"),
    "stealth": ("status", "stealth"),
    "loyalist": ("attr", "loyalist"),
    "explosive": ("attr", "explosive"),
    "parry": ("status", "parry"),
    "counterattackReady": ("attr", "counterattackReady"),
    "submerge": ("status", "submerged"),
    "wanted": ("status", "wanted"),
    "metalized": ("attr", "metalized"),
    "grapplerBound": ("attr", "grapplerBound"),
    "grudge": ("status", "grudge"),
    "frontline": ("status", "frontline"),
    "chimera": ("attr", "chimera"),
    "witchTrial": ("status", "witch-trial"),
    "stake": ("attr", "staked"),
    "callingCard": ("status", "calling-card"),
    "emptyLunchbox": ("status", "empty-lunchbox"),
    "poisonStun": ("status", "poison-stun"),
    "freeze": ("attr", "frozen"),
    "disarm": ("attr", "disarmed"),
    "mannerNoCapture": ("attr", "mannerNoCapture"),
    "saturationNoCapture": ("attr", "saturationNoCapture"),
    "poisonedPawn": ("attr", "poisonedPawn"),
    "trojanHorse": ("attr", "trojanHorse"),
    "severance": ("attr", "severance"),
    "inertia": ("attr", "inertia"),
    "spy": ("status", "spy"),
    
}

with CATALOG_PATH.open(encoding="utf-8") as f:
    CATALOG = json.load(f)
with META_PATH.open(encoding="utf-8") as f:
    CATALOG_META = json.load(f)
CATALOG_BY_ID = {card["id"]: card for card in CATALOG}
CATALOG_HASH = CATALOG_META["catalogHash"]
CATALOG_VERSION = CATALOG_META["catalogVersion"]
RULESET_VERSION = CATALOG_META["rulesetVersion"]

_sessions: dict[str, "GameSession"] = {}
_sessions_lock = threading.RLock()


def rc_square(row: int, col: int) -> str:
    return f"{chr(ord('a') + col)}{8 - row}"


def parse_fen_board(fen: str):
    board = []
    for rank in fen.split()[0].split("/"):
        row = []
        for char in rank:
            if char.isdigit(): row.extend([None] * int(char))
            else: row.append(char)
        if len(row) != 8: raise ValueError("FEN rank must contain eight squares")
        board.append(row)
    if len(board) != 8: raise ValueError("FEN must contain eight ranks")
    return board


def _opposing_color(color: str) -> str:
    return "black" if color == "white" else "white"


def _effect_remaining(effect: dict[str, Any], default: int) -> int:
    value = effect.get("remaining", default)
    try:
        remaining = int(value)
    except (TypeError, ValueError):
        remaining = default
    return max(0, min(99, remaining))


def apply_editor_piece_effect(
    effect: dict[str, Any],
    *,
    color: str,
    piece_type: str,
    piece_id: str,
    square: str,
    attrs: dict[str, Any],
    statuses: list[str],
) -> None:
    """Materialize the V19 editor effect contract in Native piece metadata.

    The C++ movement/removal pipeline reads concrete fields such as
    frontlineGrantedTo and severanceRemaining. A generic boolean alone is
    not an equivalent representation.
    """
    effect_id = effect.get("id")
    if effect_id not in EFFECT_MAP:
        raise ValueError(f"{square}: Native effect mapping is missing for '{effect_id}'")
    hostile = _opposing_color(color)
    remaining_defaults = {
        "sacrificeProtection": 2,
        "lastResistance": 2,
        "witchTrial": 2,
        "stake": 4,
        "emptyLunchbox": 3,
        "poisonStun": 2,
        "freeze": 3,
        "disarm": 2,
        "severance": 2,
    }
    remaining = _effect_remaining(effect, remaining_defaults.get(effect_id, 1))

    status_by_effect = {
        "sacrificeProtection": "sacrifice-protection",
        "lastResistance": "last-resistance",
        "coronationProtection": "coronation-protected",
        "outpostProtection": "outpost-protected",
        "queensGambitProtection": "permanent-protection",
        "nullification": "nullification",
        "recurrence": "recurrence",
        "evasion": "evasion",
        "ghost": "ghost",
        "chameleon": "chameleon",
        "basicTraining": "basic-training",
        "stealth": "stealth",
        "loyalist": "loyalist",
        "explosive": "explosive",
        "parry": "parry",
        "submerge": "submerged",
        "grudge": "grudge",
        "chimera": "chimera",
        "witchTrial": "witch-trial",
        "stake": "staked",
        "callingCard": "calling-card",
        "emptyLunchbox": "empty-lunchbox",
        "poisonStun": "poison-stun",
        "freeze": "frozen",
        "disarm": "disarmed",
        "mannerNoCapture": "manner-no-capture",
        "saturationNoCapture": "saturation-no-capture",
        "poisonedPawn": "poisoned-pawn",
        "trojanHorse": "trojan-horse",
        "severance": "severed",
        "inertia": "inertia",
        "spy": "spy",
    }
    status = status_by_effect.get(effect_id)
    if status and status not in statuses:
        statuses.append(status)

    if effect_id == "sacrificeProtection":
        attrs.update({
            "protected": True, "sacrificeProtection": True,
            "sacrificeProtectionRemaining": remaining,
            "sacrificeProtectionBy": color, "sacrificeProtectionAppliedPly": 0,
            "sacrificeProtectionPriorShielded": bool(attrs.get("shielded", False)),
        })
    elif effect_id == "lastResistance":
        attrs.update({
            "protected": True, "lastResistance": True,
            "lastResistanceRemaining": remaining, "lastResistanceBy": color,
            "lastResistancePrior": bool(attrs.get("protected", False)),
        })
    elif effect_id == "coronationProtection":
        attrs.update({
            "protected": True, "coronationProtection": True,
            "coronationPreviousProtected": bool(attrs.get("protected", False)),
            "coronationProtectionColor": color, "coronationProtectionAppliedPly": 0,
        })
    elif effect_id in ("outpostProtection", "queensGambitProtection"):
        if effect_id == "outpostProtection":
            attrs["outpostProtected"] = True
        else:
            prior_protected = bool(attrs.get("protected", False))
            attrs["queensGambitProtection"] = True
            attrs["queensGambitPreviousProtection"] = prior_protected
            attrs["protected"] = True
    elif effect_id == "nullification":
        attrs["nullification"] = True
    elif effect_id == "recurrence":
        attrs.update({
            "recurrence": True, "recurrenceBy": color,
            "recurrenceOriginalType": str(attrs.get("typeOverride") or piece_type).lower(),
        })
    elif effect_id == "evasion":
        attrs["evasion"] = True
    elif effect_id == "ghost":
        attrs["ghost"] = True
    elif effect_id == "chameleon":
        attrs["chameleon"] = True
    elif effect_id == "basicTraining":
        attrs.update({"basicTraining": True, "potionBasicTraining": True})
    elif effect_id == "stealth":
        attrs["hiddenFrom"] = hostile
    elif effect_id == "loyalist":
        attrs["loyalist"] = True
    elif effect_id == "submerge":
        attrs.update({"submerged": True, "submergedBy": hostile})
    elif effect_id == "chimera":
        attrs["chimera"] = True
    elif effect_id == "grapplerBound":
        attrs["grapplerBound"] = True
    elif effect_id == "grudge":
        attrs["grudge"] = True
    elif effect_id == "frontline":
        # GeometricallyLegal checks this exact identity link. A status flag alone
        # does not activate the Rook's frontline protection.
        attrs["frontlineGrantedTo"] = piece_id
        row = 8 - int(square[1])
        attrs["frontlineActive"] = row >= 4 if color == "white" else row < 4
    elif effect_id == "explosive":
        attrs["explosive"] = True
    elif effect_id == "parry":
        attrs["parryChance"] = 0.4
        attrs.pop("parryReady", None)
    elif effect_id == "counterattackReady":
        attrs["counterattackReady"] = True
    elif effect_id == "wanted":
        attrs["wanted"] = {"by": hostile}
    elif effect_id == "metalized":
        attrs.update({"metalized": True, "metalCooldown": 0, "metalTickColor": color})
    elif effect_id == "witchTrial":
        attrs.update({"witchTrialBy": hostile, "witchTrialRemaining": remaining})
    elif effect_id == "stake":
        attrs.update({
            "staked": True, "stakedBy": color, "stakedRemaining": remaining,
            "stakedTickColor": hostile,
        })
    elif effect_id == "callingCard":
        attrs["callingCardBy"] = hostile
    elif effect_id == "emptyLunchbox":
        attrs.update({
            "emptyLunchboxBy": hostile, "emptyLunchboxTargetColor": color,
            "emptyLunchboxRemaining": remaining, "emptyLunchboxTurnsTaken": 0,
            "emptyLunchboxTickColor": hostile,
        })
    elif effect_id == "poisonStun":
        attrs.update({
            "poisonStunTurns": remaining, "poisonStunColor": color,
            "poisonStunAppliedPly": 0,
        })
    elif effect_id == "freeze":
        attrs.update({"frozen": True, "freezeRemaining": remaining, "freezeCountBy": hostile})
    elif effect_id == "disarm":
        attrs.update({
            "disarmed": True, "disarmedBy": hostile,
            "disarmedUntilPly": remaining,
        })
    elif effect_id == "mannerNoCapture":
        attrs.update({"potionManner": True, "coolGuyCapturedLast": True})
    elif effect_id == "saturationNoCapture":
        attrs.update({"potionSaturation": True, "capturesMade": 3})
    elif effect_id == "poisonedPawn":
        attrs["poisonedPawn"] = True
    elif effect_id == "trojanHorse":
        attrs["trojanHorse"] = True
    elif effect_id == "severance":
        attrs.update({
            "severance": True, "severanceRemaining": remaining,
            "severanceTickColor": hostile,
        })
    elif effect_id == "inertia":
        attrs["inertia"] = True
    elif effect_id == "spy":
        attrs["spyOwner"] = hostile


def editor_to_native(setup: dict[str, Any]):
    if setup.get("gameStyle") != "normal":
        raise ValueError("현재 Native OpenSpiel 엔진은 NORMAL 8×8 규칙만 지원합니다. 게임 모드를 NORMAL로 설정하세요.")
    if setup.get("ruleId"):
        raise ValueError("RULE 카드는 현재 Native Game의 임의 초기 상태 설정에 포함할 수 없습니다.")
    if setup.get("ruleObjects"):
        unsupported = sorted({str(o.get("type")) for o in setup["ruleObjects"]})
        if unsupported != ["monster"]:
            raise ValueError("현재 GUI에서 Native로 변환할 수 없는 RULE 오브젝트: " + ", ".join(unsupported))
    grid = setup.get("board")
    if not isinstance(grid, list) or len(grid) != 8 or any(not isinstance(row, list) or len(row) != 8 for row in grid):
        raise ValueError("보드는 8×8 배열이어야 합니다.")

    fen_rows: list[str] = []
    piece_ids: list[list[str | None]] = [[None] * 8 for _ in range(8)]
    installations: list[list[list[dict[str, Any]]]] = [[[] for _ in range(8)] for _ in range(8)]
    terrain: list[list[None]] = [[None for _ in range(8)] for _ in range(8)]
    pieces: dict[str, dict[str, Any]] = {}
    white_kings = black_kings = 0

    for r, row in enumerate(grid):
        out = ""
        empty = 0
        for c, entry in enumerate(row):
            if not isinstance(entry, dict):
                empty += 1
                continue
            editor_type = str(entry.get("type", ""))
            native_type = TYPE_TO_NATIVE.get(editor_type)
            if not native_type:
                raise ValueError(f"{rc_square(r,c)}: Native 미지원 기물 유형 '{editor_type}'")
            color = str(entry.get("color", "white"))
            if native_type == "monster":
                if color != "neutral":
                    raise ValueError(f"{rc_square(r,c)}: 괴물 기물은 중립(기타) 색상으로 배치해야 합니다.")
            elif color not in ("white", "black"):
                raise ValueError(f"{rc_square(r,c)}: {editor_type}은 백 또는 흑 기물이어야 합니다.")
            base_type = BASE_TYPE.get(native_type)
            if base_type is None:
                raise ValueError(f"{rc_square(r,c)}: '{native_type}'의 FEN 기본 기물 매핑이 없습니다.")
            symbol = BASE_FEN[base_type]
            if color == "white": symbol = symbol.upper()
            if empty:
                out += str(empty); empty = 0
            out += symbol

            square = rc_square(r, c)
            piece_id = f"gui_{color}_{square}_{uuid.uuid4().hex[:8]}"
            piece_ids[r][c] = piece_id
            attrs: dict[str, Any] = {"moved": bool(entry.get("moved", False)), "origin": square}
            raw_attrs = entry.get("attributes")
            if isinstance(raw_attrs, dict): attrs.update(raw_attrs)
            statuses = list(entry.get("statuses", [])) if isinstance(entry.get("statuses"), list) else []
            for effect in entry.get("effects", []) or []:
                if not isinstance(effect, dict):
                    continue
                effect_piece_type = native_type
                if entry.get("typeOverride"):
                    raw_effect_type = str(entry["typeOverride"])
                    effect_piece_type = TYPE_TO_NATIVE.get(raw_effect_type, raw_effect_type)
                apply_editor_piece_effect(
                    effect, color=color, piece_type=effect_piece_type, piece_id=piece_id,
                    square=square, attrs=attrs, statuses=statuses,
                )
            override = None if native_type == base_type else native_type
            # Preserve editor-specified transformed identity when supplied.
            if entry.get("typeOverride"):
                override = str(entry["typeOverride"])
            if override:
                override = TYPE_TO_NATIVE.get(override, override)
            if native_type in {"king"}:
                if color == "white": white_kings += 1
                if color == "black": black_kings += 1

            if native_type in LARGE_2X2 or native_type == "omega-chesstron":
                span = 3 if native_type == "omega-chesstron" else 2
                missing = sorted(set(int(x) for x in (entry.get("largeMissingCells") or []) if isinstance(x, int)))
                anchor_row, anchor_col = r, c
                if span == 2 and 0 in missing:
                    anchor_col = c - 1
                if anchor_row < 0 or anchor_col < 0 or anchor_row + span > 8 or anchor_col + span > 8:
                    raise ValueError(f"{square}: 대형 기물의 Footprint가 보드 밖으로 나갑니다.")
                if any(x < 0 or x >= span * span for x in missing):
                    raise ValueError(f"{square}: largeMissingCells 값이 범위를 벗어났습니다.")
                storage = (r - anchor_row) * span + (c - anchor_col)
                footprint = [rc_square(anchor_row + i // span, anchor_col + i % span)
                             for i in range(span * span) if i not in missing]
                attrs.update({"largeAnchor": rc_square(anchor_row, anchor_col), "anchorRow": anchor_row,
                              "anchorCol": anchor_col, "largeMissingCells": missing,
                              "largeStorageCell": storage, "largeFootprint": footprint})
            pieces[piece_id] = {
                "color": color, "baseType": base_type, "typeOverride": override,
                "statuses": sorted(set(str(x) for x in statuses)), "attributes": attrs,
            }
        if empty: out += str(empty)
        fen_rows.append(out)

    if white_kings != 1 or black_kings != 1:
        raise ValueError(f"Native 게임은 백·흑 킹이 각각 정확히 하나 필요합니다. 현재 백 {white_kings}개 / 흑 {black_kings}개입니다.")

    # Only retain castling rights when the king and the corresponding rook
    # remain on their original squares and both are explicitly unmoved.
    rights = ""
    for color, home_row, king_col, rook_col, letter in [
        ("white", 7, 4, 7, "K"), ("white", 7, 4, 0, "Q"),
        ("black", 0, 4, 7, "k"), ("black", 0, 4, 0, "q")]:
        king = grid[home_row][king_col]
        rook = grid[home_row][rook_col]
        if king and rook and king.get("type") == "king" and rook.get("type") == "rook" and \
           king.get("color") == color and rook.get("color") == color and \
           not king.get("moved", False) and not rook.get("moved", False):
            rights += letter
    ep_targets = setup.get("details", {}).get("enPassantTargets", []) or []
    turn = setup.get("details", {}).get("turn", "white")
    if turn not in ("white", "black"): raise ValueError("선수 정보가 올바르지 않습니다.")
    if len(ep_targets) > 1:
        raise ValueError("Native FEN 상태는 현재 앙파상 목표 칸 하나만 표현할 수 있습니다. 목표 칸을 하나만 지정하세요.")
    ep = ep_targets[0] if ep_targets else "-"
    if ep != "-":
        expected_rank = "6" if turn == "white" else "3"
        if not re.fullmatch(rf"[a-h]{expected_rank}", str(ep)):
            raise ValueError(f"현재 {turn} 차례에서 앙파상 목표 칸은 {expected_rank}번째 랭크여야 합니다.")
    fen = f"{'/'.join(fen_rows)} {'w' if turn == 'white' else 'b'} {rights or '-'} {ep} 0 1"

    # Supported initial board installations. Neutral monsters are represented
    # as installation entities; ordinary monster pieces use '@' in the FEN.
    for index, obj in enumerate(setup.get("ruleObjects", []) or []):
        kind = obj.get("type")
        if kind != "monster":
            raise ValueError(f"Native 설치물로 변환할 수 없는 오브젝트: {kind}")
        r, c = int(obj["row"]), int(obj["col"])
        installations[r][c].append({
            "installationId": f"gui_install_{index}_{uuid.uuid4().hex[:8]}",
            "kind": "monster", "owner": obj.get("owner"), "sourceCardInstanceId": None,
            "statuses": ["active"], "attributes": {"moved": True, "origin": rc_square(r,c)},
        })

    inventories = {"white": [], "black": []}
    for color in ("white", "black"):
        for card_id in setup.get("decks", {}).get(color, []) or []:
            definition = CATALOG_BY_ID.get(card_id)
            if not definition or not definition.get("enabled", False) or definition.get("draftCategory") == "RULE":
                raise ValueError(f"카드 '{card_id}'는 현재 Native 카드 inventory에서 사용할 수 없습니다.")
            if card_id in EXCLUDED_CARDS:
                raise ValueError(f"카드 '{card_id}'는 확정된 AI 제외 정책에 따라 Native GUI 카드 덱에서 제외됩니다.")
            activation = definition.get("activation")
            if activation not in ("ACTIVE", "PASSIVE"):
                raise ValueError(f"카드 '{card_id}'의 activation 유형을 확인할 수 없습니다.")
            # NativeLifecycleV1 requires ci1_ + 43 base64url characters for card source IDs.
            instance = "ci1_" + secrets.token_urlsafe(32)
            inventories[color].append({
                "cardId": card_id, "cardInstanceId": instance,
                "status": "AVAILABLE" if activation == "ACTIVE" else "APPLIED",
                "usesRemaining": 1 if activation == "ACTIVE" else None,
                "acquiredPhase": definition.get("draftCategory", "MIDDLE"),
                "attributes": {"developerGranted": True},
            })

    game_id = f"native-gui-{uuid.uuid4().hex}"
    authority = {
        "schemaVersion": 2, "gameId": game_id,
        "profile": {"engineVersion": "v19-source", "catalogVersion": CATALOG_VERSION,
                    "rulesetVersion": RULESET_VERSION, "catalogHash": CATALOG_HASH},
        "board": {"schemaVersion": 1, "pieceIds": piece_ids,
                  "installations": installations, "terrain": terrain},
        "pieces": pieces, "inventories": inventories,
        "draft": {"schemaVersion": 2, "version": 0, "phase": "COMPLETE",
                  "status": "COMPLETE", "pickIndex": 0, "pickingColor": None, "offer": None},
        "effects": {"global": [], "colors": {"white": [], "black": []}, "pieces": {}, "timed": []},
        "pending": {"triggers": [], "actionWindows": []},
        "rng": {"schemaVersion": 1, "algorithm": "native-gui-uniform", "gameId": game_id,
                "rulesetVersion": RULESET_VERSION, "catalogVersion": CATALOG_VERSION,
                "commitment": uuid.uuid4().hex, "wordCursor": 0},
        "salts": {"visibilitySalt": random.getrandbits(64), "endgameSalt": random.getrandbits(64)},
    }
    return fen, authority


def parse_fen(fen: str):
    rows = []
    for rank in fen.split()[0].split("/"):
        row = []
        for ch in rank:
            if ch.isdigit(): row.extend([None] * int(ch))
            else: row.append(ch)
        rows.append(row)
    return rows


def parse_bool_fields(token: str):
    result = {}
    for item in token.split(":"):
        if "=" in item:
            k, v = item.split("=", 1); result[k] = v
    return result


_MOVE_ACTION_RE = re.compile(
    r"^(?P<from>[a-h][1-8])(?P<to>[a-h][1-8])"
    r"(?P<promotion>[qrbn])?(?:=(?P<promotion_type>[a-z0-9-]+))?"
    r"(?:\:(?P<suffixes>.+))?$"
)
_LARGE_PIECE_SPANS = {
    "big-rook": 2, "big-bishop": 2, "colossus": 2, "omega-chesstron": 3,
}


def _large_move_target_squares(move_from: str, move_to: str,
                               board: list[list[dict[str, Any] | None]]) -> list[str]:
    """Project a Native large-piece landing footprint onto the destination anchor."""
    source_row = 8 - int(move_from[1])
    source_col = ord(move_from[0]) - ord("a")
    piece = board[source_row][source_col] if 0 <= source_row < 8 and 0 <= source_col < 8 else None
    if not piece:
        return [move_to]

    attrs = piece.get("attributes") or {}
    target_row = 8 - int(move_to[1])
    target_col = ord(move_to[0]) - ord("a")

    # InformationStateString exposes the exact non-missing footprint and the
    # geometric anchor separately from the board's identity storage square.
    # Projecting those offsets is more faithful than guessing from piece type:
    # a large body can have a missing HP cell or a non-default storage cell.
    footprint_raw = attrs.get("footprint", attrs.get("largeFootprint", ""))
    if isinstance(footprint_raw, list):
        footprint_squares = [str(value) for value in footprint_raw]
    else:
        footprint_squares = [value for value in str(footprint_raw).split(",") if value]
    anchor_raw = attrs.get("largeAnchor")
    if footprint_squares and isinstance(anchor_raw, str) and re.fullmatch(r"[a-h][1-8]", anchor_raw):
        anchor_row = 8 - int(anchor_raw[1])
        anchor_col = ord(anchor_raw[0]) - ord("a")
        offsets = []
        for value in footprint_squares:
            if not re.fullmatch(r"[a-h][1-8]", value):
                continue
            row = 8 - int(value[1])
            col = ord(value[0]) - ord("a")
            offsets.append((row - anchor_row, col - anchor_col))
        projected = [
            chr(ord("a") + target_col + dc) + str(8 - (target_row + dr))
            for dr, dc in offsets
            if 0 <= target_row + dr < 8 and 0 <= target_col + dc < 8
        ]
        return projected or [move_to]

    # Compatibility fallback for states that only expose the legacy missing
    # index list. Modern state snapshots always provide footprint + anchor.
    span = _LARGE_PIECE_SPANS.get(str(piece.get("type", "")), 1)
    if span == 1:
        return [move_to]
    missing_raw = attrs.get("missing", attrs.get("largeMissingCells", ""))
    if isinstance(missing_raw, list):
        missing = {int(x) for x in missing_raw if str(x).lstrip("-").isdigit()}
    else:
        missing = {int(x) for x in str(missing_raw).split(",")
                   if x.strip().lstrip("-").isdigit()}
    squares = []
    for dr in range(span):
        for dc in range(span):
            index = dr * span + dc
            rr, cc = target_row + dr, target_col + dc
            if index not in missing and 0 <= rr < 8 and 0 <= cc < 8:
                squares.append(chr(ord("a") + cc) + str(8 - rr))
    return squares or [move_to]


def describe_native_action(action: str,
                           board: list[list[dict[str, Any] | None]] | None = None) -> dict[str, Any]:
    """Decode a public Native action string for board-driven GUI interaction.

    The raw action remains the sole key sent back to State.child(). This is a
    read-only projection and does not construct, filter or modify legal actions.
    """
    if action.startswith("card_action:"):
        parts = action.split(":", 3)
        if len(parts) != 4:
            return {"kind": "other"}
        card_id, instance_id, remainder = parts[1], parts[2], parts[3]
        choice = None
        marker = ":choice="
        if marker in remainder:
            remainder, choice = remainder.rsplit(marker, 1)
        squares = [value for value in remainder.split(",")
                   if re.fullmatch(r"[a-h][1-8]", value)]
        return {
            "kind": "card", "cardId": card_id,
            "cardInstanceId": instance_id, "squares": squares,
            "choice": choice,
        }

    match = _MOVE_ACTION_RE.fullmatch(action)
    if match:
        suffixes = match.group("suffixes").split(":") if match.group("suffixes") else []
        move_from, move_to = match.group("from"), match.group("to")
        return {
            "kind": "move", "from": move_from, "to": move_to,
            "promotion": match.group("promotion"),
            "promotionType": match.group("promotion_type"),
            "special": suffixes,
            "selectable": "protection-hit" not in suffixes,
            "targetSquares": _large_move_target_squares(move_from, move_to, board)
            if board is not None else [move_to],
        }

    if action.startswith("chance:"):
        return {"kind": "chance"}
    return {"kind": "other"}


def friendly_action(action: str, cards_by_id: dict[str, str]):
    description = describe_native_action(action)
    if description["kind"] == "move":
        detail = []
        if description.get("promotion"):
            detail.append(f"승격 {description['promotion']}")
        if description.get("promotionType"):
            detail.append(f"승격 유형 {description['promotionType']}")
        detail.extend(description.get("special", []))
        suffix = f" ({', '.join(detail)})" if detail else ""
        return f"이동 {description['from']} → {description['to']}" + suffix
    if description["kind"] == "card":
        detail = ", ".join(description["squares"])
        if description.get("choice"):
            detail = f"{detail} · {description['choice']}" if detail else description["choice"]
        card_id = description["cardId"]
        return f"카드 사용 · {cards_by_id.get(card_id, card_id)}" + (f" · {detail}" if detail else "")
    if action.startswith("chance:"):
        return "확률 결과 · " + action[7:]
    return action


@dataclass
class GameSession:
    session_id: str
    game: Any
    state: Any
    actions: list[str] = field(default_factory=list)
    history: list[tuple[Any, list[str], int]] = field(default_factory=list)
    last_actor: int = 0
    setup_name: str = "편집기 배치"

    def snapshot(self):
        current = int(self.state.current_player())
        viewer = current if current in (0, 1) else self.last_actor
        viewer = viewer if viewer in (0, 1) else 0
        info = self.state.information_state_string(viewer)
        chunks = info.split("|")
        fen = chunks[1]
        fen_board = parse_fen(fen)
        pieces_by_square = {}
        card_rows = []
        installations = []
        globals_ = []
        color_effects = []
        catalog_hash = CATALOG_HASH
        pending_chance = None
        for token in chunks[2:]:
            if re.match(r"^[a-h][1-8]:", token):
                fields = token.split(":")
                if len(fields) < 4: continue
                square, piece_id, base_type, override = fields[:4]
                attrs = {}
                for item in fields[4:]:
                    if "=" in item:
                        k, v = item.split("=", 1); attrs[k] = v
                statuses = [value for value in attrs.pop("statuses", "").split(",") if value]
                pieces_by_square[square] = {
                    "id": piece_id, "baseType": base_type,
                    "type": override or base_type, "moved": attrs.get("moved") == "1",
                    "statuses": statuses, "attributes": attrs,
                }
            elif token.startswith("card="):
                parts = token[len("card="):].split(":")
                if len(parts) >= 5:
                    color, card_id, instance_id, status, uses = parts[:5]
                    card_rows.append({"color": color, "cardId": card_id, "cardInstanceId": instance_id,
                                      "status": status, "uses": uses.split("=",1)[-1] if "=" in uses else uses,
                                      "name": CATALOG_BY_ID.get(card_id, {}).get("name", card_id)})
            elif token.startswith("installation="):
                payload = token[len("installation="):]
                prefix, _, attrs_raw = payload.partition(":attrs=")
                parts = prefix.split(":")
                if len(parts) >= 4:
                    extra = {}
                    for item in parts[4:]:
                        if "=" in item:
                            key, value = item.split("=", 1)
                            extra[key] = value
                    try:
                        installation_attributes = json.loads(attrs_raw) if attrs_raw else {}
                    except (TypeError, ValueError):
                        installation_attributes = {}
                    installations.append({
                        "id": parts[0], "type": parts[1], "square": parts[2], "owner": parts[3],
                        "sourceCardInstanceId": extra.get("source", "") or None,
                        "statuses": [value for value in extra.get("statuses", "").split(",") if value],
                        "attributes": installation_attributes if isinstance(installation_attributes, dict) else {},
                    })
            elif token.startswith("global="):
                globals_.append(token[len("global="):])
            elif token.startswith("colorEffect="):
                color_effects.append(token[len("colorEffect="):])
            elif token.startswith("catalogHash="):
                catalog_hash = token.split("=", 1)[1]
            elif token.startswith("pendingChance="):
                pending_chance = token[len("pendingChance="):]

        board = []
        for r in range(8):
            row = []
            for c in range(8):
                ch = fen_board[r][c]
                if ch is None:
                    row.append(None); continue
                color = "neutral" if ch == "@" else ("white" if ch.isupper() else "black")
                square = rc_square(r,c)
                piece = pieces_by_square.get(square, {})
                row.append({"square": square, "id": piece.get("id"), "color": color,
                            "type": piece.get("type", "monster" if ch == "@" else {
                                "p":"pawn","n":"knight","b":"bishop","r":"rook","q":"queen","k":"king"}[ch.lower()]),
                            "baseType": piece.get("baseType", "monster" if ch == "@" else ""),
                            "moved": piece.get("moved", False),
                            "statuses": piece.get("statuses", []),
                            "attributes": piece.get("attributes", {})})
            board.append(row)

        legal = list(self.state.legal_actions())
        action_options = []
        for action_id in legal:
            label = self.state.action_to_string(int(action_id))
            action_options.append({
                "action": label,
                "label": friendly_action(label, {k:v["name"] for k,v in CATALOG_BY_ID.items()}),
                **describe_native_action(label, board),
            })
        chance_options = []
        is_chance = current == -1
        if is_chance:
            try:
                chance_options = [{"action": self.state.action_to_string(int(a)), "probability": float(p)}
                                  for a, p in self.state.chance_outcomes()]
            except Exception:
                chance_options = [{"action": x["action"], "probability": None} for x in action_options]

        terminal = bool(self.state.is_terminal())
        winner = -1
        termination = ""
        for token in chunks[2:]:
            if token.startswith("winner="): winner = int(token.split("=",1)[1])
            elif token.startswith("termination="): termination = token.split("=",1)[1]
        return {
            "sessionId": self.session_id, "fen": fen, "board": board, "catalogHash": catalog_hash,
            "currentPlayer": current, "viewer": viewer,
            "turn": "chance" if current == -1 else ("white" if current == 0 else "black"),
            "terminal": terminal, "winner": winner, "termination": termination,
            "legalActionCount": len(legal), "actionOptions": action_options,
            "chanceOptions": chance_options, "isChance": is_chance,
            "cards": card_rows, "installations": installations,
            "globalEffects": globals_, "colorEffects": color_effects,
            "history": list(self.actions),
        }


class NativeRuntime:
    def __init__(self):
        sys.path.insert(0, str(NATIVE_CPP))
        from load_native_large_effects_dev import load_game
        self.load_game = load_game

    def new_session(self, setup: dict[str, Any]):
        fen, authority = editor_to_native(setup)
        game = self.load_game(fen=fen, authority_state=authority)
        state = game.new_initial_state()
        session_id = uuid.uuid4().hex
        session = GameSession(session_id, game, state, setup_name="편집기 배치")
        with _sessions_lock: _sessions[session_id] = session
        return session


RUNTIME: NativeRuntime | None = None


class Handler(BaseHTTPRequestHandler):
    server_version = "AugmentChessNativeGUI/1.0"

    def _json(self, status: int, payload: Any):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers(); self.wfile.write(body)

    def _body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0: return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            return self._json(200, {"ok": True, "game": GAME_NAME, "catalogHash": CATALOG_HASH})
        if parsed.path == "/api/meta":
            cards = [c for c in CATALOG if c.get("enabled") and c.get("draftCategory") != "RULE" and c["id"] not in EXCLUDED_CARDS]
            return self._json(200, {"cards": cards, "pieceTypes": sorted(TYPE_TO_NATIVE),
                                   "excludedCards": sorted(EXCLUDED_CARDS), "catalogVersion": CATALOG_VERSION,
                                   "catalogHash": CATALOG_HASH, "nativeGame": GAME_NAME})
        if parsed.path.startswith("/api/session/"):
            sid = parsed.path.rsplit("/",1)[-1]
            with _sessions_lock: session = _sessions.get(sid)
            if not session: return self._json(404, {"error": "세션을 찾을 수 없습니다."})
            return self._json(200, session.snapshot())
        path = unquote(parsed.path)
        if path == "/": path = "/index.html"
        target = (ROOT / path.lstrip("/")).resolve()
        if ROOT.resolve() not in target.parents and target != ROOT.resolve():
            return self._json(403, {"error": "Forbidden"})
        if not target.is_file(): return self._json(404, {"error": "Not found"})
        content = target.read_bytes()
        mime_types = {
            ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
            ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
            ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml",
            ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
            ".webp": "image/webp", ".gif": "image/gif", ".wav": "audio/wav",
            ".mp3": "audio/mpeg", ".woff": "font/woff", ".woff2": "font/woff2",
        }
        mime = mime_types.get(target.suffix.lower(), "application/octet-stream")
        self.send_response(200); self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content))); self.send_header("Cache-Control", "no-cache")
        self.end_headers(); self.wfile.write(content)

    def do_POST(self):
        try:
            body = self._body()
            path = urlparse(self.path).path
            if path == "/api/session":
                session = RUNTIME.new_session(body.get("setup") or {})
                return self._json(200, session.snapshot())
            sid = body.get("sessionId")
            with _sessions_lock: session = _sessions.get(sid)
            if not session: return self._json(404, {"error": "세션을 찾을 수 없습니다."})
            if path == "/api/action":
                requested = body.get("action")
                matches = [int(a) for a in session.state.legal_actions()
                           if session.state.action_to_string(int(a)) == requested]
                if len(matches) != 1: return self._json(409, {"error": "현재 Native State의 legal action과 일치하지 않습니다."})
                actor = int(session.state.current_player())
                session.history.append((session.state.clone(), list(session.actions), session.last_actor))
                session.state = session.state.child(matches[0])
                if actor in (0,1): session.last_actor = actor
                session.actions.append(str(requested))
                return self._json(200, session.snapshot())
            if path == "/api/undo":
                if not session.history: return self._json(409, {"error": "되돌릴 행동이 없습니다."})
                session.state, session.actions, session.last_actor = session.history.pop()
                return self._json(200, session.snapshot())
            if path == "/api/chance/random":
                if int(session.state.current_player()) != -1:
                    return self._json(409, {"error": "현재 상태는 Chance Node가 아닙니다."})
                outcomes = list(session.state.chance_outcomes())
                if not outcomes: return self._json(409, {"error": "Chance outcome이 없습니다."})
                total = sum(float(p) for _,p in outcomes)
                pick = random.random() * total
                chosen = outcomes[-1][0]
                for action, probability in outcomes:
                    pick -= float(probability)
                    if pick <= 0: chosen = action; break
                session.history.append((session.state.clone(), list(session.actions), session.last_actor))
                label = session.state.action_to_string(int(chosen))
                session.state = session.state.child(int(chosen)); session.actions.append(label)
                return self._json(200, session.snapshot())
            return self._json(404, {"error": "알 수 없는 API 경로입니다."})
        except Exception as exc:
            return self._json(400, {"error": str(exc), "errorType": type(exc).__name__})

    def log_message(self, fmt, *args):
        print("[native-gui] " + fmt % args, flush=True)


def main():
    global RUNTIME
    RUNTIME = NativeRuntime()
    host = "127.0.0.1"
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Augment Chess Native GUI: http://{host}:{port}", flush=True)
    print("Gameplay backend: OpenSpiel C++ Game/State (V19 JS rules are not invoked).", flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: print("\nStopping Native GUI server.")
    finally: server.server_close()

if __name__ == "__main__": main()
