"""
Credit score calculation and evolution engine.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

import numpy as np

from future_wallet.core import Money, SimulationState

if TYPE_CHECKING:
    from future_wallet.currency import CurrencyEngine
    from future_wallet.assets import PortfolioEngine


# ---------------------------------------------------------------------------
# Credit Metrics
# ---------------------------------------------------------------------------

@dataclass
class CreditMetrics:
    """Metrics used in credit score calculation."""
    debt_ratio: float              # Total debt / Total assets
    payment_punctuality: float     # % of on-time payments (0-1)
    credit_utilization: float      # Used credit / Total credit available
    payment_history_length: int    # Days since first credit event
    recent_restructuring: int      # Number of restructuring events in last 90 days
    hard_inquiries: int            # Credit checks in last 6 months


# ---------------------------------------------------------------------------
# Credit Engine
# ---------------------------------------------------------------------------

class CreditEngine:
    """Credit score calculation and evolution (FICO-like model)."""

    def __init__(self) -> None:
        self.base_score: float = 650.0
        self.min_score: float = 300.0
        self.max_score: float = 850.0

    def calculate_score(self, metrics: CreditMetrics,
                        previous_score: float) -> float:
        """
        Calculate credit score using weighted factors.
        """
        WEIGHTS = {
            'payment_history': 0.35,
            'debt_ratio': 0.30,
            'credit_utilization': 0.15,
            'history_length': 0.10,
            'restructuring': 0.05,
            'inquiries': 0.05,
        }

        # Component scores (0-100 scale)
        payment_score = metrics.payment_punctuality * 100

        # Debt ratio: lower is better (inverse)
        debt_score = max(0.0, 100.0 - (metrics.debt_ratio * 100.0))

        # Credit utilisation: < 30% is ideal
        if metrics.credit_utilization < 0.3:
            util_score = 100.0
        elif metrics.credit_utilization < 0.7:
            util_score = 70.0
        else:
            util_score = 30.0

        # History length: logarithmic growth
        history_score = min(
            100.0,
            (np.log(max(1, metrics.payment_history_length)) / np.log(3650)) * 100.0,
        )

        # Restructuring penalty
        restructuring_score = max(0.0, 100.0 - (metrics.recent_restructuring * 20.0))

        # Hard inquiries penalty
        inquiry_score = max(0.0, 100.0 - (metrics.hard_inquiries * 10.0))

        # Weighted sum
        raw_score: float = (
            payment_score * WEIGHTS['payment_history']
            + debt_score * WEIGHTS['debt_ratio']
            + util_score * WEIGHTS['credit_utilization']
            + history_score * WEIGHTS['history_length']
            + restructuring_score * WEIGHTS['restructuring']
            + inquiry_score * WEIGHTS['inquiries']
        )

        # Convert to credit score scale (300-850)
        new_score = self.min_score + (raw_score / 100.0) * (self.max_score - self.min_score)

        # Smooth transition: max 50 points change per day
        max_daily_change = 50.0
        if abs(new_score - previous_score) > max_daily_change:
            direction = 1.0 if new_score > previous_score else -1.0
            new_score = previous_score + direction * max_daily_change

        return round(new_score, 2)

    def compute_debt_ratio(
        self,
        state: SimulationState,
        base_currency: str,
        currency_engine: "CurrencyEngine",
        portfolio_engine: "PortfolioEngine",
    ) -> float:
        """Calculate total debt to total assets ratio."""
        total_debt = Decimal('0')
        for liability in state.liabilities:
            debt_money = Money(liability.remaining_balance, liability.currency)
            if debt_money.currency != base_currency:
                debt_money = currency_engine.convert(
                    debt_money, base_currency, state.simulation_date,
                )
            total_debt += debt_money.amount

        total_assets = portfolio_engine.calculate_nav(
            base_currency, currency_engine, state.simulation_date,
        )

        if total_assets == 0:
            return 1.0 if total_debt > 0 else 0.0

        return float(total_debt / total_assets)
