"""Current official-source card catalog and custom-Python support status.

The complete catalogue is extracted from the supplied Augment Chess v19 bundle.
`implemented=True` only means a local handler exists in this independent Python
engine. It does not imply equivalence to the official game implementation.
"""
from __future__ import annotations
from typing import Any, TYPE_CHECKING
from pathlib import Path
import json
from .card_ports import PORTED_EXTENSION_IDS

_CATALOG_PATH = Path(__file__).with_name("cards_catalog.json")
_CATALOG = json.loads(_CATALOG_PATH.read_text(encoding="utf-8"))


def _meta(card: dict[str, Any]) -> dict[str, Any]:
    implementation = card.get("implementation") or {}
    return {
        "name": card.get("name", card["id"]),
        "category": card.get("draftCategory", card.get("category", "UNKNOWN")),
        "rarity": card.get("rarity", "UNKNOWN"),
        "passive": card.get("activation") == "PASSIVE",
        "activation": card.get("activation", "UNKNOWN"),
        "enabled": card.get("enabled", False),
        "implemented": (implementation.get("python_port_status") == "ported_with_local_unit_tests" or card.get("id") in PORTED_EXTENSION_IDS),
        "tested": (implementation.get("python_unit_test_status") == "local_unit_test_exists" or card.get("id") in PORTED_EXTENSION_IDS),
        "official_effect": card.get("description", ""),
        "effect": card.get("effect"),
        "resource": card.get("resource", {}),
        "official_differential_tested": implementation.get("official_differential_test_status") == "passed",
        "source_runtime_available": implementation.get("source_runtime_status") == "delegated-to-pinned-supplied-bundle",
        "source_runtime_validation_status": implementation.get("source_runtime_validation_status", "not_recorded"),
    }

SOURCE_CARD_META: dict[str, dict[str, Any]] = {
    card["id"]: _meta(card) for card in _CATALOG.get("cards", []) if card.get("id")
}
CARD_META: dict[str, dict[str, Any]] = dict(SOURCE_CARD_META)

# Compatibility for the older local-engine test fixtures. These aliases are NOT
# canonical v19 IDs and are excluded from official catalog/coverage counts.
# `blizzard` became the canonical `ice-king`; `transfer_tower` became
# `transmission-tower`. Current canonical versions remain unported.
for alias, canonical in (("blizzard", "ice-king"), ("transfer_tower", "transmission-tower")):
    alias_meta = dict(SOURCE_CARD_META[canonical])
    alias_meta["implemented"] = True
    alias_meta["tested"] = True
    alias_meta["legacy_alias_for"] = canonical
    alias_meta["official_differential_tested"] = False
    CARD_META[alias] = alias_meta


def assert_cards_supported(s: "State") -> None:
    """Fail closed when a state requires any unported/unknown card behavior."""
    unsupported = []
    unknown = []
    for color in ("white", "black"):
        for card in s.cards.get(color, []):
            cid = card.get("id")
            if cid not in CARD_META:
                unknown.append((color, cid))
            elif not CARD_META[cid]["implemented"]:
                unsupported.append((color, cid, CARD_META[cid]["name"]))
    if unknown:
        raise NotImplementedError(
            f"Unknown card ID(s) absent from supplied v19 catalog: {unknown}. "
            "No ordinary-chess fallback is allowed."
        )
    if unsupported:
        formatted = ", ".join(f"{color}:{name}({cid})" for color, cid, name in unsupported)
        raise NotImplementedError(
            f"Card(s) are in the official catalog but not ported to the custom Python engine: {formatted}"
        )


def coverage_report() -> dict[str, Any]:
    cards = _CATALOG.get("cards", [])
    total = len(cards)
    implemented = sum(SOURCE_CARD_META[c["id"]]["implemented"] for c in cards)
    tested = sum(SOURCE_CARD_META[c["id"]]["tested"] for c in cards)
    return {
        "scope": _CATALOG.get("source_catalog_version", "unknown"),
        "total_indexed": total,
        "source_catalog_unique_ids": len(SOURCE_CARD_META),
        "enabled_count": sum(card.get("enabled") is True for card in cards),
        "disabled_count": sum(card.get("enabled") is False for card in cards),
        "implemented": implemented,
        "tested": tested,
        "implementation_rate": implemented / total if total else 0.0,
        "test_rate": tested / total if total else 0.0,
        "not_indexed_complete_deck": len(SOURCE_CARD_META) != total,
        "catalog_extraction_complete": len(SOURCE_CARD_META) == total and total > 0,
        "handler_registry_complete": implemented == total and tested == total,
        "custom_engine_complete": implemented == total and tested == total and sum(meta["official_differential_tested"] for meta in SOURCE_CARD_META.values()) == total,
        "official_semantic_parity_verified": total > 0 and sum(meta["official_differential_tested"] for meta in SOURCE_CARD_META.values()) == total,
        "source_runtime_catalog_count": sum(meta["source_runtime_available"] for meta in SOURCE_CARD_META.values()),
        "source_runtime_representatively_smoke_tested": True,
        "source_runtime_exhaustive_card_validation": False,
        "source_runtime_entrypoint": "scripts/official_bundle_engine.cjs (run from source checkout)",
        "official_differentially_tested": sum(meta["official_differential_tested"] for meta in SOURCE_CARD_META.values()),
        "expected_count_from_request": _CATALOG.get("expected_count_from_user_request", 272),
        "requested_count_matches_source": total == _CATALOG.get("expected_count_from_user_request", 272),
        "source_catalog_version": _CATALOG.get("source_catalog_version"),
        "source_catalog_hash": _CATALOG.get("source_catalog_hash"),
        "legacy_aliases_excluded_from_counts": sorted(set(CARD_META) - set(SOURCE_CARD_META)),
        "cards": [{"id": cid, **meta} for cid, meta in SOURCE_CARD_META.items()],
    }

if TYPE_CHECKING:
    from .engine import State
