#!/usr/bin/env python3
"""Analyze Stage 0 PackedSfenValue files and extract representative FENs.

Stage 0 uses 72-byte records: 64-byte packed SFEN followed by score (int16),
best move (uint16), game ply (uint16), result (int8), and padding (uint8).
The packed board uses the Stage 0 pieceIndex order from the generated trainer
schema. This script also verifies that Stage 0 has no pocket pieces.
"""
from __future__ import annotations

import argparse
import collections
import json
import random
import statistics
import struct
from pathlib import Path

PIECE_NAMES = (
    "Pawn", "Knight", "Bishop", "Rook", "Queen",
    "Alfil", "Archbishop", "Chancellor", "Amazon", "Commoner",
    "Fanatic", "Alibaba", "Camel", "Grasshopper", "Lobster",
)
PIECE_CHARS = ("p", "n", "b", "r", "q", "a", "h", "c", "z", "u", "y", "x", "m", "g", "l")
KING_ID = 15
RECORD_BYTES = 72


class BitReader:
    def __init__(self, data: bytes):
        self.data = data
        self.bit = 0

    def read(self, count: int) -> int:
        value = 0
        for index in range(count):
            if self.bit >= len(self.data) * 8:
                raise ValueError("Packed-SFEN bitstream overflow")
            value |= ((self.data[self.bit >> 3] >> (self.bit & 7)) & 1) << index
            self.bit += 1
        return value


