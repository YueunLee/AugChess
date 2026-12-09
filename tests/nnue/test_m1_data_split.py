from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from check_m1_epd_split import check_disjoint  # noqa: E402


def test_repository_m1_train_and_validation_books_are_layout_disjoint() -> None:
    train = ROOT / "data" / "m1_train.epd"
    validation = ROOT / "data" / "m1_validation.epd"
    train_layouts, validation_layouts = check_disjoint(train, validation)
    assert train_layouts
    assert validation_layouts
    assert train_layouts.isdisjoint(validation_layouts)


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
