from __future__ import annotations
from load_native_large_effects_dev import load_game

def main() -> None:
    game = load_game()
    state = game.new_initial_state()
    assert not state.is_terminal()
    assert not state.is_chance_node()
    assert state.current_player() == 0
    assert len(state.legal_actions()) == 20
    obs_size = game.observation_tensor_size()
    info_size = game.information_state_tensor_size()
    assert obs_size == 36309, obs_size
    assert info_size == 36309, info_size
    assert len(state.observation_tensor()) == obs_size
    assert len(state.information_state_tensor(state.current_player())) == info_size
    clone = state.clone()
    assert clone.to_string() == state.to_string()
    assert clone.legal_actions() == state.legal_actions()
    print({
        "game": game.get_type().short_name,
        "initial_legal_actions": len(state.legal_actions()),
        "observation_tensor_size": obs_size,
        "information_state_tensor_size": info_size,
        "clone": "PASS",
        "result": "PASS",
    })

if __name__ == "__main__":
    main()
