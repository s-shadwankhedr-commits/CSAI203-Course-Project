from decimal import Decimal

from src.services.money import CENT, to_money


class SplitError(ValueError):
    """Raised when a split cannot be created."""


# equal_split (FR-13)
def equal_split(total, participant_ids):
    """Divide total equally. Leftover cents go to the lowest participant IDs first,
    so the result is deterministic and always adds up to the total exactly."""
    ids = sorted(set(participant_ids))
    if not ids:
        raise SplitError("Choose at least one participant.")
    total_cents = int((total / CENT).to_integral_value())
    base, extra = divmod(total_cents, len(ids))
    shares = {}
    for position, user_id in enumerate(ids):
        cents = base + (1 if position < extra else 0)
        shares[user_id] = Decimal(cents) * CENT
    return shares


# custom_split (FR-14)
def custom_split(total, raw_amounts):
    """raw_amounts maps user_id -> text. Every share must be > 0 and the sum
    must equal the total exactly."""
    if not raw_amounts:
        raise SplitError("Choose at least one participant.")
    shares = {}
    for user_id, text in raw_amounts.items():
        amount = to_money(text)
        if amount is None or amount <= 0:
            raise SplitError("Every custom share must be a number greater than zero.")
        shares[user_id] = amount
    if sum(shares.values()) != total:
        raise SplitError("Custom shares must add up exactly to the bill total.")
    return shares
