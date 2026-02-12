"""
Main Simulation Engine – integrates all sub-systems into a single,
ready-to-run financial projection engine.
All data is persisted to SQLite via FutureWalletDB.
"""

from __future__ import annotations

import copy
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional

from future_wallet.core import (
    SimulationState, Money, RecoveryMetrics, FinancialShock, Liability,
)
from future_wallet.rng import DeterministicRNG
from future_wallet.currency import CurrencyEngine
from future_wallet.assets import Asset, AssetType, LiquidityTier, PortfolioEngine
from future_wallet.credit import CreditEngine, CreditMetrics
from future_wallet.taxation import TaxationEngine
from future_wallet.dependency import DependencyGraph
from future_wallet.components import (
    IncomeComponent, ExpenseComponent, LiquidityComponent,
)
from future_wallet.memory import MemorySystem
from future_wallet.state import StateManager, SimulationBranch
from future_wallet.output import TrajectoryAnalyzer, OutputGenerator
from future_wallet.validation import ValidationEngine
from future_wallet.database import FutureWalletDB


class SimulationEngine:
    """Main simulation engine integrating all components.

    Parameters
    ----------
    seed : int
        RNG seed for deterministic simulations.
    start_date : date
        Calendar date for day 0.
    db_path : str or None
        Path to the SQLite database file.
        ``":memory:"`` for a transient in-memory database.
        ``None`` disables persistence entirely (legacy mode).
    """

    def __init__(
        self,
        seed: int = 42,
        start_date: date = date(2026, 1, 1),
        db_path: Optional[str] = ":memory:",
    ) -> None:
        # Core
        self.seed = seed
        self.rng = DeterministicRNG(seed)
        self.start_date = start_date

        # Database
        self.db: Optional[FutureWalletDB] = None
        self.simulation_id: Optional[int] = None

        if db_path is not None:
            self.db = FutureWalletDB(db_path)
            self.simulation_id = self.db.create_simulation_run(
                seed, start_date,
            )

        # Engines (pass DB handle)
        self.currency_engine = CurrencyEngine(db=self.db)
        self.portfolio_engine = PortfolioEngine(
            db=self.db, simulation_id=self.simulation_id,
        )
        self.credit_engine = CreditEngine()
        self.taxation_engine = TaxationEngine()

        # Systems (pass DB handle)
        self.dependency_graph = DependencyGraph()
        self.memory_system = MemorySystem(
            db=self.db, simulation_id=self.simulation_id,
        )
        self.state_manager = StateManager(
            db=self.db, simulation_id=self.simulation_id,
        )

        # State
        self.state = SimulationState(
            current_day=0,
            simulation_date=start_date,
            balances={"USD": Decimal("0")},
            assets=[],
            liabilities=[],
            credit_score=650.0,
            shock_resilience_index=50.0,
            financial_vibe="Stable",
            pet_state="Content",
            shock_history=[],
            recovery_metrics=RecoveryMetrics(0, 0, 0, 50),
            rng_state=self.rng.get_state(),
            component_graph=self.dependency_graph,
        )

        # Stored input data (for validation re-runs)
        self.input_data: Dict[str, Any] = {}

        # Output helpers
        self.trajectory_analyzer = TrajectoryAnalyzer()
        self.output_generator = OutputGenerator(
            self.trajectory_analyzer,
            self.memory_system,
            self.portfolio_engine,
            self.currency_engine,
        )

        # Validation
        self.validator = ValidationEngine()

        # Timeline (for single-run analysis)
        self._timeline: List[SimulationState] = []

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    def load_user_data(self, user_data: Dict[str, Any]) -> None:
        """
        Load user financial data.

        Expected format::

            {
                "initial_balance": {"USD": 5000, "EUR": 1000},
                "income": [
                    {"id": "salary", "amount": 5000, "currency": "USD", "frequency_days": 30}
                ],
                "expenses": [
                    {"id": "rent", "amount": 1500, "currency": "USD", "frequency_days": 30, "category": "housing"}
                ],
                "assets": [...],
                "liabilities": [...],
                "exchange_rates": [
                    {"date": "2026-01-01", "from": "USD", "to": "EUR", "rate": 0.85}
                ]
            }
        """
        self.input_data = user_data

        # --- Balances ---------------------------------------------------
        for currency, amount in user_data.get("initial_balance", {}).items():
            self.state.balances[currency] = Decimal(str(amount))

        # --- Exchange rates ---------------------------------------------
        self.currency_engine.load_exchange_rates(
            user_data.get("exchange_rates", [])
        )

        # --- Liquidity manager (must exist before expenses) -------------
        liquidity = LiquidityComponent(
            "liquidity_manager",
            self.portfolio_engine,
            self.currency_engine,
        )
        self.dependency_graph.add_component(liquidity)

        # --- Income components ------------------------------------------
        for income in user_data.get("income", []):
            component = IncomeComponent(
                component_id=f"income_{income['id']}",
                amount=Money(Decimal(str(income['amount'])), income['currency']),
                frequency_days=income['frequency_days'],
            )
            self.dependency_graph.add_component(component)

        # --- Expense components -----------------------------------------
        for expense in user_data.get("expenses", []):
            component = ExpenseComponent(
                component_id=f"expense_{expense['id']}",
                amount=Money(Decimal(str(expense['amount'])), expense['currency']),
                frequency_days=expense['frequency_days'],
                category=expense['category'],
            )
            self.dependency_graph.add_component(component)

        # --- Assets -----------------------------------------------------
        for asset_data in user_data.get("assets", []):
            asset = Asset(
                component_id=f"asset_{asset_data['id']}",
                name=asset_data['name'],
                asset_type=AssetType(asset_data['type']),
                liquidity_tier=LiquidityTier(asset_data['liquidity_tier']),
                purchase_value=Money(
                    Decimal(str(asset_data['purchase_value'])),
                    asset_data['currency'],
                ),
                current_value=Money(
                    Decimal(str(asset_data['current_value'])),
                    asset_data['currency'],
                ),
                currency=asset_data['currency'],
                volatility_factor=asset_data.get('volatility', 0.0),
                yield_rate=asset_data.get('yield_rate', 0.0),
                sale_penalty=asset_data.get('sale_penalty', 0.0),
                is_locked=asset_data.get('is_locked', False),
                lock_expiry=(
                    date.fromisoformat(asset_data['lock_expiry'])
                    if asset_data.get('lock_expiry')
                    else None
                ),
            )
            self.portfolio_engine.assets.append(asset)

        # Persist initial assets to DB
        self.portfolio_engine._persist_assets()

        # --- Liabilities ------------------------------------------------
        for liab_data in user_data.get("liabilities", []):
            liab = Liability(
                name=liab_data['name'],
                liability_type=liab_data.get('type', 'loan'),
                original_balance=Decimal(str(liab_data['original_balance'])),
                remaining_balance=Decimal(str(liab_data['remaining_balance'])),
                currency=liab_data.get('currency', 'USD'),
                due_date=date.fromisoformat(liab_data['due_date']),
                interest_rate=liab_data.get('interest_rate', 0.0),
                penalty_rate=liab_data.get('penalty_rate', 0.0),
            )
            self.state.liabilities.append(liab)

        # Persist components configuration to DB
        if self.db is not None and self.simulation_id is not None:
            for cid, comp in self.dependency_graph.nodes.items():
                comp_type = type(comp).__name__
                config = {"id": cid}
                self.db.save_component(
                    self.simulation_id, cid, comp_type, config,
                )

    # ------------------------------------------------------------------
    # Simulation execution
    # ------------------------------------------------------------------

    def run_simulation(
        self,
        num_days: int,
        create_snapshots: bool = True,
        snapshot_interval: int = 30,
    ) -> Dict[str, Any]:
        """Run complete single-path simulation."""
        print(f"Starting simulation for {num_days} days with seed {self.seed}")

        # Record num_days in DB
        if self.db is not None and self.simulation_id is not None:
            self.db.update_simulation_days(self.simulation_id, num_days)

        self._timeline = []

        for day in range(num_days):
            self.state.current_day = day
            self.state.simulation_date = self.start_date + timedelta(days=day)

            # --- Dependency-ordered component execution ---
            self.state = self.dependency_graph.execute_day(self.state)

            # --- Asset value updates ---
            self.portfolio_engine.update_all_assets(day, self.rng.rng)

            # --- Credit score ---
            metrics = self._calculate_credit_metrics()
            self.state.credit_score = self.credit_engine.calculate_score(
                metrics, self.state.credit_score,
            )

            # --- Memory system ---
            base_currency = "USD"
            total_balance = self.currency_engine.normalize_balances(
                self.state.balances, base_currency,
                self.state.simulation_date,
            )
            self.memory_system.add_day_data(
                day, total_balance, Decimal('0'), Decimal('0'),
            )

            # --- Financial vibe ---
            nav = self.portfolio_engine.calculate_nav(
                base_currency, self.currency_engine,
                self.state.simulation_date,
            )
            liquidity_ratio = self.portfolio_engine.calculate_liquid_ratio(
                base_currency, self.currency_engine,
                self.state.simulation_date,
            )
            self.state.financial_vibe = self.memory_system.calculate_financial_vibe(
                total_balance, nav, liquidity_ratio,
            )

            # --- Pet state ---
            recovery_metrics = self.memory_system.calculate_recovery_metrics()
            self.state.pet_state = self.memory_system.calculate_pet_state(
                self.state.financial_vibe, recovery_metrics,
            )
            self.state.recovery_metrics = recovery_metrics
            self.state.shock_resilience_index = recovery_metrics.resilience_score

            # --- Persist daily record to DB ---
            if self.db is not None and self.simulation_id is not None:
                self.db.save_daily_record(
                    sim_id=self.simulation_id,
                    day=day,
                    sim_date=self.state.simulation_date,
                    total_balance=total_balance,
                    expenses=Decimal('0'),
                    income=Decimal('0'),
                    credit_score=self.state.credit_score,
                    financial_vibe=self.state.financial_vibe,
                    pet_state=self.state.pet_state,
                    shock_resilience_index=self.state.shock_resilience_index,
                )
                self.db.save_daily_balances(
                    self.simulation_id, day, self.state.balances,
                )

            # --- Snapshots ---
            if create_snapshots and day % snapshot_interval == 0:
                self.state_manager.create_snapshot(self.state)

            # --- Timeline ---
            self._timeline.append(copy.deepcopy(self.state))

            # --- Progress ---
            if day % 100 == 0:
                print(f"  Day {day}/{num_days} – Balance: {total_balance:.2f} {base_currency}")

        print(f"Simulation complete.  Final day: {self.state.current_day}")

        # Persist final assets & liabilities to DB
        if self.db is not None and self.simulation_id is not None:
            self.portfolio_engine._persist_assets()
            if self.state.liabilities:
                self.db.save_liabilities_bulk(
                    self.simulation_id, self.state.liabilities,
                )

        # Build a single-branch representation for output generator
        main_branch = SimulationBranch(
            name="main",
            base_snapshot_id=0,
            initial_state=self._timeline[0],
            timeline=self._timeline,
        )

        output = self.output_generator.generate_output_packet(
            self.state, [main_branch], "USD",
        )

        # Persist output to DB
        if self.db is not None and self.simulation_id is not None:
            self.db.save_simulation_output(self.simulation_id, output)

        return output

    # ------------------------------------------------------------------
    # Monte-Carlo
    # ------------------------------------------------------------------

    def run_monte_carlo(
        self,
        num_simulations: int,
        num_days: int,
    ) -> Dict[str, Any]:
        """Run Monte Carlo simulation with multiple random trajectories."""

        # Ensure base snapshot exists
        if 0 not in self.state_manager.snapshots:
            self.state_manager.create_snapshot(self.state)

        branches: List[SimulationBranch] = []

        for i in range(num_simulations):
            branch_seed = self.seed + i

            branch = self.state_manager.create_branch(
                f"mc_{i}",
                0,
                {"rng_state": DeterministicRNG(branch_seed).get_state()},
            )

            branch.run_to_day(num_days, self.dependency_graph)
            branches.append(branch)
            print(f"  Monte Carlo {i + 1}/{num_simulations} complete")

        output = self.output_generator.generate_output_packet(
            branches[0].timeline[-1], branches, "USD",
        )
        return output

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _calculate_credit_metrics(self) -> CreditMetrics:
        """Calculate metrics for credit score."""
        debt_ratio = self.credit_engine.compute_debt_ratio(
            self.state, "USD", self.currency_engine, self.portfolio_engine,
        )
        return CreditMetrics(
            debt_ratio=debt_ratio,
            payment_punctuality=0.95,
            credit_utilization=0.3,
            payment_history_length=max(1, self.state.current_day),
            recent_restructuring=0,
            hard_inquiries=0,
        )

    def get_state_at_day(self, day: int) -> SimulationState:
        """Return saved state at the given day index."""
        if day < len(self._timeline):
            return self._timeline[day]
        raise ValueError(f"Day {day} not yet simulated")
