"""Explicitly ported extension-card IDs for the independent Python engine.

A card is listed here only when a concrete state/move handler and local unit
coverage are provided. Descriptive metadata alone never enables a card.
"""
from .card_ports_batch4 import FOURTH_BATCH_IDS
from .card_ports_batch5 import FIFTH_BATCH_IDS
from .card_ports_batch6 import SIXTH_BATCH_IDS

PORTED_EXTENSION_IDS = frozenset({
    "corner-kick", "coronation", "breakthrough-order", "horse-riding",
    "king-of-the-hill", "majesty", "fianchetto", "frontline-response",
    "pawn-chain", "overwhelm", "initiative", "mongolian-gambit",
    "pawn-conversion", "queen-cavalry", "conversion", "martyrdom",
    "blue-jeans", "royal-shield", "last-resistance", "disarm", "cleanup",
    "extinction", "bribe", "homecoming", "e4", "symmetry", "royal-command",
    "severance", "stake", "taunt", "ultimatum", "queen-afterimage", "assembly",
    "vigilance", "loyalist", "traitor", "vanguard", "proficiency",
    "field-promotion", "black-hole", "overtake", "saturation", "outpost",
    "pawn-storm", "bishop-infiltration", "empty-lunchbox", "ice-sheet",
    "disassembly",
    # Batch 2: concrete active/passive rule ports with local regression coverage.
    "amazon", "armistice", "barricade", "basic-training", "castling", "chain",
    "charge", "cleanup-sacrifice", "collapse", "conscription", "conveyor", "cool-guy",
    "emergency-evacuation", "en-passant-bang", "exile", "gale", "grasshopper", "highway",
    "inertia", "insight", "judgment", "monochrome-chess", "reverse-pawns", "sacrifice",
    "scarecrow", "snipe", "socialism", "suicide-bomber", "twins", "zugzwang",
    "fleeting-dream", "relay", "greek-gift", "solidarity", "brainwash", "ascension",
    "joker", "final-weapon", "synchronization", "d4", "killer-king", "elephant-escape",
    "long-en-passant",
    # Batch 3: rule, interaction, special-movement and terminal-condition ports.
    "alekhine-machine-gun", "bina-mate", "canceling", "chameleon-mutation", "crown",
    "death-squad", "democracy", "eagle", "encouragement", "exhaustion", "icbm",
    "knightmate", "last-stand", "log", "macho-chess", "othello", "periodic-collapse",
    "poisoned-pawn", "portal", "portal-gun", "promotion-rush", "recycling", "revelation",
    "spy", "substitution", "switcheroo", "reversal", "transcendence", "trojan-horse",
    "reaper", "rook-lift", "moving", "rule-bombs", "resolve", "locust-swarm",
    "underpromotion", "revolving-door", "roller", "high-ground", "nullification",
}) | FOURTH_BATCH_IDS | FIFTH_BATCH_IDS | SIXTH_BATCH_IDS