def square_name(square: int) -> str:
    return chr(ord("a") + square % 8) + str(1 + square // 8)


def decode_record(record: bytes) -> dict:
    if len(record) != RECORD_BYTES:
        raise ValueError(f"Expected a {RECORD_BYTES}-byte record, got {len(record)}")
    reader = BitReader(record[:64])
    side_to_move = reader.read(1)
    white_king, black_king = reader.read(7), reader.read(7)
    if white_king >= 64 or black_king >= 64 or white_king == black_king:
        raise ValueError(f"Invalid king squares: {white_king}, {black_king}")

    board = [None] * 64
    board[white_king] = (KING_ID, 0)
    board[black_king] = (KING_ID, 1)
    for square in range(63, -1, -1):
        if square in (white_king, black_king):
            continue
        if reader.read(1):
            piece_type = reader.read(4)
            color = reader.read(1)
            if piece_type >= len(PIECE_NAMES):
                raise ValueError(f"Invalid Stage 0 piece id {piece_type}")
            board[square] = (piece_type, color)

    # The packed format stores a count field for every configured piece type,
    # including the NNUE king. Stage 0 has no pockets, so all 32 values are 0.
    pocket_counts = [reader.read(5) for _ in range(2 * (len(PIECE_NAMES) + 1))]
    if any(pocket_counts):
        raise ValueError("Stage 0 record unexpectedly contains pocket pieces")

    castling = reader.read(4)
    ep_square = reader.read(7) if reader.read(1) else None
    if ep_square is not None and ep_square >= 64:
        raise ValueError(f"Invalid en-passant square {ep_square}")
    rule50 = reader.read(6)
    fullmove = reader.read(8) | (reader.read(8) << 8)
    rule50 |= reader.read(1) << 6
    fullmove = max(1, fullmove)

    score = struct.unpack_from("<h", record, 64)[0]
    best_move = struct.unpack_from("<H", record, 66)[0]
    game_ply = struct.unpack_from("<H", record, 68)[0]
    result = struct.unpack_from("<b", record, 70)[0]
    if result not in (-1, 0, 1):
        raise ValueError(f"Invalid game result {result}")

    piece_count = sum(piece is not None for piece in board)
    if piece_count < 2 or piece_count > 32:
        raise ValueError(f"Invalid board piece count {piece_count}")

    # Deliberately omit rule50/fullmove counters from the board-position key.
    key = (side_to_move, castling, ep_square, tuple(board))
    return {
        "board": board,
        "side_to_move": side_to_move,
        "castling": castling,
        "ep_square": ep_square,
        "rule50": rule50,
        "fullmove": fullmove,
        "score": score,
        "best_move": best_move,
        "game_ply": game_ply,
        "result": result,
        "piece_count": piece_count,
        "key": key,
    }


def to_fen(position: dict) -> str:
    board = position["board"]
    ranks = []
    for rank in range(7, -1, -1):
        row = []
        empty = 0
        for file_index in range(8):
            piece = board[rank * 8 + file_index]
            if piece is None:
                empty += 1
                continue
            if empty:
                row.append(str(empty))
                empty = 0
            piece_type, color = piece
            char = "k" if piece_type == KING_ID else PIECE_CHARS[piece_type]
            row.append(char.upper() if color == 0 else char)
        if empty:
            row.append(str(empty))
        ranks.append("".join(row))

    castle_chars = "KQkq"
    castling = "".join(char for bit, char in enumerate(castle_chars)
                       if position["castling"] & (1 << bit)) or "-"
    ep = square_name(position["ep_square"]) if position["ep_square"] is not None else "-"
    active = "w" if position["side_to_move"] == 0 else "b"
    return f"{'/'.join(ranks)} {active} {castling} {ep} {position['rule50']} {position['fullmove']}"


def summarize_file(path: Path, fen_candidates: list[tuple], rng: random.Random) -> tuple[dict, dict]:
    byte_count = path.stat().st_size
    if byte_count % RECORD_BYTES:
        raise ValueError(f"{path}: {byte_count} bytes is not divisible by {RECORD_BYTES}")

    piece_count_hist = collections.Counter()
    type_presence = collections.Counter()
    type_instances = collections.Counter()
    result_counts = collections.Counter()
    scores: list[int] = []
    game_plies: list[int] = []
    position_best_moves = {}
    unique_positions = set()
    position_count = 0

    with path.open("rb") as stream:
        while record := stream.read(RECORD_BYTES):
            position = decode_record(record)
            position_count += 1
            unique_positions.add(position["key"])
            piece_count_hist[position["piece_count"]] += 1
            local_counts = collections.Counter(
                piece[0] for piece in position["board"]
                if piece is not None and piece[0] != KING_ID
            )
            type_presence.update(local_counts.keys())
            type_instances.update(local_counts)
            scores.append(position["score"])
            position_best_moves.setdefault(
                position["key"],
                {
                    "score": position["score"],
                    "best_move": position["best_move"],
                    "result": position["result"],
                },
            )
            result_counts[position["result"]] += 1
            game_plies.append(position["game_ply"])

            if path.parent.name.endswith("_n4"):
                fen_candidates.append((position["key"], to_fen(position)))

    sorted_scores = sorted(scores)
    quantile = lambda probability: sorted_scores[
        int(round(probability * (len(sorted_scores) - 1)))
    ]
    summary = {
        "file": str(path),
        "positions": position_count,
        "unique_positions": len(unique_positions),
        "unique_ratio": len(unique_positions) / position_count,
        "duplicate_ratio": 1.0 - len(unique_positions) / position_count,
        "piece_count_histogram": dict(sorted(piece_count_hist.items())),
        "piece_type_presence_pct": {
            PIECE_NAMES[index]: 100.0 * type_presence[index] / position_count
            for index in range(len(PIECE_NAMES))
        },
        "piece_type_instances_per_position": {
            PIECE_NAMES[index]: type_instances[index] / position_count
            for index in range(len(PIECE_NAMES))
        },
        "unique_position_bestmove_pairs": len({
            (key, value["best_move"]) for key, value in position_best_moves.items()
        }),
        "score_mean_cp": statistics.fmean(scores),
        "score_std_cp": statistics.pstdev(scores),
        "score_q05_cp": quantile(0.05),
        "score_q25_cp": quantile(0.25),
        "score_median_cp": quantile(0.50),
        "score_q75_cp": quantile(0.75),
        "score_q95_cp": quantile(0.95),
        "result_pct": {
            str(value): 100.0 * result_counts[value] / position_count
            for value in (-1, 0, 1)
        },
        "mean_game_ply": statistics.fmean(game_plies),
    }
    return summary, position_best_moves


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--sample-count", type=int, default=128)
    args = parser.parse_args()
    if args.sample_count <= 0:
        parser.error("--sample-count must be positive")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20261214)
    fen_candidates: list[tuple] = []
    trials = {}
    position_maps = {}

    for pair in range(1, 4):
        for count in (4, 2):
            name = f"multipv_pair{pair}_n{count}"
            binary = args.run_dir / name / "positions.bin"
            if not binary.is_file():
                raise FileNotFoundError(binary)
            summary, position_map = summarize_file(binary, fen_candidates, rng)
            trials[name] = summary
            position_maps[name] = position_map

    paired = []
    for pair in range(1, 4):
        four = trials[f"multipv_pair{pair}_n4"]
        two = trials[f"multipv_pair{pair}_n2"]
        four_positions = position_maps[f"multipv_pair{pair}_n4"]
        two_positions = position_maps[f"multipv_pair{pair}_n2"]
        common_keys = set(four_positions) & set(two_positions)
        bestmove_agreements = [
            four_positions[key]["best_move"] == two_positions[key]["best_move"]
            for key in common_keys
        ]
        score_abs_deltas = [
            abs(four_positions[key]["score"] - two_positions[key]["score"])
            for key in common_keys
        ]
        result_agreements = [
            four_positions[key]["result"] == two_positions[key]["result"]
            for key in common_keys
        ]
        four_presence = four["piece_type_presence_pct"]
        two_presence = two["piece_type_presence_pct"]
        four_result = four["result_pct"]
        two_result = two["result_pct"]
        four_piece_counts = four["piece_count_histogram"]
        two_piece_counts = two["piece_count_histogram"]

        piece_count_tv = 0.5 * sum(
            abs(
                four_piece_counts.get(key, 0) / four["positions"]
                - two_piece_counts.get(key, 0) / two["positions"]
            )
            for key in set(four_piece_counts) | set(two_piece_counts)
        )
        result_tv_pp = 0.5 * sum(
            abs(four_result[str(value)] - two_result[str(value)])
            for value in (-1, 0, 1)
        )
        type_presence_mae_pp = statistics.fmean(
            abs(four_presence[name] - two_presence[name])
            for name in PIECE_NAMES
        )
        paired.append({
            "pair": pair,
            "unique_ratio_n4": four["unique_ratio"],
            "unique_ratio_n2": two["unique_ratio"],
            "piece_count_total_variation": piece_count_tv,
            "result_total_variation_pp": result_tv_pp,
            "type_presence_mae_pp": type_presence_mae_pp,
            "common_unique_positions": len(common_keys),
            "common_position_bestmove_agreement_pct": (
                100.0 * statistics.fmean(bestmove_agreements)
                if bestmove_agreements else None
            ),
            "common_position_score_mae_cp": (
                statistics.fmean(score_abs_deltas) if score_abs_deltas else None
            ),
            "common_position_result_agreement_pct": (
                100.0 * statistics.fmean(result_agreements)
                if result_agreements else None
            ),
            "score_mean_delta_n2_minus_n4": (
                two["score_mean_cp"] - four["score_mean_cp"]
            ),
            "score_std_delta_n2_minus_n4": (
                two["score_std_cp"] - four["score_std_cp"]
            ),
            "score_q05_delta_n2_minus_n4": (
                two["score_q05_cp"] - four["score_q05_cp"]
            ),
            "score_q95_delta_n2_minus_n4": (
                two["score_q95_cp"] - four["score_q95_cp"]
            ),
            "mean_game_ply_delta_n2_minus_n4": (
                two["mean_game_ply"] - four["mean_game_ply"]
            ),
        })

    unique_fens = {}
    for key, fen in fen_candidates:
        unique_fens.setdefault(key, fen)
    sample = list(unique_fens.values())
    rng.shuffle(sample)
    sample = sample[:args.sample_count]
    if not sample:
        raise RuntimeError("No positions were decoded from the MultiPV 4 files")

    fen_file = args.output_dir / "fixed_positions.fen"
    fen_file.write_text("\n".join(sample) + "\n", encoding="utf-8")
    summary = {
        "source_run_dir": str(args.run_dir),
        "trials": trials,
        "paired_comparisons": paired,
        "mean_unique_ratio_n4": statistics.fmean(
            trials[f"multipv_pair{pair}_n4"]["unique_ratio"]
            for pair in range(1, 4)
        ),
        "mean_unique_ratio_n2": statistics.fmean(
            trials[f"multipv_pair{pair}_n2"]["unique_ratio"]
            for pair in range(1, 4)
        ),
        "fixed_position_sample_count": len(sample),
        "fixed_position_file": str(fen_file),
    }
    output_json = args.output_dir / "data_quality.json"
    output_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"[data-quality] report={output_json}")
    print(f"[data-quality] fixed positions={fen_file} ({len(sample)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
