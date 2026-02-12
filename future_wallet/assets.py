"""
Asset portfolio management and liquidity engine.
Assets are persisted to SQLite when a database handle is provided.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Set, TYPE_CHECKING
from datetime import date
from decimal import Decimal
from enum import Enum

import numpy as np

from future_wallet.core import Money, SimulationState, FinancialComponent
from future_wallet.currency import CurrencyEngine

if TYPE_CHECKING:
    from future_wallet.database import FutureWalletDB


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class AssetType(Enum):
    LIQUID = "liquid"
    ILLIQUID = "illiquid"
    YIELD_GENERATING = "yield"
    VOLATILE = "volatile"


class LiquidityTier(Enum):
    IMMEDIATE = 0      # Cash, checking accounts
    SAME_DAY = 1       # Savings, money market
    SHORT_TERM = 7     # Bonds, CDs with early withdrawal
    MEDIUM_TERM = 30   # Stocks (settlement time)
    LONG_TERM = 90     # Real estate, private equity
    LOCKED = 365       # Retirement accounts with penalties


# ---------------------------------------------------------------------------
# Asset
# ---------------------------------------------------------------------------

class Asset(FinancialComponent):
    """Individual asset representation."""

    def __init__(
        self,
        component_id: str,
        name: str,
        asset_type: AssetType,
        liquidity_tier: LiquidityTier,
        purchase_value: Money,
        current_value: Money,
        currency: str,
        volatility_factor: float = 0.0,
        yield_rate: float = 0.0,
        sale_penalty: float = 0.0,
        is_locked: bool = False,
        lock_expiry: Optional[date] = None,
        unrealized_gains: Decimal = Decimal('0'),
        realized_gains: Decimal = Decimal('0'),
    ):
        super().__init__(component_id)
        self.name = name
        self.asset_type = asset_type
        self.liquidity_tier = liquidity_tier
        self.purchase_value = purchase_value
        self.current_value = current_value
        self.currency = currency
        self.volatility_factor = volatility_factor
        self.yield_rate = yield_rate
        self.sale_penalty = sale_penalty
        self.is_locked = is_locked
        self.lock_expiry = lock_expiry
        self.unrealized_gains = unrealized_gains
        self.realized_gains = realized_gains

    # ------------------------------------------------------------------
    # Value evolution
    # ------------------------------------------------------------------

    def update_value(self, day: int, rng: np.random.RandomState) -> None:
        """
        Update asset value based on volatility.
        Uses Geometric Brownian Motion for VOLATILE assets.
        """
        if self.asset_type == AssetType.VOLATILE:
            daily_return = rng.normal(0, self.volatility_factor)
            growth_factor = Decimal(str(1 + daily_return))
            new_amount = self.current_value.amount * growth_factor
            self.current_value = Money(new_amount, self.currency)
            self.unrealized_gains = new_amount - self.purchase_value.amount

    def apply_yield(self, days_elapsed: int = 1) -> Decimal:
        """Calculate and apply yield for yield-generating assets."""
        if self.asset_type == AssetType.YIELD_GENERATING:
            daily_rate = (1 + self.yield_rate) ** (1 / 365) - 1
            growth = self.current_value.amount * Decimal(str(daily_rate)) * days_elapsed
            self.current_value = Money(
                self.current_value.amount + growth, self.currency,
            )
            return growth
        return Decimal('0')

    # ------------------------------------------------------------------
    # Liquidation
    # ------------------------------------------------------------------

    def can_liquidate(self, current_date: date) -> bool:
        """Check if asset can be sold."""
        if self.is_locked:
            if self.lock_expiry is None:
                return False
            return current_date >= self.lock_expiry
        return True

    def liquidate(self, current_date: date,
                  amount: Optional[Decimal] = None) -> Money:
        """
        Sell asset (partial or full).
        Returns cash proceeds after penalties.
        """
        if not self.can_liquidate(current_date):
            raise ValueError(
                f"Asset {self.name} is locked until {self.lock_expiry}"
            )

        sell_amount = amount if amount is not None else self.current_value.amount

        # Apply penalty
        penalty = sell_amount * Decimal(str(self.sale_penalty))
        net_proceeds = sell_amount - penalty

        # Track realised gains
        if self.current_value.amount > 0:
            portion_sold = sell_amount / self.current_value.amount
        else:
            portion_sold = Decimal('1')
        gain_realized = self.unrealized_gains * portion_sold
        self.realized_gains += gain_realized
        self.unrealized_gains -= gain_realized

        # Update current value
        self.current_value = Money(
            self.current_value.amount - sell_amount, self.currency,
        )

        return Money(net_proceeds, self.currency)

    # ------------------------------------------------------------------
    # FinancialComponent interface
    # ------------------------------------------------------------------

    def get_dependencies(self) -> Set[str]:
        return set()

    def compute(self, state: SimulationState) -> SimulationState:
        return state  # Assets are updated via PortfolioEngine

    def validate_state(self, state: SimulationState) -> bool:
        return True


# ---------------------------------------------------------------------------
# Portfolio Engine
# ---------------------------------------------------------------------------

class PortfolioEngine:
    """Manages asset portfolio and liquidity.

    If *db* and *simulation_id* are supplied, assets are persisted to
    SQLite.  The in-memory list remains the primary data structure for
    fast computation; the DB is updated after mutations.
    """

    def __init__(
        self,
        db: Optional["FutureWalletDB"] = None,
        simulation_id: Optional[int] = None,
    ) -> None:
        self.db = db
        self.simulation_id = simulation_id
        self.assets: List[Asset] = []

    def _persist_assets(self) -> None:
        """Sync current asset list to DB (full replace)."""
        if self.db is not None and self.simulation_id is not None:
            self.db.delete_assets(self.simulation_id)
            if self.assets:
                self.db.save_assets_bulk(self.simulation_id, self.assets)

    def calculate_nav(self, base_currency: str,
                      currency_engine: CurrencyEngine,
                      current_date: date) -> Decimal:
        """Calculate Net Asset Value in base currency."""
        total = Decimal('0')
        for asset in self.assets:
            if asset.current_value.currency != base_currency:
                converted = currency_engine.convert(
                    asset.current_value, base_currency, current_date,
                )
                total += converted.amount
            else:
                total += asset.current_value.amount
        return total

    def calculate_liquid_ratio(self, base_currency: str,
                               currency_engine: CurrencyEngine,
                               current_date: date) -> float:
        """
        Calculate ratio of liquid assets to total NAV.
        Liquid = IMMEDIATE + SAME_DAY tiers.
        """
        liquid_value = Decimal('0')
        total_value = Decimal('0')

        for asset in self.assets:
            value = asset.current_value
            if value.currency != base_currency:
                value = currency_engine.convert(value, base_currency, current_date)

            total_value += value.amount

            if asset.liquidity_tier in (LiquidityTier.IMMEDIATE, LiquidityTier.SAME_DAY):
                liquid_value += value.amount

        if total_value == 0:
            return 0.0

        return float(liquid_value / total_value)

    def auto_liquidate_for_deficit(
        self,
        deficit: Decimal,
        base_currency: str,
        current_date: date,
        currency_engine: CurrencyEngine,
    ) -> Decimal:
        """
        Automatically sell assets to cover deficit.
        Priority: most liquid first, then by lowest penalty.
        """
        sorted_assets = sorted(
            [a for a in self.assets if a.can_liquidate(current_date)],
            key=lambda x: (x.liquidity_tier.value, x.sale_penalty),
        )

        total_raised = Decimal('0')

        for asset in sorted_assets:
            if total_raised >= deficit:
                break

            proceeds = asset.liquidate(current_date)

            if proceeds.currency != base_currency:
                proceeds = currency_engine.convert(
                    proceeds, base_currency, current_date,
                )

            total_raised += proceeds.amount

        return total_raised

    def update_all_assets(self, current_day: int,
                          rng: np.random.RandomState) -> None:
        """Daily update of all asset values."""
        for asset in self.assets:
            asset.update_value(current_day, rng)
            asset.apply_yield(1)
        # Persist updated values to DB
        self._persist_assets()
