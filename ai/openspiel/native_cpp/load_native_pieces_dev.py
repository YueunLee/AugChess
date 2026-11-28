"""Compatibility loader for legacy variant-piece tests.

The v0.3+ implementation is registered under the consolidated
`augment_chess_v19_native_large_effects_dev` Game type. Keep the legacy Python
entry point so existing variant-piece tests can reuse the current plugin.
"""
from __future__ import annotations

from load_native_large_effects_dev import load_game

__all__ = ["load_game"]
