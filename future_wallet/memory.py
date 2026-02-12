"""
Long-term memory system: shock detection, recovery metrics, financial vibe,
and pet-state calculation.  History is persisted to SQLite when a database
handle is provided.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import List, Optional, TYPE_CHECKING

import numpy as np

from future_wallet.core import FinancialShock, RecoveryMetrics

if TYPE_CHECKING:
    from future_wallet.database import FutureWalletDB


# ---------------------------------------------------------------------------
# Shock Detector
# ---------------------------------------------------------------------------

class ShockDetector:
    """Detects and classifies financial shocks."""

    def __init__(self, sensitivity: float = 2.0):
        self.sensitivity = sensitivity  # std-dev threshold

    def detect_expense_shock(
        self,
        current_expenses: Decimal,
        historical_expenses: List[Decimal],
    ) -> Optional[FinancialShock]:
        """Detect abnormal expense spikes."""
        if len(historical_expenses) < 30:
            return None

        values = [float(e) for e in historical_expenses]
        mean_expense = np.mean(values)
        std_expense = np.std(values)

        if std_expense > 0 and float(current_expenses) > mean_expense + (self.sensitivity * std_expense):
            magnitude = current_expenses - Decimal(str(mean_expense))
            return FinancialShock(
                day=0,  # set by caller
                shock_type="expense_spike",
                magnitude=magnitude,
            )
        return None

    def detect_income_shock(
        self,
        current_income: Decimal,
        historical_income: List[Decimal],
    ) -> Optional[FinancialShock]:
        """Detect income loss events."""
        if len(historical_income) < 30:
            return None

        values = [float(i) for i in historical_income]
        mean_income = np.mean(values)
        std_income = np.std(values)

        if std_income > 0 and float(current_income) < mean_income - (self.sensitivity * std_income):
            magnitude = Decimal(str(mean_income)) - current_income
            return FinancialShock(
                day=0,
                shock_type="income_loss",
                magnitude=magnitude,
            )
        return None


# ---------------------------------------------------------------------------
# Memory System
# ---------------------------------------------------------------------------

class MemorySystem:
    """Long-term memory and behavioural metrics with rolling windows.

    If *db* and *simulation_id* are supplied, daily data and shocks are
    persisted to SQLite.  The in-memory lists are kept as a hot cache
    for the rolling window, and the DB is the source of truth.
    """

    def __init__(
        self,
        window_size: int = 365,
        db: Optional["FutureWalletDB"] = None,
        simulation_id: Optional[int] = None,
    ):
        self.window_size = window_size
        self.db = db
        self.simulation_id = simulation_id
        self.shock_history: List[FinancialShock] = []
        self.balance_history: List[Decimal] = []
        self.expense_history: List[Decimal] = []
        self.income_history: List[Decimal] = []
        self.shock_detector = ShockDetector()

    # ------------------------------------------------------------------
    # Daily ingest
    # ------------------------------------------------------------------

    def add_day_data(self, day: int, balance: Decimal,
                     expenses: Decimal, income: Decimal) -> None:
        """Record daily data and detect shocks."""
        self.balance_history.append(balance)
        self.expense_history.append(expenses)
        self.income_history.append(income)

        # Detect shocks once we have enough baseline
        new_shocks: List[FinancialShock] = []

        if len(self.expense_history) >= 30:
            expense_shock = self.shock_detector.detect_expense_shock(
                expenses, self.expense_history[-30:],
            )
            if expense_shock:
                expense_shock.day = day
                self.shock_history.append(expense_shock)
                new_shocks.append(expense_shock)

        if len(self.income_history) >= 30:
            income_shock = self.shock_detector.detect_income_shock(
                income, self.income_history[-30:],
            )
            if income_shock:
                income_shock.day = day
                self.shock_history.append(income_shock)
                new_shocks.append(income_shock)

        # Persist shocks to DB
        if self.db is not None and self.simulation_id is not None:
            for shock in new_shocks:
                self.db.save_shock(self.simulation_id, shock)

        # Maintain rolling window
        if len(self.balance_history) > self.window_size:
            self.balance_history.pop(0)
        if len(self.expense_history) > self.window_size:
            self.expense_history.pop(0)
        if len(self.income_history) > self.window_size:
            self.income_history.pop(0)

    # ------------------------------------------------------------------
    # Recovery analysis
    # ------------------------------------------------------------------

    def calculate_recovery_metrics(self) -> RecoveryMetrics:
        """Calculate recovery metrics from shock history."""
        if not self.shock_history:
            return RecoveryMetrics(
                recovery_slope=0.0,
                average_recovery_time=0.0,
                shock_clustering_density=0.0,
                resilience_score=100.0,
            )

        # Recovery times
        recovery_times = [
            s.recovery_days for s in self.shock_history
            if s.recovery_days is not None
        ]
        avg_recovery = float(np.mean(recovery_times)) if recovery_times else 0.0

        # Shock clustering (shocks per 90 days)
        cutoff = max(0, len(self.balance_history) - 90)
        recent_shocks = [s for s in self.shock_history if s.day >= cutoff]
        clustering_density = len(recent_shocks) / 90.0

        # Recovery slope (mean daily balance change over last 30 days)
        if len(self.balance_history) >= 2:
            window = self.balance_history[-30:]
            recovery_slope = float(np.mean(np.diff([float(b) for b in window])))
        else:
            recovery_slope = 0.0

        # Resilience score
        resilience = 100.0 - (clustering_density * 10.0) - (avg_recovery / 10.0)
        resilience = max(0.0, min(100.0, resilience))

        return RecoveryMetrics(
            recovery_slope=recovery_slope,
            average_recovery_time=avg_recovery,
            shock_clustering_density=clustering_density,
            resilience_score=resilience,
        )

    # ------------------------------------------------------------------
    # Qualitative metrics
    # ------------------------------------------------------------------

    def calculate_financial_vibe(
        self,
        current_balance: Decimal,
        nav: Decimal,
        liquidity_ratio: float,
    ) -> str:
        """
        Calculate qualitative financial state.
        Returns one of: "Thriving", "Stable", "Stressed", "Critical".
        """
        recovery_metrics = self.calculate_recovery_metrics()

        avg_balance = (
            float(np.mean([float(b) for b in self.balance_history]))
            if self.balance_history else 0.0
        )
        balance_ratio = (
            float(current_balance) / avg_balance if avg_balance > 0 else 1.0
        )

        score = 0.0

        # Balance health (40 pts)
        if balance_ratio > 1.5:
            score += 40
        elif balance_ratio > 1.0:
            score += 30
        elif balance_ratio > 0.5:
            score += 15
        elif balance_ratio > 0:
            score += 5

        # Liquidity (30 pts)
        score += liquidity_ratio * 30

        # Resilience (30 pts)
        score += (recovery_metrics.resilience_score / 100.0) * 30

        if score >= 75:
            return "Thriving"
        elif score >= 50:
            return "Stable"
        elif score >= 25:
            return "Stressed"
        else:
            return "Critical"

    def calculate_pet_state(
        self,
        financial_vibe: str,
        recovery_metrics: RecoveryMetrics,
    ) -> str:
        """
        Calculate pet state (visual metaphor).
        Maps financial health to pet emotional state.
        """
        mapping = {
            "Thriving": ["Happy", "Energetic", "Playful"],
            "Stable": ["Content", "Calm", "Healthy"],
            "Stressed": ["Anxious", "Worried", "Restless"],
            "Critical": ["Sick", "Weak", "Distressed"],
        }

        base_state = mapping.get(financial_vibe, ["Neutral"])[0]

        if recovery_metrics.recovery_slope > 100:
            return f"{base_state} (Improving)"
        elif recovery_metrics.recovery_slope < -100:
            return f"{base_state} (Declining)"
        else:
            return base_state
