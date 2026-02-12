"""
Taxation subsystem with progressive tax brackets and capital gains.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, List, Optional, TYPE_CHECKING
from datetime import date

from future_wallet.core import Liability, SimulationState

if TYPE_CHECKING:
    from future_wallet.assets import PortfolioEngine


# ---------------------------------------------------------------------------
# Tax Bracket
# ---------------------------------------------------------------------------

@dataclass
class TaxBracket:
    """Progressive tax bracket."""
    lower_bound: Decimal
    upper_bound: Optional[Decimal]  # None for highest bracket
    rate: float


# ---------------------------------------------------------------------------
# Taxation Engine
# ---------------------------------------------------------------------------

class TaxationEngine:
    """Handles tax calculations and liabilities."""

    def __init__(self, country_code: str = "US") -> None:
        self.country_code = country_code
        self.income_brackets: List[TaxBracket] = []
        self.capital_gains_rates: Dict[str, float] = {}
        self.load_tax_rules(country_code)

    def load_tax_rules(self, country_code: str) -> None:
        """Load country-specific tax rules."""
        if country_code == "US":
            # 2026 US federal tax brackets (example)
            self.income_brackets = [
                TaxBracket(Decimal('0'), Decimal('11600'), 0.10),
                TaxBracket(Decimal('11600'), Decimal('47150'), 0.12),
                TaxBracket(Decimal('47150'), Decimal('100525'), 0.22),
                TaxBracket(Decimal('100525'), Decimal('191950'), 0.24),
                TaxBracket(Decimal('191950'), Decimal('243725'), 0.32),
                TaxBracket(Decimal('243725'), Decimal('609350'), 0.35),
                TaxBracket(Decimal('609350'), None, 0.37),
            ]
            self.capital_gains_rates = {
                "short_term": 0.22,
                "long_term": 0.15,
            }

    def calculate_income_tax(self, annual_income: Decimal) -> Decimal:
        """Calculate progressive income tax."""
        tax_owed = Decimal('0')
        remaining_income = annual_income

        for bracket in self.income_brackets:
            if remaining_income <= 0:
                break

            if bracket.upper_bound is None:
                taxable_in_bracket = remaining_income
            else:
                bracket_size = bracket.upper_bound - bracket.lower_bound
                taxable_in_bracket = min(remaining_income, bracket_size)

            tax_in_bracket = taxable_in_bracket * Decimal(str(bracket.rate))
            tax_owed += tax_in_bracket
            remaining_income -= taxable_in_bracket

        return tax_owed

    def calculate_capital_gains_tax(
        self, realized_gains: Decimal, holding_period_days: int,
    ) -> Decimal:
        """
        Calculate tax on realised capital gains.
        Short-term (<365 days) vs long-term (>=365 days).
        """
        if realized_gains <= 0:
            return Decimal('0')

        if holding_period_days < 365:
            rate = self.capital_gains_rates["short_term"]
        else:
            rate = self.capital_gains_rates["long_term"]

        return realized_gains * Decimal(str(rate))

    def calculate_annual_tax_liability(
        self,
        state: SimulationState,
        annual_income: Decimal,
        portfolio_engine: "PortfolioEngine",
    ) -> Decimal:
        """Calculate total tax liability for the year."""
        income_tax = self.calculate_income_tax(annual_income)

        total_capital_gains_tax = Decimal('0')
        for asset in portfolio_engine.assets:
            if asset.realized_gains > 0:
                holding_days = state.current_day
                cg_tax = self.calculate_capital_gains_tax(
                    asset.realized_gains, holding_days,
                )
                total_capital_gains_tax += cg_tax

        return income_tax + total_capital_gains_tax

    def create_tax_liability(
        self,
        tax_amount: Decimal,
        due_date: date,
        currency: str,
    ) -> Liability:
        """Create a liability for tax payment."""
        return Liability(
            name="Tax Payment",
            liability_type="tax",
            original_balance=tax_amount,
            remaining_balance=tax_amount,
            currency=currency,
            due_date=due_date,
            interest_rate=0.0,
            penalty_rate=0.05,
        )
