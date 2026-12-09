from __future__ import annotations

import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from check_m1_epd_split import canonical_layout as split_canonical_layout
from check_m1_epd_split import check_disjoint, load_layout_families
from generate_m1_layout_books import (
    ALL_TYPES,
    canonical_layout,
    expand_rank,
    layout_fens,
    make_candidate_layout,
    mirror_placement,
    parse_engine_validation,
    validate_layout_piece_contract,
    write_book,
)


def test_legacy_repository_books_are_disjoint_layout_fixtures() -> None:
    train = ROOT / "data" / "m1_train.epd"
    ood = ROOT / "data" / "m1_validation.epd"
    train_layouts, ood_layouts = check_disjoint(train, ood)
    assert len(train_layouts) == 1
    assert len(ood_layouts) == 1
    assert train_layouts.isdisjoint(ood_layouts)


def test_legacy_books_fail_the_new_minimum_layout_coverage_gate() -> None:
    train = ROOT / "data" / "m1_train.epd"
    ood = ROOT / "data" / "m1_validation.epd"
    with pytest.raises(ValueError, match="at least 64"):
        check_disjoint(
            train,
            ood,
            min_train_layouts=64,
            min_validation_layouts=32,
        )


def test_generated_layout_has_all_piece_types_and_home_rank_pawns() -> None:
    placement = make_candidate_layout(random.Random(20261209))
    validate_layout_piece_contract(placement)

    counts = {"white": {piece: 0 for piece in ALL_TYPES},
              "black": {piece: 0 for piece in ALL_TYPES}}
    ranks = placement.split("/")
    for rank_index, rank in enumerate(ranks):
        for piece in expand_rank(rank):
            if piece is None:
                continue
            side = "white" if piece.isupper() else "black"
            counts[side][piece.lower()] += 1
            if piece.lower() in {"p", "s"}:
                assert rank_index == (6 if piece.isupper() else 1)

    assert all(count == 1 for side in counts.values() for count in side.values())
    assert sum(counts["white"].values()) == 18
    assert sum(counts["black"].values()) == 18
    assert sum(1 for piece in expand_rank(ranks[0]) if piece == "k") == 1
    assert sum(1 for piece in expand_rank(ranks[7]) if piece == "K") == 1
    assert all(
        not (piece is not None and piece.lower() == "k")
        for rank in ranks[1:7]
        for piece in expand_rank(rank)
    )


def test_generated_layout_pool_has_distinct_canonical_families() -> None:
    rng = random.Random(314159)
    layouts = [make_candidate_layout(rng) for _ in range(256)]
    canonical = {canonical_layout(layout) for layout in layouts}
    assert len(canonical) == 256


def test_layout_contract_rejects_king_outside_back_rank() -> None:
    invalid = "rnbqecha/pkzmusg1/ftl5/8/8/FTL5/PEZMUSG1/RNBQKCHA"
    with pytest.raises(ValueError, match="King must stay on its back rank"):
        validate_layout_piece_contract(invalid)


def test_book_entries_keep_four_orientation_and_side_variants_per_family() -> None:
    placement = make_candidate_layout(random.Random(17))
    fens = layout_fens(placement)
    assert len(fens) == 4
    assert [fen.split()[1] for fen in fens] == ["w", "w", "b", "b"]
    placements = [fen.split()[0] for fen in fens]
    assert placements[1] == mirror_placement(placements[0])
    assert canonical_layout(placements[0]) == split_canonical_layout(placements[0])
    assert all(canonical_layout(item) == canonical_layout(placements[0]) for item in placements)
    assert all(split_canonical_layout(item) == split_canonical_layout(placements[0]) for item in placements)


def test_generated_epd_book_contains_fen_lines_only(tmp_path: Path) -> None:
    placements = [
        make_candidate_layout(random.Random(100 + index))
        for index in range(4)
    ]
    path = tmp_path / "train.epd"
    write_book(path, placements)

    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line]
    assert len(lines) == 4 * len(placements)
    assert all(not line.startswith("#") for line in lines)
    assert all(len(line.split()) == 6 for line in lines)
    assert len(load_layout_families(path)) == len(placements)


def test_engine_legality_parser_rejects_check_and_stalemate() -> None:
    fens = [
        "rnbqkcha/pezmusg1/ftl5/8/8/FTL5/PEZMUSG1/RNBQKCHA w - - 0 1",
        "rnbqkcha/pezmusg1/ftl5/8/8/FTL5/PEZMUSG1/RNBQKCHA w - - 0 1",
        "rnbqkcha/pezmusg1/ftl5/8/8/FTL5/PEZMUSG1/RNBQKCHA w - - 0 1",
        "rnbqkcha/pezmusg1/ftl5/8/8/FTL5/PEZMUSG1/RNBQKCHA w - - 0 1",
    ]

    def engine_output(checkers: tuple[str, ...], move_lines: tuple[bool, ...]) -> str:
        chunks = []
        for fen, check, has_move in zip(fens, checkers, move_lines):
            move_block = "a1a2: 1\n" if has_move else ""
            node_count = 1 if has_move else 0
            chunks.append(
                f"Fen: {fen}\nCheckers: {check}\nChased:\n"
                f"{move_block}Nodes searched: {node_count}\n"
            )
        return "".join(chunks)

    valid = parse_engine_validation(engine_output(("", "", "", ""), (True, True, True, True)), fens)
    assert len(valid) == 1
    assert valid[0][0] is True
    assert "legal_moves=1" in valid[0][1]
    assert "signature=" in valid[0][1]

    in_check = parse_engine_validation(engine_output(("", "e4", "", ""), (True, True, True, True)), fens)
    assert in_check[0][0] is False
    assert "in check" in in_check[0][1]

    stalemate = parse_engine_validation(engine_output(("", "", "", ""), (True, False, True, True)), fens)
    assert stalemate[0][0] is False
    assert "no legal root move" in stalemate[0][1]


def test_same_layout_is_rejected_under_mirror_and_side_to_move_symmetries(tmp_path: Path) -> None:
    train = tmp_path / "train.epd"
    validation = tmp_path / "validation.epd"
    train.write_text(
        "rnbqkcha/pezmusg1/ftl5/8/8/FTL5/PEZMUSG1/RNBQKCHA w - - 0 1\n",
        encoding="utf-8",
    )
    validation.write_text(
        "ahckqbnr/1gsumzep/5ltf/8/8/5LTF/1GSUMZEP/AHCKQBNR b - - 0 1\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="share starting-layout families"):
        check_disjoint(train, validation)
