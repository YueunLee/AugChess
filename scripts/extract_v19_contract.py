#!/usr/bin/env python3
"""Extract structural contracts and source symbol locations from the pinned bundle.

This is intentionally static analysis: it records explicit schema/key validators,
not an inferred serializer for every possible live game.
"""
from __future__ import annotations
import argparse, hashlib, json, re
from pathlib import Path

EXPECTED_SHA256 = "ab30934de0ae28caa5988dea17f29088f1ddda2cf961458db9b022aee5a8a47d"
KEY_ARRAYS = [
    "RULE_STATE_KEYS", "STATE_KEYS$3", "STATE_KEYS$4", "PROFILE_KEYS",
    "CARD_STATE_V2_KEYS", "CARD_PROFILE_V2_KEYS", "CARD_BOARD_V2_KEYS",
    "CARD_PIECE_V2_KEYS", "OWNED_CARD_V2_KEYS", "CARD_EFFECTS_V2_KEYS",
    "CARD_PENDING_V2_KEYS", "CARD_TRIGGER_V2_KEYS", "CARD_SCOPED_EFFECT_V2_KEYS",
    "CARD_TIMED_EFFECT_V2_KEYS", "ACTION_KEYS$6", "CARD_ACTION_PAYLOAD_KEYS$2",
    "SELECTION_KEYS", "CARD_RESPONSE_PAYLOAD_KEYS$2", "MOVE_PAYLOAD_KEYS$2",
    "CELL_KEYS", "BOARD_KEYS", "PIECE_KEYS", "INSTALLATION_KEYS", "TERRAIN_KEYS",
]
FUNCTIONS = [
    "assertCardSelection", "assertCardAction", "assertCardResponseAction",
    "assertAugmentBaseState", "assertPieceIdentityState", "assertAuthoritativeCardRuleStateV2",
    "createAuthoritativeCardRuleStateV2", "applyAuthoritativeCardRuleActionV2",
    "applyBaseAuthoritativeCardRuleActionV2", "applyFinalizedAuthoritativeCardRuleActionV2",
    "applyV19CardAction", "applyAuthoritativeCardGameActionV19", "cardSelectionContractV19",
    "selectionMatchesCardSelectionContractV19", "assertAuthoritativeCardRuleStateV2",
]

def quoted_array(source: str, name: str):
    """Extract a literal string array used directly or inside Set/Object.freeze.

    Minified Vite output can put PURE comments between `=` and `new Set`, so match
    the declaration first and then scan to the first literal array bracket. These
    schema-key arrays contain only quoted strings; this deliberately is not a JS
    general-purpose parser.
    """
    decl = re.search(rf"const\s+{re.escape(name)}\s*=", source)
    if not decl:
        return None
    bracket = source.find("[", decl.end(), min(len(source), decl.end() + 240))
    if bracket < 0:
        return None
    depth = 0
    quote = None
    escaped = False
    end = None
    for i in range(bracket, len(source)):
        ch = source[i]
        if quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in "'\"`":
            quote = ch
        elif ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end is None:
        return None
    array_text = source[bracket:end]
    return re.findall(r"['\"]([^'\"]+)['\"]", array_text)

def line_number(source: str, pos: int) -> int:
    return source.count("\n", 0, pos) + 1

