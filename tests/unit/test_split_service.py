"""FR-13 equal split and FR-14 custom split (pure functions)."""
from decimal import Decimal

import pytest

from src.services.split_service import SplitError, custom_split, equal_split


def test_fr13_equal_split_exact():
    assert equal_split(Decimal("600.00"), [3, 1, 2]) == {
        1: Decimal("200.00"), 2: Decimal("200.00"), 3: Decimal("200.00")}


def test_fr13_remainder_cents_go_to_lowest_ids_and_sum_matches():
    shares = equal_split(Decimal("100.00"), [9, 4, 7])
    assert shares == {4: Decimal("33.34"), 7: Decimal("33.33"), 9: Decimal("33.33")}
    assert sum(shares.values()) == Decimal("100.00")
    assert equal_split(Decimal("100.00"), [7, 9, 4]) == shares   # same result in any input order


def test_fr13_no_participants_rejected():
    with pytest.raises(SplitError):
        equal_split(Decimal("10.00"), [])


def test_fr14_custom_split_accepts_exact_total_and_rejects_wrong_total():
    assert custom_split(Decimal("500.00"), {1: "200", 2: "300"}) == {
        1: Decimal("200.00"), 2: Decimal("300.00")}
    with pytest.raises(SplitError):
        custom_split(Decimal("500.00"), {1: "200", 2: "250"})   # sums to 450
    with pytest.raises(SplitError):
        custom_split(Decimal("500.00"), {1: "500", 2: "0"})     # zero share
