"""
Concrete financial component implementations:
  - IncomeComponent
  - ExpenseComponent
  - LiquidityComponent
"""

from __future__ import annotations

from decimal import Decimal
from typing import Set, TYPE_CHECKING

from future_wallet.core import Money, SimulationState, FinancialComponent

if TYPE_CHECKING:
    from future_wallet.assets import PortfolioEngine
    from future_wallet.currency import CurrencyEngine


# ---------------------------------------------------------------------------
# Income
# ---------------------------------------------------------------------------

class IncomeComponent(FinancialComponent):
    """Processes recurring income."""

    def __init__(self, component_id: str, amount: Money,
                 frequency_days: int):
        super().__init__(component_id)
        self.amount = amount
        self.frequency_days = frequency_days
        self.last_payment_day: int = 0

    def get_dependencies(self) -> Set[str]:
        return self.dependencies

    def compute(self, state: SimulationState) -> SimulationState:
        """Add income on scheduled days."""
        if (state.current_day - self.last_payment_day) >= self.frequency_days:
            currency = self.amount.currency
            state.balances[currency] = (
                state.balances.get(currency, Decimal('0')) + self.amount.amount
            )
            self.last_payment_day = state.current_day
        return state

    def validate_state(self, state: SimulationState) -> bool:
        return True


# ---------------------------------------------------------------------------
# Expense
# ---------------------------------------------------------------------------

class ExpenseComponent(FinancialComponent):
    """Processes recurring expenses."""

    def __init__(self, component_id: str, amount: Money,
                 frequency_days: int, category: str):
        super().__init__(component_id)
        self.amount = amount
        self.frequency_days = frequency_days
        self.category = category
        self.last_payment_day: int = 0
        self.dependencies: Set[str] = {"liquidity_manager"}

    def get_dependencies(self) -> Set[str]:
        return self.dependencies

    def compute(self, state: SimulationState) -> SimulationState:
        """Deduct expense on scheduled days."""
        if (state.current_day - self.last_payment_day) >= self.frequency_days:
            currency = self.amount.currency
            current_balance = state.balances.get(currency, Decimal('0'))

            if current_balance >= self.amount.amount:
                state.balances[currency] = current_balance - self.amount.amount
            else:
                # Trigger deficit (negative balance triggers auto-liquidation)
                state.balances[currency] = current_balance - self.amount.amount

            self.last_payment_day = state.current_day
        return state

    def validate_state(self, state: SimulationState) -> bool:
        return True


# ---------------------------------------------------------------------------
# Liquidity Manager
# ---------------------------------------------------------------------------

class LiquidityComponent(FinancialComponent):
    """Manages liquidity and auto-liquidation."""

    def __init__(self, component_id: str,
                 portfolio_engine: "PortfolioEngine",
                 currency_engine: "CurrencyEngine"):
        super().__init__(component_id)
        self.portfolio_engine = portfolio_engine
        self.currency_engine = currency_engine
        self.dependencies: Set[str] = set()  # Executes before expenses

    def get_dependencies(self) -> Set[str]:
        return self.dependencies

    def compute(self, state: SimulationState) -> SimulationState:
        """Check for deficits and auto-liquidate if needed."""
        base_currency = "USD"

        # Iterate over a snapshot of keys (balances can be mutated)
        for currency in list(state.balances.keys()):
            balance = state.balances[currency]
            if balance < 0:
                deficit = abs(balance)

                deficit_money = Money(deficit, currency)
                if currency != base_currency:
                    deficit_money = self.currency_engine.convert(
                        deficit_money, base_currency, state.simulation_date,
                    )

                raised = self.portfolio_engine.auto_liquidate_for_deficit(
                    deficit_money.amount,
                    base_currency,
                    state.simulation_date,
                    self.currency_engine,
                )

                if currency != base_currency:
                    raised_money = self.currency_engine.convert(
                        Money(raised, base_currency), currency,
                        state.simulation_date,
                    )
                    raised = raised_money.amount

                state.balances[currency] = state.balances[currency] + raised

        return state

    def validate_state(self, state: SimulationState) -> bool:
        return True
