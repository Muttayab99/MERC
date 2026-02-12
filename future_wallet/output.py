"""
Output generation: trajectory analysis and report compilation.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List, TYPE_CHECKING

import numpy as np

from future_wallet.core import SimulationState

if TYPE_CHECKING:
    from future_wallet.state import SimulationBranch
    from future_wallet.assets import PortfolioEngine
    from future_wallet.currency import CurrencyEngine
    from future_wallet.memory import MemorySystem


# ---------------------------------------------------------------------------
# Trajectory Analyser
# ---------------------------------------------------------------------------

class TrajectoryAnalyzer:
    """Analyses simulation trajectories and generates statistics."""

    def calculate_final_balance_distribution(
        self,
        branches: List["SimulationBranch"],
        base_currency: str,
    ) -> Dict[str, Decimal]:
        """
        Statistical distribution of final balances across branches.
        Returns expected value, 5th / 95th percentiles, median, std.
        """
        final_balances: List[float] = []

        for branch in branches:
            final_state = branch.timeline[-1]
            balance = final_state.balances.get(base_currency, Decimal('0'))
            final_balances.append(float(balance))

        if not final_balances:
            zero = Decimal('0')
            return {"expected": zero, "p5": zero, "p95": zero, "median": zero, "std": zero}

        return {
            "expected": Decimal(str(np.mean(final_balances))),
            "p5": Decimal(str(np.percentile(final_balances, 5))),
            "p95": Decimal(str(np.percentile(final_balances, 95))),
            "median": Decimal(str(np.median(final_balances))),
            "std": Decimal(str(np.std(final_balances))),
        }

    def calculate_collapse_probability(
        self,
        branches: List["SimulationBranch"],
        threshold: Decimal = Decimal('0'),
    ) -> Dict[str, Any]:
        """
        Probability of financial collapse (total balance < threshold).
        Returns probability and temporal density.
        """
        total_branches = len(branches)
        if total_branches == 0:
            return {"probability": 0.0, "temporal_density": None, "mean_collapse_day": None}

        collapsed_branches = 0
        collapse_days: List[int] = []

        for branch in branches:
            for day, state in enumerate(branch.timeline):
                total_balance = sum(state.balances.values())
                if total_balance < threshold:
                    collapsed_branches += 1
                    collapse_days.append(day)
                    break

        probability = collapsed_branches / total_branches

        if collapse_days:
            density, bins = np.histogram(collapse_days, bins=min(20, len(collapse_days)))
            temporal_density: Any = {
                "bins": bins.tolist(),
                "density": density.tolist(),
            }
        else:
            temporal_density = None

        return {
            "probability": probability,
            "temporal_density": temporal_density,
            "mean_collapse_day": float(np.mean(collapse_days)) if collapse_days else None,
        }


# ---------------------------------------------------------------------------
# Output Generator
# ---------------------------------------------------------------------------

class OutputGenerator:
    """Generates the required output data packets."""

    def __init__(
        self,
        trajectory_analyzer: TrajectoryAnalyzer,
        memory_system: "MemorySystem",
        portfolio_engine: "PortfolioEngine",
        currency_engine: "CurrencyEngine",
    ):
        self.analyzer = trajectory_analyzer
        self.memory = memory_system
        self.portfolio = portfolio_engine
        self.currency = currency_engine

    def generate_output_packet(
        self,
        final_state: SimulationState,
        all_branches: List["SimulationBranch"],
        base_currency: str,
    ) -> Dict[str, Any]:
        """Generate complete output packet as per specification."""

        # Balance distribution
        balance_dist = self.analyzer.calculate_final_balance_distribution(
            all_branches, base_currency,
        )

        # Collapse probability
        collapse_stats = self.analyzer.calculate_collapse_probability(all_branches)

        # NAV
        nav = self.portfolio.calculate_nav(
            base_currency, self.currency, final_state.simulation_date,
        )

        # Liquidity ratio
        liquidity_ratio = self.portfolio.calculate_liquid_ratio(
            base_currency, self.currency, final_state.simulation_date,
        )

        # Recovery metrics
        recovery_metrics = self.memory.calculate_recovery_metrics()

        return {
            "finality": {
                "balance_expected": float(balance_dist["expected"]),
                "balance_p5": float(balance_dist["p5"]),
                "balance_p95": float(balance_dist["p95"]),
                "balance_median": float(balance_dist["median"]),
                "balance_std": float(balance_dist["std"]),
            },
            "risk": {
                "collapse_probability": collapse_stats["probability"],
                "mean_collapse_day": collapse_stats["mean_collapse_day"],
                "temporal_density": collapse_stats["temporal_density"],
            },
            "health": {
                "financial_vibe": final_state.financial_vibe,
                "pet_state": final_state.pet_state,
                "recovery_slope": recovery_metrics.recovery_slope,
            },
            "scores": {
                "credit_score": final_state.credit_score,
                "shock_resilience_index": final_state.shock_resilience_index,
                "resilience_score": recovery_metrics.resilience_score,
            },
            "assets": {
                "nav": float(nav),
                "liquidity_ratio": liquidity_ratio,
                "asset_count": len(self.portfolio.assets),
            },
            "metadata": {
                "simulation_days": final_state.current_day,
                "end_date": final_state.simulation_date.isoformat(),
                "base_currency": base_currency,
                "branches_analyzed": len(all_branches),
            },
        }
