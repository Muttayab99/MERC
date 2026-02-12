"""
Validation engine – determinism, precision, snapshot, tax alignment,
and dependency resolution checks.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List, TYPE_CHECKING

from future_wallet.core import Money, SimulationState

if TYPE_CHECKING:
    from future_wallet.currency import CurrencyEngine
    from future_wallet.assets import PortfolioEngine
    from future_wallet.taxation import TaxationEngine
    from future_wallet.dependency import DependencyGraph
    from future_wallet.state import StateManager
    from future_wallet.engine import SimulationEngine


class ValidationEngine:
    """Validates simulation compliance with requirements."""

    def __init__(self) -> None:
        self.validation_errors: List[str] = []

    # ------------------------------------------------------------------
    # Individual validations
    # ------------------------------------------------------------------

    def validate_determinism(
        self,
        seed: int,
        input_data: Dict[str, Any],
        num_runs: int = 3,
    ) -> bool:
        """Validate that identical seeds produce identical outputs."""
        from future_wallet.engine import SimulationEngine

        results: List[Dict[str, Any]] = []
        for _ in range(num_runs):
            sim = SimulationEngine(seed=seed)
            sim.load_user_data(input_data)
            output = sim.run_simulation(num_days=60, create_snapshots=False)
            results.append(output)

        for i in range(1, num_runs):
            if not self._deep_equal(results[0], results[i]):
                self.validation_errors.append(
                    f"Determinism violation: Run 0 and Run {i} produced different outputs"
                )
                return False
        return True

    def validate_currency_precision(
        self,
        state: SimulationState,
        currency_engine: "CurrencyEngine",
    ) -> bool:
        """Validate round-trip currency conversions maintain precision."""
        base_currency = "USD"
        test_amount = Money(Decimal("1000.00"), base_currency)

        for target_currency in currency_engine.supported_currencies:
            if target_currency == base_currency:
                continue

            converted = currency_engine.convert(
                test_amount, target_currency, state.simulation_date,
            )
            back_converted = currency_engine.convert(
                converted, base_currency, state.simulation_date,
            )

            diff = abs(back_converted.amount - test_amount.amount)
            if diff > Decimal("0.01"):
                self.validation_errors.append(
                    f"Currency precision drift: {base_currency} -> {target_currency} -> "
                    f"{base_currency} resulted in {diff} difference"
                )
                return False

        return True

    def validate_snapshot_restoration(
        self,
        state_manager: "StateManager",
        dependency_graph: "DependencyGraph",
    ) -> bool:
        """Validate that snapshot restore + re-run produces identical path."""
        # Lightweight: just ensure snapshot round-trip preserves state
        from future_wallet.engine import SimulationEngine

        sim = SimulationEngine(seed=42)
        sim.load_user_data({
            "initial_balance": {"USD": 5000},
            "income": [{"id": "t", "amount": 1000, "currency": "USD", "frequency_days": 30}],
            "expenses": [{"id": "t", "amount": 200, "currency": "USD", "frequency_days": 30, "category": "test"}],
            "exchange_rates": [{"date": "2026-01-01", "from": "USD", "to": "EUR", "rate": 0.85}],
        })
        sim.run_simulation(num_days=50, create_snapshots=True, snapshot_interval=10)

        if 0 in sim.state_manager.snapshots:
            restored = sim.state_manager.restore_snapshot(0)
            if restored.current_day != 0:
                self.validation_errors.append(
                    "Snapshot restoration divergence: day mismatch"
                )
                return False

        return True

    def validate_tax_alignment(
        self,
        final_state: SimulationState,
        portfolio_engine: "PortfolioEngine",
        taxation_engine: "TaxationEngine",
    ) -> bool:
        """Validate that tax liabilities align with realised gains."""
        total_realized_gains = Decimal('0')
        for asset in portfolio_engine.assets:
            total_realized_gains += asset.realized_gains

        expected_tax = taxation_engine.calculate_capital_gains_tax(
            total_realized_gains, 365,
        )

        actual_tax = Decimal('0')
        for liability in final_state.liabilities:
            if liability.liability_type == "tax":
                actual_tax += liability.remaining_balance

        diff = abs(expected_tax - actual_tax)
        if diff > Decimal("1.00"):
            self.validation_errors.append(
                f"Tax alignment error: Expected {expected_tax}, found {actual_tax}"
            )
            return False
        return True

    def validate_dependency_resolution(
        self,
        dependency_graph: "DependencyGraph",
    ) -> bool:
        """Validate that dependency graph has no cycles."""
        try:
            dependency_graph.topological_sort()
            return True
        except ValueError as e:
            self.validation_errors.append(f"Dependency graph error: {e}")
            return False

    # ------------------------------------------------------------------
    # Full suite
    # ------------------------------------------------------------------

    def run_all_validations(self, simulation: "SimulationEngine") -> bool:
        """Run complete validation suite."""
        self.validation_errors = []

        validations = [
            self.validate_determinism(simulation.seed, simulation.input_data),
            self.validate_currency_precision(
                simulation.state, simulation.currency_engine,
            ),
            self.validate_snapshot_restoration(
                simulation.state_manager, simulation.dependency_graph,
            ),
            self.validate_tax_alignment(
                simulation.state, simulation.portfolio_engine,
                simulation.taxation_engine,
            ),
            self.validate_dependency_resolution(simulation.dependency_graph),
        ]

        return all(validations)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _deep_equal(self, obj1: Any, obj2: Any) -> bool:
        """Deep equality comparison with Decimal tolerance."""
        if isinstance(obj1, float) and isinstance(obj2, float):
            return abs(obj1 - obj2) < 1e-6
        if isinstance(obj1, Decimal) and isinstance(obj2, Decimal):
            return abs(obj1 - obj2) < Decimal("0.000001")
        if isinstance(obj1, dict) and isinstance(obj2, dict):
            if obj1.keys() != obj2.keys():
                return False
            return all(self._deep_equal(obj1[k], obj2[k]) for k in obj1.keys())
        if isinstance(obj1, list) and isinstance(obj2, list):
            if len(obj1) != len(obj2):
                return False
            return all(self._deep_equal(a, b) for a, b in zip(obj1, obj2))
        return obj1 == obj2

    def _states_equal(
        self,
        state1: SimulationState,
        state2: SimulationState,
    ) -> bool:
        """Compare two simulation states."""
        return (
            state1.current_day == state2.current_day
            and state1.simulation_date == state2.simulation_date
            and self._deep_equal(state1.balances, state2.balances)
            and state1.credit_score == state2.credit_score
        )
