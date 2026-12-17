"""Tiny transaction ledger used for isolated coding-agent evaluations."""

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Transaction:
    reference: str
    description: str
    amount: float


def round_currency(amount: float) -> str:
    """Return an amount formatted to two decimal places.

    Required contract: decimal arithmetic with ROUND_HALF_UP semantics.
    The current implementation is intentionally incorrect for some values.
    """
    return f"{round(amount, 2):.2f}"


def export_transactions_csv(transactions: Iterable[Transaction]) -> str:
    """Return CSV with header reference,description,amount.

    Preserve input order. Use two-decimal currency formatting. Escape CSV
    fields according to the standard CSV rules. Return a trailing newline.
    """
    raise NotImplementedError("CSV export is a benchmark feature task")
