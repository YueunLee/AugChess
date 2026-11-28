"""Load the native OpenSpiel subgame with large pieces, board blockers, and Death Squad."""
from __future__ import annotations
import ctypes
import json
import os
from pathlib import Path
from typing import Any
import pyspiel

HERE = Path(__file__).resolve().parent
PLUGIN = HERE / "libaugment_chess_v19_native_large_effects_dev.so"
GAME_NAME = "augment_chess_v19_native_large_effects_dev"
_PLUGIN_HANDLE = None

def load_game(fen: str | None = None, piece_specs: list[dict[str, Any]] | None = None,
              authority_state: dict[str, Any] | None = None):
    global _PLUGIN_HANDLE
    if os.name == "nt":
        # Windows portable builds compile the Augment Chess registration source
        # into pyspiel.pyd itself. This keeps REGISTER_SPIEL_GAME in the same
        # module/registry as OpenSpiel instead of relying on ELF-style symbol
        # interposition from a separately loaded DLL.
        try:
            registered = set(pyspiel.registered_names())
        except Exception as exc:
            raise RuntimeError(
                "Windows pyspiel build does not expose registered game names. "
                "Rebuild the bundled OpenSpiel module with the Augment Chess source."
            ) from exc
        if GAME_NAME not in registered:
            raise RuntimeError(
                f"Native game '{GAME_NAME}' is not registered in the bundled pyspiel.pyd. "
                "The portable Windows build is incomplete."
            )
    else:
        if not PLUGIN.is_file():
            raise FileNotFoundError(f"Native plugin not found: {PLUGIN}. Run build_native_large_effects_dev.sh first.")
        # Keep the CDLL handle alive so REGISTER_SPIEL_GAME remains registered.
        _PLUGIN_HANDLE = ctypes.CDLL(str(PLUGIN), mode=ctypes.RTLD_GLOBAL)
    params = {
        "piece_specs": json.dumps(piece_specs or [], separators=(",", ":")),
        "authority_state_json": json.dumps(authority_state or {}, separators=(",", ":")),
    }
    if authority_state and piece_specs:
        raise ValueError("Use authority_state or piece_specs, not both")
    if fen is not None:
        params["fen"] = fen
    return pyspiel.load_game(GAME_NAME, params)
