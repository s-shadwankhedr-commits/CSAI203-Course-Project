"""Splitting a bill between members.

Strategy pattern (Bonus 1D): every split type is a class with the same split()
method, and get_strategy() picks one by name. A new split type (for example
"by percentage") is a new class plus one entry in STRATEGIES; the controller
and group_service stay unchanged.
"""
from abc import ABC, abstractmethod
from decimal import Decimal

from src.models.shared_expense import SPLIT_CUSTOM, SPLIT_EQUAL
from src.services.money import CENT, to_money


class SplitError(ValueError):
    """Raised when a split cannot be created."""


class SplitStrategy(ABC):
    name = ""

    @abstractmethod
    def split(self, total, inputs):
        """inputs maps user_id -> the raw text typed for that member.
        Returns {user_id: Decimal share} that adds up to total exactly."""


class EqualSplitStrategy(SplitStrategy):
    """FR-13: divide equally. Leftover cents go to the lowest user IDs first,
    so the result is deterministic and always adds up to the total exactly."""
    name = SPLIT_EQUAL

    def split(self, total, inputs):
        ids = sorted(set(inputs))
        if not ids:
            raise SplitError("Choose at least one participant.")
        total_cents = int((total / CENT).to_integral_value())
        base, extra = divmod(total_cents, len(ids))
        shares = {}
        for position, user_id in enumerate(ids):
            cents = base + (1 if position < extra else 0)
            shares[user_id] = Decimal(cents) * CENT
        return shares


class CustomSplitStrategy(SplitStrategy):
    """FR-14: every share must be > 0 and the sum must equal the total."""
    name = SPLIT_CUSTOM

    def split(self, total, inputs):
        if not inputs:
            raise SplitError("Choose at least one participant.")
        shares = {}
        for user_id, text in inputs.items():
            amount = to_money(text)
            if amount is None or amount <= 0:
                raise SplitError("Every custom share must be a number greater than zero.")
            shares[user_id] = amount
        if sum(shares.values()) != total:
            raise SplitError("Custom shares must add up exactly to the bill total.")
        return shares


STRATEGIES = {strategy.name: strategy for strategy in (EqualSplitStrategy(), CustomSplitStrategy())}


# get_strategy
def get_strategy(split_type):
    try:
        return STRATEGIES[split_type]
    except KeyError:
        raise SplitError("Choose a valid split type.")


# equal_split / custom_split keep the original function API
def equal_split(total, participant_ids):
    return STRATEGIES[SPLIT_EQUAL].split(total, {uid: "" for uid in participant_ids})


def custom_split(total, raw_amounts):
    return STRATEGIES[SPLIT_CUSTOM].split(total, raw_amounts)
