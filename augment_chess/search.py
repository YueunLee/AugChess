"""Iterative alpha-beta search with transposition table and non-turn-consuming actions."""
from __future__ import annotations
from dataclasses import dataclass
from time import monotonic
from typing import Any, Optional
from .engine import (
    State, WHITE, BLACK, generate_actions, apply_action, check_terminal, opponent,
    piece_can_capture_square,
)
from .cards import assert_cards_supported

MATE = 1_000_000
INF = 2_000_000
PIECE_VALUES = {"P": 100, "N": 320, "B": 330, "R": 500, "Q": 900, "K": 0,
                "A": 850, "C": 780, "M": 250, "L": 680, "T": 500,
                "G": 370, "X": 280, "O": 250, "COVER": 0, "H": 470, "Y": 300, "F": 300}


def evaluate(state: State, adjudicate: bool = True) -> int:
    """Static score in centipawns from side-to-move perspective."""
    # Evaluation is a query: terminal adjudication may annotate ``outcome``, so probe
    # a clone to keep a caller-owned State unchanged. Search hot paths use adjudicate=False.
    term = check_terminal(state.clone()) if adjudicate else None
    if term:
        if term.get("result") == "draw":
            return 0
        winner = term.get("winner")
        return MATE if winner == state.turn else -MATE
    score = 0
    for sq, p in state.all_pieces():
        value = PIECE_VALUES.get(p.kind)
        if value is None:
            raise NotImplementedError(f"No evaluation for piece kind {p.kind!r}")
        # Small advancement bonus for pawns; centralization for non-pawn mobile pieces.
        r, c = divmod(sq, 8)
        if p.kind == "P":
            progress = (6 - r) if p.color == WHITE else (r - 1)
            value += max(0, progress) * 5
        elif p.kind in {"N", "B", "Q", "A", "C", "L", "M", "G", "O"}:
            value += int((3.5 - abs(3.5 - r) + 3.5 - abs(3.5 - c)) * 2)
        if p.kind == "K" and any(q.kind == "X" and q.color == p.color for _, q in state.all_pieces()):
            value += 180  # barrier protection is a strategic asset
        score += value if p.color == WHITE else -value if p.color == BLACK else 0
    # Valuable unused active cards are intentionally only a crude heuristic.
    for color in (WHITE, BLACK):
        for card in state.cards.get(color, []):
            cid = card.get("id")
            if not card.get("used", False):
                bonus = {"blizzard": 65, "ice-king": 65, "barrier": 55, "transfer_tower": 45, "transmission-tower": 45,
                         "man": 30, "archbishop": 35, "chancellor": 35,
                         "blockade": 40, "seal": 45}.get(cid, 0)
                score += bonus if color == WHITE else -bonus
    # Directly capturable king is a near-forcing tactical threat (king capture itself
    # is already represented as a terminal successor and sorted first).
    king_positions = state.locate_kings()
    for color in (WHITE, BLACK):
        ksq = king_positions[color]
        if ksq is None:
            continue
        threatened = False
        enemy = opponent(color)
        for src, p in state.all_pieces(enemy):
            if piece_can_capture_square(state, src, ksq):
                threatened = True
                break
        if threatened:
            score += -250 if color == WHITE else 250
    return score if state.turn == WHITE else -score


@dataclass
class TTEntry:
    depth: int
    score: int
    flag: str
    best_action: Optional[dict[str, Any]]
    generation: int
    repetition_context_key: str


class SearchAbort(Exception):
    pass


