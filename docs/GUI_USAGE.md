# Local Visual Position Lab

## Start

From the project root, install the package and launch the local-only server:

```bash
pip install -e .
augment-chess-gui
```

Then open `http://127.0.0.1:8765/` if the browser does not open automatically. Stop with `Ctrl+C`.

Alternative without installing the console entry point:

```bash
python -m augment_chess.gui --host 127.0.0.1 --port 8765
```

The server binds to `127.0.0.1` by default and uses the Python standard library. To intentionally expose it to a LAN, pass `--host 0.0.0.0`; do not do so on an untrusted network.

## Capabilities

- Click squares in **edit mode** to place pieces, transformed pieces, neutral cover, or erase squares.
- Set side to move, castling rights, half-move clock, absolute ply count, and turns taken by each side.
- Toggle the indexed card set for each side, mark active cards as used, and set `available_from_turn` for activation timing.
- Edit per-piece status key/value pairs and relative freeze/expiration timers without hand-editing JSON.
- Switch to **play mode** to select an own piece and destination. Active-card actions are also available in the legal action list.
- Run AI search with depth, time, node, and Top-K parameters. Best move, candidates, evaluation, PV, search depth, nodes, and speed are displayed.
- Apply the recommended action or any listed legal action; the updated state is reloaded into the board. Undo restores the previous serialized state.
- Import/export the full extended JSON state. Import preserves a supplied history; explicit setup-normalization resets that history because manual edits create a new analysis position.

## Important limitations

The GUI is an analysis front-end for the current partial engine, not the official client. The card selector lists the 19 cards indexed from the October 17, 2026 update, not the complete encyclopedia. Cards without implemented handlers are deliberately selectable for state construction but cause analysis and action generation to fail closed. Only deterministic effects implemented by the engine are applied by the **Apply acquisition-time passives** control. Arbitrary status keys can be entered, but unknown keys do not acquire game semantics merely by being added to the JSON state.

A local unit/API test verifies standard initial-position move generation and state transition. The UI has been syntax-checked and the local HTTP endpoints have been smoke-tested; it has not undergone browser-based end-to-end automation or official-client differential testing.
