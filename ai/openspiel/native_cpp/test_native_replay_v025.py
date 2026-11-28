from __future__ import annotations
import json
from pathlib import Path
from load_native_large_effects_dev import load_game

HERE = Path(__file__).resolve().parent
ORACLE = HERE / "validation_evidence_v0.25" / "replay_oracle.json"

def replay_action(state):
    found = [(a, state.action_to_string(a)) for a in state.legal_actions()
             if "card_action:replay:" in state.action_to_string(a)]
    assert len(found) == 1, found
    return found[0][0]

def test_imported_v19_snapshot(data):
    before, expected = data["afterMove"], data["afterReplay"]
    authority = before["authority"]
    authority["inventories"] = {
        "white": [c for c in authority["inventories"]["white"] if c["cardId"] == "replay"],
        "black": [],
    }
    authority["effects"] = {
        "global": [],
        "colors": {"white": [x for x in authority["effects"]["colors"]["white"] if x["kind"] == "move-replay"], "black": []},
        "pieces": {}, "timed": [],
    }
    game = load_game(before["fen"], authority_state=authority)
    state = game.new_initial_state()
    state.apply_action(replay_action(state))
    assert state.to_string() == expected["fen"]
    assert not any("card_action:replay:" in state.action_to_string(a) for a in state.legal_actions())
    return state.to_string()

def test_native_generated_history(data):
    initial = data["initial"]
    game = load_game(initial["fen"], authority_state=initial["authority"])
    state = game.new_initial_state()
    for wanted in ("e2e4", "e7e5"):
        matches = [a for a in state.legal_actions() if state.action_to_string(a) == wanted]
        assert len(matches) == 1, (wanted, [state.action_to_string(a) for a in state.legal_actions()])
        state.apply_action(matches[0])
    state.apply_action(replay_action(state))
    assert state.to_string() == data["afterReplay"]["fen"]
    return state.to_string()

def main():
    data = json.loads(ORACLE.read_text())
    imported = test_imported_v19_snapshot(data)
    generated = test_native_generated_history(data)
    assert imported == generated
    print({"v19_imported_snapshot": "PASS", "native_generated_history": "PASS", "result_fen": generated, "result": "PASS"})

if __name__ == "__main__":
    main()
