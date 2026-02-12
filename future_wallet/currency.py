"""
Multi-currency exchange rate management and transaction processing.
Exchange rates are persisted to SQLite when a database handle is provided.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, TYPE_CHECKING
from datetime import date
from decimal import Decimal

from future_wallet.core import Money, SimulationState

if TYPE_CHECKING:
    from future_wallet.database import FutureWalletDB


# ---------------------------------------------------------------------------
# Exchange Rate Table
# ---------------------------------------------------------------------------

@dataclass
class ExchangeRateTable:
    """Daily exchange rate snapshot."""
    date: date
    rates: Dict[tuple, Decimal] = field(default_factory=dict)  # (from, to) -> rate

    def get_rate(self, from_currency: str, to_currency: str) -> Decimal:
        """Get conversion rate with triangulation support."""
        if from_currency == to_currency:
            return Decimal('1.0')

        # Direct rate
        if (from_currency, to_currency) in self.rates:
            return self.rates[(from_currency, to_currency)]

        # Inverse rate
        if (to_currency, from_currency) in self.rates:
            return Decimal('1.0') / self.rates[(to_currency, from_currency)]

        # Triangulation through USD (or other base currency)
        base = "USD"
        if from_currency != base and to_currency != base:
            rate_to_base = self.get_rate(from_currency, base)
            rate_from_base = self.get_rate(base, to_currency)
            return rate_to_base * rate_from_base

        raise ValueError(
            f"No conversion path from {from_currency} to {to_currency}"
        )


# ---------------------------------------------------------------------------
# Currency Engine
# ---------------------------------------------------------------------------

class CurrencyEngine:
    """Manages multi-currency operations.

    If *db* is supplied, exchange rates are also persisted to SQLite
    alongside the in-memory dict (which remains the hot-path for
    conversion lookups).
    """

    def __init__(self, db: Optional["FutureWalletDB"] = None) -> None:
        self.db = db
        self.historical_rates: Dict[date, ExchangeRateTable] = {}
        self.supported_currencies: Set[str] = set()

    def load_exchange_rates(self, rates_data: List[Dict]) -> None:
        """
        Pre-load all exchange rate data.
        rates_data format::

            [
                {"date": "2026-01-01", "from": "USD", "to": "EUR", "rate": 0.85},
                ...
            ]
        """
        db_bulk: list = []

        for entry in rates_data:
            date_key = date.fromisoformat(entry['date'])
            if date_key not in self.historical_rates:
                self.historical_rates[date_key] = ExchangeRateTable(
                    date=date_key,
                    rates={},
                )

            pair = (entry['from'], entry['to'])
            rate = Decimal(str(entry['rate']))
            self.historical_rates[date_key].rates[pair] = rate
            self.supported_currencies.add(entry['from'])
            self.supported_currencies.add(entry['to'])

            db_bulk.append((date_key, entry['from'], entry['to'], rate))

        # Persist to SQLite
        if self.db is not None and db_bulk:
            self.db.save_exchange_rates_bulk(db_bulk)

    def convert(self, money: Money, to_currency: str,
                conversion_date: date) -> Money:
        """
        Convert currency at specific date.
        CRITICAL: precision is maintained via Decimal arithmetic.
        """
        if money.currency == to_currency:
            return Money(amount=money.amount, currency=to_currency)

        if conversion_date not in self.historical_rates:
            # Fallback: try the closest available date
            available = sorted(self.historical_rates.keys())
            if not available:
                raise ValueError(f"No exchange rate data available at all")
            # pick the nearest date
            closest = min(available, key=lambda d: abs((d - conversion_date).days))
            rate_table = self.historical_rates[closest]
        else:
            rate_table = self.historical_rates[conversion_date]

        rate = rate_table.get_rate(money.currency, to_currency)
        converted_amount = money.amount * rate
        return Money(amount=converted_amount, currency=to_currency)

    def normalize_balances(self, balances: Dict[str, Decimal],
                           base_currency: str,
                           conversion_date: date) -> Decimal:
        """Convert all balances to single currency for comparison."""
        total = Decimal('0')
        for currency, amount in balances.items():
            money = Money(amount=amount, currency=currency)
            converted = self.convert(money, base_currency, conversion_date)
            total += converted.amount
        return total


# ---------------------------------------------------------------------------
# Transaction
# ---------------------------------------------------------------------------

class Transaction:
    """Atomic financial transaction."""

    def __init__(self, amount: Money, transaction_type: str,
                 category: str, description: str):
        self.amount = amount
        self.type = transaction_type  # "income", "expense", "transfer"
        self.category = category
        self.description = description
        self.timestamp: Optional[date] = None

    def execute(self, state: SimulationState,
                currency_engine: CurrencyEngine) -> SimulationState:
        """
        Execute transaction and update state.
        Handles currency conversion at realisation time.
        """
        base_currency = "USD"

        if self.amount.currency != base_currency:
            converted = currency_engine.convert(
                self.amount, base_currency, state.simulation_date
            )
        else:
            converted = self.amount

        if self.type == "income":
            state.balances[base_currency] = (
                state.balances.get(base_currency, Decimal('0')) + converted.amount
            )
        elif self.type == "expense":
            state.balances[base_currency] = (
                state.balances.get(base_currency, Decimal('0')) - converted.amount
            )

        return state
