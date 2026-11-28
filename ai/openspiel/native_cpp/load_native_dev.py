#!/usr/bin/env python3
"""Load the native base-only development Game into pyspiel."""
from __future__ import annotations

import ctypes
from pathlib import Path

import pyspiel

HERE = Path(__file__).resolve().parent
PLUGIN = HERE / "libaugment_chess_v19_native_base_dev.so"
GAME_NAME = "augment_chess_v19_native_base_dev"


def load_game(fen: str | None = None):
    if not PLUGIN.is_file():
        raise FileNotFoundError(
            f"Native plugin not found: {PLUGIN}. Run build_native_dev.sh first."
        )
    # Keep the CDLL handle alive so REGISTER_SPIEL_GAME remains registered.
    global _PLUGIN_HANDLE
    _PLUGIN_HANDLE = ctypes.CDLL(str(PLUGIN), mode=ctypes.RTLD_GLOBAL)
    params = {} if fen is None else {"fen": fen}
    return pyspiel.load_game(GAME_NAME, params)


_PLUGIN_HANDLE = None

if __name__ == "__main__":
    game = load_game()
    state = game.new_initial_state()
    print("game:", game.get_type().short_name)
    print("action cap:", game.num_distinct_actions())
    print("information-state tensor:", game.information_state_tensor_size())
    print("initial FEN:", state.to_string())
    print("legal actions:", [state.action_to_string(a) for a in state.legal_actions()])
