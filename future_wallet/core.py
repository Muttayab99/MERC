"""
Core data structures for the Future Wallet simulation engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Any, TYPE_CHECKING
from datetime import date
from decimal import Decimal
from abc import ABC, abstractmethod

if TYPE_CHECKING:
    from future_wallet.dependency import DependencyGraph

import numpy as np


# ---------------------------------------------------------------------------
# Money
# ---------------------------------------------------------------------------

@dataclass
class Money:
    """Precise currency representation using Decimal."""
    amount: Decimal
    currency: str

    def convert_to(self, target_currency: str, exchange_rate: Decimal) -> Money:
        """Convert with full precision."""
        return Money(
            amount=self.amount * exchange_rate,
            currency=target_currency,
        )

    def __repr__(self) -> str:
        return f"Money({self.amount}, '{self.currency}')"


# ---------------------------------------------------------------------------
# Financial Shock & Recovery Metrics
# ---------------------------------------------------------------------------

@dataclass
class FinancialShock:
    """Record of a financial shock event."""
    day: int
    shock_type: str  # "expense_spike", "income_loss", "market_crash", "debt_default"
    magnitude: Decimal  # In base currency
    recovery_days: Optional[int] = None  # Days to recover to pre-shock level


@dataclass
class RecoveryMetrics:
    """Metrics tracking recovery from financial shocks."""
    recovery_slope: float        # Rate of balance restoration ($/day)
    average_recovery_time: float  # Average days to recover from shocks
    shock_clustering_density: float  # Shocks per 90-day window
    resilience_score: float       # Overall resilience (0-100)


# ---------------------------------------------------------------------------
# Liability
# ---------------------------------------------------------------------------

@dataclass
class Liability:
    """Represents a financial liability / debt."""
    name: str
    liability_type: str           # "tax", "loan", "credit_card", etc.
    original_balance: Decimal
    remaining_balance: Decimal
    currency: str
    due_date: date
    interest_rate: float          # Annual interest rate
    penalty_rate: float           # Penalty rate for late payment

    def accrue_interest(self, days: int = 1) -> None:
        """Accrue daily interest on remaining balance."""
        daily_rate = (1 + self.interest_rate) ** (1 / 365) - 1
        self.remaining_balance += self.remaining_balance * Decimal(str(daily_rate)) * days

    def apply_payment(self, amount: Decimal) -> Decimal:
        """Apply payment, return overpayment (if any)."""
        if amount >= self.remaining_balance:
            overpayment = amount - self.remaining_balance
            self.remaining_balance = Decimal('0')
            return overpayment
        self.remaining_balance -= amount
        return Decimal('0')


# ---------------------------------------------------------------------------
# Simulation State
# ---------------------------------------------------------------------------

@dataclass
class SimulationState:
    """Complete state snapshot for a single point in time."""

    # Temporal
    current_day: int              # Days since simulation start
    simulation_date: date

    # Financial Core
    balances: Dict[str, Decimal]  # currency -> amount
    assets: List[Any]             # List of Asset objects
    liabilities: List[Liability]

    # Behavioural
    credit_score: float
    shock_resilience_index: float
    financial_vibe: str           # "Thriving", "Stable", "Stressed", "Critical"
    pet_state: str                # Visual metaphor state

    # Memory
    shock_history: List[FinancialShock]
    recovery_metrics: RecoveryMetrics

    # Metadata
    rng_state: Any                # DeterministicRNG state dict
    component_graph: Any          # DependencyGraph reference


# ---------------------------------------------------------------------------
# Financial Component (abstract base)
# ---------------------------------------------------------------------------

class FinancialComponent(ABC):
    """Base class for all financial components."""

    def __init__(self, component_id: str):
        self.id: str = component_id
        self.dependencies: Set[str] = set()
        self.is_active: bool = True

    @abstractmethod
    def compute(self, state: SimulationState) -> SimulationState:
        """Execute daily computation. Returns modified state."""
        ...

    @abstractmethod
    def get_dependencies(self) -> Set[str]:
        """Return component IDs this depends on."""
        ...

    @abstractmethod
    def validate_state(self, state: SimulationState) -> bool:
        """Validate component-specific invariants."""
        ...