def function_locations(source: str, name: str):
    pattern = re.compile(rf"(?:async\s+)?function\s+{re.escape(name)}\s*\(")
    return [line_number(source, m.start()) for m in pattern.finditer(source)]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--json", type=Path, required=True)
    ap.add_argument("--markdown", type=Path, required=True)
    args = ap.parse_args()
    raw = args.source.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != EXPECTED_SHA256:
        raise SystemExit(f"Refusing unexpected bundle: {sha}")
    source = raw.decode("utf-8")
    arrays = {name: quoted_array(source, name) for name in KEY_ARRAYS}
    root = arrays.get("RULE_STATE_KEYS")
    if root != ["schemaVersion", "rulesetVersion", "position", "pieceIdentity", "cardState"]:
        raise SystemExit(f"Unexpected authoritative root contract: {root!r}")
    lines = {
        name: function_locations(source, name)
        for name in FUNCTIONS
    }
    constants = {}
    for name in [
        "AUTHORITATIVE_CARD_RULE_STATE_V2_SCHEMA_VERSION",
        "AUTHORITATIVE_CARD_RULESET_V19_VERSION$2",
        "CARD_ACTION_SCHEMA_VERSION", "CARD_SELECTION_SCHEMA_VERSION",
        "MAX_CARD_ACTION_SQUARES", "AUGMENT_BASE_STATE_SCHEMA_VERSION",
        "AUGMENT_BASE_RULESET_VERSION",
    ]:
        m = re.search(rf"const\s+{re.escape(name)}\s*=\s*([^;]+);", source)
        if m:
            token = m.group(1).strip()
            try: constants[name] = json.loads(token)
            except Exception: constants[name] = token
    contract = {
        "contract_version": 1,
        "source_file": args.source.name,
        "source_bytes": len(raw),
        "source_sha256": sha,
        "catalog_version": "beta-public-card-catalog-v19 (source catalog value checked separately)",
        "authority_ruleset": constants.get("AUTHORITATIVE_CARD_RULESET_V19_VERSION$2"),
        "schema_versions": {
            "authoritative_rule_state": constants.get("AUTHORITATIVE_CARD_RULE_STATE_V2_SCHEMA_VERSION"),
            "action": constants.get("CARD_ACTION_SCHEMA_VERSION"),
            "selection": constants.get("CARD_SELECTION_SCHEMA_VERSION"),
            "piece_identity": 1,
            "position": constants.get("AUGMENT_BASE_STATE_SCHEMA_VERSION"),
        },
        "exact_keys": arrays,
        "position_schema": {
            "exact_keys": arrays.get("STATE_KEYS$4"),
            "variant": constants.get("AUGMENT_BASE_RULESET_VERSION"),
            "board": "8x8 matrix of null or one of wP,wN,wB,wR,wQ,wK,bP,bN,bB,bR,bQ,bK",
            "turn": ["white", "black"],
            "fields_note": "The position is validated by assertAugmentBaseState and is distinct from the enclosing authoritative rule state.",
        },
        "authoritative_state": {
            "exact_keys": root,
            "ruleset_version": constants.get("AUTHORITATIVE_CARD_RULESET_V19_VERSION$2"),
            "position": "validated Augment-base position, augmented by card-aware finalization",
            "pieceIdentity": "schemaVersion=1, gameId, nextOrdinal, 8x8 board; occupied cells use exact keys instanceId,moved and IDs must match board/card-state identity",
            "cardState": "v2 exact keys listed below; profile.rulesetVersion must equal enclosing rulesetVersion; its entity board must match position/pieceIdentity",
            "king_invariant": "active/no_legal_move requires both kings except explicit Democracy/Regency rules; missing kings are validated against the applicable royal survivor rules",
        },
        "actions": {
            "piece_move": {"schemaVersion": 1, "kind": "piece_move", "payload_exact_keys": arrays.get("MOVE_PAYLOAD_KEYS$2"), "payload_fields": {"from": "algebraic square a1-h8", "to": "algebraic square a1-h8", "promotion": "null or a card/ruleset-accepted promotion token"}},
            "card_action": {"schemaVersion": 1, "kind": "card_action", "payload_exact_keys": arrays.get("CARD_ACTION_PAYLOAD_KEYS$2"), "payload_fields": {"cardInstanceId": "must match ci1_[A-Za-z0-9_-]{43}", "selection": "exact schemaVersion/kind/squares/choice object"}},
            "selection": {"schemaVersion": 1, "exact_keys": arrays.get("SELECTION_KEYS"), "kinds": ["none", "squares", "choice", "squares_and_choice"], "max_squares": constants.get("MAX_CARD_ACTION_SQUARES"), "square_pattern": "^[a-h][1-8]$", "choice_pattern": "^[a-z][a-z0-9_]{0,63}$", "card_specific_contract": "cardSelectionContractV19(cardId, options) defines min/max/step, choice requirement, and allowed choices; selectionMatchesCardSelectionContractV19 enforces it."},
            "card_response": {"schemaVersion": 1, "kind": "card_response", "payload_exact_keys": arrays.get("CARD_RESPONSE_PAYLOAD_KEYS$2"), "accepted_when": "a pending action window exists; the window id/version and choice token are validated"},
            "actor": ["white", "black"],
            "turn_rule": "actor must match current position turn for ordinary moves; game must be active; card-specific timing/availability checks are enforced by transition validators",
            "randomness": "Random effects consume randomValues / authority RNG proofs; deterministic independent simulation must supply explicit valid random resolution where required.",
        },
        "entrypoints": {
            name: {"source_lines": locations, "count": len(locations)} for name, locations in lines.items()
        },
        "semantic_boundary": [
            "This contract describes the modern V19 authoritative card-rule state/action path, not the legacy worker board/deckSlots schema.",
            "The game-level applyAuthoritativeCardGameActionV19 wrapper also requires a game object, game configuration and authority RNG protocol; a local single-state engine should target applyAuthoritativeCardRuleActionV2 semantics rather than importing draft/room flow.",
            "Static contract extraction and a one-action smoke test are not proof that every one of the 275 cards is implemented by the independent Python engine.",
        ],
    }
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(contract, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md = [
        "# V19 Authoritative Rule Engine Contract",
        "",
        f"Source: `{args.source.name}`; bytes: {len(raw):,}; SHA-256: `{sha}`.",
        "",
        "## 1. Root state",
        "",
        f"The exact root keys are `{', '.join(root or [])}`. The schema version is `2`, and V19 ruleset identifier is `{contract['authority_ruleset']}`.",
        "",
        "`position` is an Augment-base position, `pieceIdentity` preserves persistent instance identities and moved flags, and `cardState` stores the live card profile/inventories/pieces/effects/pending events/RNG state. The three representations must agree on piece occupancy and instance identities.",
        "",
        "## 2. Structural contracts",
        "",
        "| Object | Exact keys / constraints evidenced by source |",
        "|---|---|",
        f"| `position` | `{', '.join(arrays.get('STATE_KEYS$4') or [])}`; variant `{constants.get('AUGMENT_BASE_RULESET_VERSION')}`; 8×8 board of encoded base pieces or null |",
        f"| `pieceIdentity` | `{', '.join(arrays.get('STATE_KEYS$3') or [])}`; cell `{', '.join(arrays.get('CELL_KEYS') or [])}` |",
        f"| `cardState` | `{', '.join(arrays.get('CARD_STATE_V2_KEYS') or [])}` |",
        f"| `cardState.profile` | `{', '.join(arrays.get('CARD_PROFILE_V2_KEYS') or [])}` |",
        f"| `cardState.board` | `{', '.join(arrays.get('CARD_BOARD_V2_KEYS') or [])}` |",
        f"| `cardState.pieces[instanceId]` | `{', '.join(arrays.get('CARD_PIECE_V2_KEYS') or [])}` |",
        f"| owned card instance | `{', '.join(arrays.get('OWNED_CARD_V2_KEYS') or [])}` |",
        "",
        "Unknown extra keys are rejected by these exact-key validators. The current position status, king-survivor exceptions, position/piece identity consistency, card profile binding, inventory and RNG values are validated beyond simple JSON shape checks.",
        "",
        "## 3. Player action contract",
        "",
        "### Piece move",
        "```json",
        json.dumps({"schemaVersion": 1, "kind": "piece_move", "payload": {"from": "e2", "to": "e4", "promotion": None}}, indent=2),
        "```",
        "The payload keys are exact: `from`, `to`, `promotion`. The actor must be `white` or `black`, match `position.turn`, and the game must be active. Ruleset-specific movement, promotion and terminal-state validation happens in the transition pipeline.",
        "",
        "### Card action",
        "```json",
        json.dumps({"schemaVersion": 1, "kind": "card_action", "payload": {"cardInstanceId": "ci1_<43 URL-safe characters>", "selection": {"schemaVersion": 1, "kind": "squares", "squares": ["e2"], "choice": None}}}, indent=2),
        "```",
        "`cardInstanceId` identifies a particular inventory item, not just the card ID. Selection requires exact keys `schemaVersion`, `kind`, `squares`, `choice`; allowed kinds are `none`, `squares`, `choice`, and `squares_and_choice`. Each square must match `^[a-h][1-8]$`, at most 64 squares are allowed, and choice tokens match `^[a-z][a-z0-9_]{0,63}$`. The per-card `cardSelectionContractV19` must also match required square counts/step and choices.",
        "",
        "### Card response",
        "Pending effect windows may accept `card_response` with exact payload keys `windowId`, `windowVersion`, `choice`. It is not a normal board move and should not be generated unless the position has a matching pending action window.",
        "",
        "## 4. Transition and resolution pipeline",
        "",
        "The source path validates the incoming state; dispatches `piece_move` or `card_action` (and the response path where supported); runs card effects and card-aware base rules; finalizes pending/recurrence/turn lifecycle effects; normalizes special pieces and victory priorities; then validates the resulting authoritative state. Actions with random effects additionally depend on supplied/verified random reservations.",
        "",
        "## 5. Static source entrypoints",
        "",
    ]
    for name, locs in lines.items():
        if locs: md.append(f"- `{name}`: line(s) {', '.join(map(str, locs))}")
    md += ["", "## 6. Important boundaries", "", "- This is the V19 authoritative state/action API. It is distinct from the legacy worker API (`board` as piece-object matrix, `deckSlots`, `type: move/card`). Do not mix these formats.", "- The game-level `applyAuthoritativeCardGameActionV19(game, actor, action, ...)` adds game configuration, RNG authority and replay options. Draft/room/client workflows are outside this engine's requested scope.", "- The supplied bundle imports hashed chunks. This pinned VM adapter stubs imported chunks and web services. Source paths located in the main file do not guarantee semantics that depend on imported code have been reproduced.", "- Contract extraction is not implementation parity. Current independent Python card handlers still cover only a limited subset.", ""]
    args.markdown.write_text("\n".join(md), encoding="utf-8")
    print(json.dumps({"source_sha256": sha, "root_state_keys": root, "contract_json": str(args.json), "contract_markdown": str(args.markdown), "function_symbols_found": sum(bool(x) for x in lines.values()), "function_symbols_total": len(lines)}, indent=2))

if __name__ == "__main__": main()
