"""Tiny transaction ledger used for isolated coding-agent evaluations."""

import csv
import io
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable


@dataclass(frozen=True)
class Transaction:
    reference: str
    description: str
    amount: float


def round_currency(amount: float) -> str:
    """Return an amount formatted to two decimal places.

    Required contract: decimal arithmetic with ROUND_HALF_UP semantics.
    It converts the amount to Decimal, quantizes it to two decimal places
    using ROUND_HALF_UP, and returns the formatted string.
    """
    value = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{value:.2f}"


def export_transactions_csv(transactions: Iterable[Transaction]) -> str:
    """Return CSV with header reference,description,amount.

    Preserve input order. Use two-decimal currency formatting. Escape CSV
    fields according to the standard CSV rules. Return a trailing newline.
    """
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["reference", "description", "amount"])
    for transaction in transactions:
        writer.writerow(
            [transaction.reference, transaction.description, round_currency(transaction.amount)]
        )
    return buffer.getvalue()