class Searcher:
    def __init__(self) -> None:
        self.tt: dict[str, TTEntry] = {}
        self.nodes = 0
        self.qnodes = 0
        self.deadline: Optional[float] = None
        self.node_limit: Optional[int] = None
        self.generation = 0
        self.killers: dict[int, list[dict[str, Any]]] = {}

    def _check_limits(self) -> None:
        if self.node_limit is not None and self.nodes + self.qnodes >= self.node_limit:
            raise SearchAbort
        if self.deadline is not None and monotonic() >= self.deadline:
            raise SearchAbort

    @staticmethod
    def _score_to_tt(score: int, ply: int) -> int:
        """Normalize mate distance before storing a transposition score."""
        if score >= MATE - 10_000:
            return score + ply
        if score <= -MATE + 10_000:
            return score - ply
        return score

    @staticmethod
    def _score_from_tt(score: int, ply: int) -> int:
        """Restore mate distance at the current node's ply."""
        if score >= MATE - 10_000:
            return score - ply
        if score <= -MATE + 10_000:
            return score + ply
        return score

    def _terminal_score(self, s: State, ply: int) -> Optional[int]:
        # Search nodes are created through the transition function, which records their
        # current position key as history[-1]. Avoid a second key computation here.
        current_key = s.history[-1] if s.history else None
        result = check_terminal(s, check_no_actions=False, _current_key=current_key)
        if result is None:
            return None
        if result.get("result") == "draw":
            return 0
        return (MATE - ply) if result.get("winner") == s.turn else (-MATE + ply)

    def _ordered(self, s: State, actions: list[dict[str, Any]], preferred: Optional[dict[str, Any]], ply: int) -> list[dict[str, Any]]:
        killer_actions = self.killers.get(ply, [])
        def score(a: dict[str, Any]) -> int:
            if preferred is not None and a == preferred:
                return 10**9
            if a.get("type") == "move":
                target = s.piece_at(a["to"])
                src = s.piece_at(a["from"])
                if target and target.kind == "K": return 900_000
                val = 0
                if target:
                    val += 100_000 + 10 * PIECE_VALUES.get(target.kind, 0) - PIECE_VALUES.get(src.kind if src else "P", 100)
                if a.get("special") == "castle": val += 500
                if a in killer_actions: val += 20_000
                if a.get("promotion"): val += 80_000 + PIECE_VALUES[a["promotion"]]
                return val
            if a.get("type") == "use_card":
                # Cheap tactical ordering; card usage that blocks or transforms can matter early.
                return 300 + {"barrier": 100, "blockade": 90, "blizzard": 80, "ice-king": 80,
                              "seal": 70, "transfer_tower": 30, "transmission-tower": 30}.get(a.get("card_id"), 0)
            return 0
        return sorted(actions, key=score, reverse=True)

    def _search_root_action(
        self, state: State, action: dict[str, Any], depth: int, alpha: int, beta: int
    ) -> tuple[int, list[dict[str, Any]]]:
        """Search one root action in root-player score coordinates.

        The window is negated only when the action passes the turn to the opponent.
        Same-player active-card actions keep the score perspective and nominal depth.
        """
        child = apply_action(state, action, validate_cards=False, check_no_actions=False)
        if child.turn == state.turn:
            return self._alphabeta(child, depth, alpha, beta, 0)
        child_score, child_pv = self._alphabeta(child, depth - 1, -beta, -alpha, 1)
        return -child_score, child_pv

    def _alphabeta(self, s: State, depth: int, alpha: int, beta: int, ply: int) -> tuple[int, list[dict[str, Any]]]:
        self._check_limits()
        self.nodes += 1
        terminal = self._terminal_score(s, ply)
        if terminal is not None:
            return terminal, []
        if depth <= 0:
            return self._quiescence(s, alpha, beta, ply, qdepth=3), []

        key = s.transposition_key(
            current_position_key=s.history[-1] if s.history else None, include_history=False
        )
        original_alpha = alpha
        original_beta = beta
        entry = self.tt.get(key)
        preferred = None
        repetition_context = None
        if entry:
            preferred = entry.best_action
            repetition_context = s.repetition_context_key()
            # The same board reached through a different repetition history can have a
            # different draw outcome. Reuse the TT move for ordering, but reuse a score
            # only when the path-dependent draw context agrees exactly.
            if entry.depth >= depth and entry.repetition_context_key == repetition_context:
                tt_score = self._score_from_tt(entry.score, ply)
                if entry.flag == "exact":
                    return tt_score, [entry.best_action] if entry.best_action else []
                if entry.flag == "lower": alpha = max(alpha, tt_score)
                elif entry.flag == "upper": beta = min(beta, tt_score)
                if alpha >= beta:
                    return tt_score, [entry.best_action] if entry.best_action else []

        actions = generate_actions(s, validate_cards=False, respect_terminal=False)
        if not actions:
            return -MATE + ply, []
        actions = self._ordered(s, actions, preferred, ply)
        best_score = -INF
        best_action = None
        best_pv: list[dict[str, Any]] = []
        first_child = True
        for action in actions:
            child = apply_action(s, action, validate_cards=False, check_no_actions=False)
            if child.turn == s.turn:
                # Same player continues after an active card. PVS probes subsequent
                # siblings with a null window and re-searches any alpha-improving result.
                if first_child:
                    score, child_pv = self._alphabeta(child, depth, alpha, beta, ply)
                else:
                    score, child_pv = self._alphabeta(child, depth, alpha, min(beta, alpha + 1), ply)
                    if alpha < score < beta:
                        score, child_pv = self._alphabeta(child, depth, alpha, beta, ply)
            else:
                if first_child:
                    child_score, child_pv = self._alphabeta(child, depth - 1, -beta, -alpha, ply + 1)
                    score = -child_score
                else:
                    child_score, child_pv = self._alphabeta(
                        child, depth - 1, -alpha - 1, -alpha, ply + 1
                    )
                    score = -child_score
                    if alpha < score < beta:
                        child_score, child_pv = self._alphabeta(
                            child, depth - 1, -beta, -alpha, ply + 1
                        )
                        score = -child_score
            first_child = False
            if score > best_score:
                best_score, best_action = score, action
                best_pv = [action] + child_pv
            alpha = max(alpha, best_score)
            if alpha >= beta:
                if action.get("type") == "move" and not s.piece_at(action["to"]):
                    klist = self.killers.setdefault(ply, [])
                    if action not in klist:
                        klist.insert(0, action)
                        del klist[2:]
                break
        flag = "upper" if best_score <= original_alpha else "lower" if best_score >= original_beta else "exact"
        if repetition_context is None:
            repetition_context = s.repetition_context_key()
        self.tt[key] = TTEntry(
            depth, self._score_to_tt(best_score, ply), flag, best_action,
            self.generation, repetition_context
        )
        return best_score, best_pv

    def _quiescence(self, s: State, alpha: int, beta: int, ply: int, qdepth: int) -> int:
        self._check_limits()
        self.qnodes += 1
        terminal = self._terminal_score(s, ply)
        if terminal is not None:
            return terminal
        actions = generate_actions(s, validate_cards=False, respect_terminal=False)
        if not actions:
            return -MATE + ply
        stand_pat = evaluate(s, adjudicate=False)
        if qdepth <= 0:
            return stand_pat
        if stand_pat >= beta:
            return stand_pat
        alpha = max(alpha, stand_pat)
        noisy = []
        for a in actions:
            if a.get("type") == "use_card":
                # Card actions can immediately alter king safety, piece movement, or
                # terminal conditions even when no ordinary capture is present.
                noisy.append(a)
            elif a.get("type") == "move":
                target = s.piece_at(a["to"])
                if target is not None or a.get("promotion"):
                    noisy.append(a)
        for action in self._ordered(s, noisy, None, ply):
            child = apply_action(s, action, validate_cards=False, check_no_actions=False)
            if child.turn == s.turn:
                score = self._quiescence(child, alpha, beta, ply, qdepth - 1)
            else:
                score = -self._quiescence(child, -beta, -alpha, ply + 1, qdepth - 1)
            if score >= beta:
                return score
            alpha = max(alpha, score)
        return alpha

    def search(self, state: State, depth: int = 4, time_limit: Optional[float] = None,
               node_limit: Optional[int] = None, top_k: int = 5) -> dict[str, Any]:
        """Analyze one resolved board+cards state without mutating the caller's state.

        ``depth`` counts completed turn changes. Non-turn-consuming card actions are
        searched at the same nominal depth; every supported active card is single-use,
        so such same-player action chains are finite.
        """
        assert_cards_supported(state)
        state = state.clone()
        # An analysis snapshot may omit historical occurrences. Ensure the current
        # position is the final history entry so draw checks and TT keys share one key.
        # A State object may have had its mutable history edited by caller code. Rebuild
        # the derived context cache once at the API boundary, then keep it incremental.
        state.reset_history_context_cache()
        root_key = state.position_key()
        if not state.history or state.history[-1] != root_key:
            state.append_history(root_key)
        self.nodes = self.qnodes = 0
        self.deadline = monotonic() + max(0.0, time_limit) if time_limit is not None else None
        self.node_limit = max(0, node_limit) if node_limit is not None else None
        self.generation += 1
        start = monotonic()
        target_depth = max(1, int(depth))
        top_k = max(1, int(top_k))

        # Explicit card state is checked before search; the root action list is the
        # canonical user-facing set of choices for this exact input state.
        terminal = check_terminal(state, check_no_actions=False)
        if terminal is not None:
            score = evaluate(state)
            elapsed = monotonic() - start
            return {
                "best_action": None, "legal_actions": [], "legal_action_count": 0,
                "score_cp": score, "evaluation_cp": score,
                "evaluation_perspective": state.turn, "depth": 0,
                "nodes": 0, "qnodes": 0, "total_nodes": 0,
                "elapsed_seconds": round(elapsed, 6), "nodes_per_second": 0,
                "total_nodes_per_second": 0, "principal_variation": [],
                "top_candidates": [], "outcome": terminal,
                "transposition_table_entries": len(self.tt), "status": "terminal",
            }

        evaluation_cp = evaluate(state, adjudicate=False)
        root_actions = generate_actions(state, validate_cards=False, respect_terminal=False)
        legal_actions = list(root_actions)
        if not root_actions:
            outcome = {"result": "win", "winner": opponent(state.turn), "reason": "no_legal_actions"}
            return {
                "best_action": None, "legal_actions": [], "legal_action_count": 0,
                "score_cp": -MATE, "evaluation_cp": -MATE,
                "evaluation_perspective": state.turn, "depth": 0,
                "nodes": 0, "qnodes": 0, "total_nodes": 0,
                "elapsed_seconds": round(monotonic() - start, 6),
                "nodes_per_second": 0, "total_nodes_per_second": 0,
                "principal_variation": [], "top_candidates": [],
                "outcome": outcome, "transposition_table_entries": len(self.tt),
                "status": "terminal",
            }

        root_actions = self._ordered(state, root_actions, None, 0)
        # The first legal action is a safe fallback even if the time/node budget is zero.
        fallback = root_actions[0]
        fallback_child = apply_action(state, fallback, validate_cards=False, check_no_actions=False)
        fallback_terminal = self._terminal_score(
            fallback_child, 1 if fallback_child.turn != state.turn else 0
        )
        if fallback_terminal is not None:
            best_score = fallback_terminal if fallback_child.turn == state.turn else -fallback_terminal
        else:
            child_eval = evaluate(fallback_child, adjudicate=False)
            best_score = child_eval if fallback_child.turn == state.turn else -child_eval
        best_pv = [fallback]
        candidates: list[dict[str, Any]] = [{"action": fallback, "score_cp": best_score, "pv": [fallback]}]
        completed_depth = 0

        for current_depth in range(1, target_depth + 1):
            current_candidates: list[dict[str, Any]] = []
            try:
                root_alpha = -INF
                for index, action in enumerate(root_actions):
                    self._check_limits()
                    if index == 0:
                        score, pv_tail = self._search_root_action(
                            state, action, current_depth, -INF, INF
                        )
                        exact = True
                    else:
                        # Principal-variation search: first probe whether this action can
                        # improve the best exact root score, then widen only when needed.
                        score, pv_tail = self._search_root_action(
                            state, action, current_depth, root_alpha, min(INF, root_alpha + 1)
                        )
                        exact = False
                        if score > root_alpha:
                            score, pv_tail = self._search_root_action(
                                state, action, current_depth, root_alpha, INF
                            )
                            exact = True
                    current_candidates.append({
                        "action": action, "score_cp": score,
                        "pv": [action] + pv_tail, "_exact": exact,
                    })
                    if exact:
                        root_alpha = max(root_alpha, score)

                # PVS fail-low scores are upper bounds, not necessarily exact evaluations.
                # Certify Top-K by repeatedly re-searching the largest remaining bound
                # until no unresolved candidate can outrank the K-th exact candidate.
                exact_target = min(top_k, len(current_candidates))
                while True:
                    exact_rows = [row for row in current_candidates if row["_exact"]]
                    unresolved = [row for row in current_candidates if not row["_exact"]]
                    if not unresolved:
                        break
                    if len(exact_rows) >= exact_target:
                        exact_scores = sorted((row["score_cp"] for row in exact_rows), reverse=True)
                        kth_score = exact_scores[exact_target - 1]
                        best_unresolved_bound = max(row["score_cp"] for row in unresolved)
                        if best_unresolved_bound < kth_score:
                            break
                    candidate = max(unresolved, key=lambda row: row["score_cp"])
                    exact_score, exact_tail = self._search_root_action(
                        state, candidate["action"], current_depth, -INF, INF
                    )
                    candidate["score_cp"] = exact_score
                    candidate["pv"] = [candidate["action"]] + exact_tail
                    candidate["_exact"] = True

                current_candidates.sort(key=lambda row: row["score_cp"], reverse=True)
                candidates = current_candidates
                best_score = candidates[0]["score_cp"]
                best_pv = candidates[0]["pv"]
                completed_depth = current_depth
                # Reuse the completed iteration's ordering on the next iteration.
                root_actions = [row["action"] for row in candidates]
            except SearchAbort:
                # Discard a partial iteration, including unfinished Top-K certification.
                break

        elapsed = monotonic() - start
        return {
            "best_action": best_pv[0] if best_pv else None,
            "legal_actions": legal_actions, "legal_action_count": len(legal_actions),
            "score_cp": best_score, "evaluation_cp": evaluation_cp,
            "evaluation_perspective": state.turn, "depth": completed_depth,
            "nodes": self.nodes, "qnodes": self.qnodes,
            "total_nodes": self.nodes + self.qnodes,
            "elapsed_seconds": round(elapsed, 6),
            "nodes_per_second": int(self.nodes / elapsed) if elapsed > 0 else 0,
            "total_nodes_per_second": int((self.nodes + self.qnodes) / elapsed) if elapsed > 0 else 0,
            "principal_variation": best_pv,
            "top_candidates": [
                {"action": x["action"], "score_cp": x["score_cp"], "pv": x["pv"]}
                for x in candidates[:top_k]
            ],
            "transposition_table_entries": len(self.tt),
            "status": "complete" if completed_depth >= target_depth else "limited_or_partial",
        }
