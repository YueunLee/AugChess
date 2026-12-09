from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from check_m1_epd_split import canonical_layout, check_disjoint, load_layout_families  # noqa: E402


def test_repository_train_and_ood_books_are_one_disjoint_layout_family_each() -> None:
    train = ROOT / "data" / "m1_train.epd"
    ood = ROOT / "data" / "m1_validation.epd"
    train_layouts, ood_layouts = check_disjoint(train, ood)

    # The four EPD lines in each book encode one canonical family:
    # base layout, horizontal reflection, and both sides to move.
    assert len(train_layouts) == 1
    assert len(ood_layouts) == 1
    assert train_layouts.isdisjoint(ood_layouts)


def test_training_book_contains_the_variant_default_start_layout() -> None:
    train = ROOT / "data" / "m1_train.epd"
    variant_ini = ROOT / "variants" / "augmentchess_m1_nnue.ini"

    match = re.search(
        r"(?m)^\\s*startFen\\s*=\\s*(\\S+)",
        variant_ini.read_text(encoding="utf-8"),
    )
    assert match is not None, "M1 Variant INI must declare startFen"

    default_placement = match.group(1).split()[0]
    assert canonical_layout(default_placement) in load_layout_families(train)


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
