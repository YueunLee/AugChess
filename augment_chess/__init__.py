"""Independent single-state Augment Chess analysis engine."""
from .engine import (
    State, Piece, initial_state, state_from_dict, parse_fen, generate_actions,
    apply_action, check_terminal, validate_state,
)
from .search import Searcher, evaluate


def analyze_state(state_or_dict, *, depth=4, time_limit=2.0, node_limit=None, top_k=5):
    """State-in/best-move-out convenience API. Accepts a State or state JSON mapping."""
    state = state_or_dict if isinstance(state_or_dict, State) else state_from_dict(state_or_dict)
    return Searcher().search(state, depth=depth, time_limit=time_limit,
                             node_limit=node_limit, top_k=top_k)


__all__ = [
    "State", "Piece", "initial_state", "state_from_dict", "parse_fen",
    "generate_actions", "apply_action", "check_terminal", "validate_state",
    "Searcher", "evaluate", "analyze_state",
]
