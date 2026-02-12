"""
Comprehensive test suite for Future Wallet engine.
Covers: currency, dependency graph, assets, credit, taxation,
memory, state management, output, database, and full integration.
"""

import unittest
from datetime import date, timedelta
from decimal import Decimal

import numpy as np

# ---------------------------------------------------------------------------
# Core imports
# ---------------------------------------------------------------------------
from future_wallet.core import (
    Money, SimulationState, RecoveryMetrics, FinancialShock, Liability,
)
from future_wallet.rng import DeterministicRNG
from future_wallet.currency import CurrencyEngine, ExchangeRateTable, Transaction
from future_wallet.assets import (
    Asset, AssetType, LiquidityTier, PortfolioEngine,
)
from future_wallet.credit import CreditEngine, CreditMetrics
from future_wallet.taxation import TaxationEngine, TaxBracket
from future_wallet.dependency import DependencyGraph
from future_wallet.components import (
    IncomeComponent, ExpenseComponent, LiquidityComponent,
)
from future_wallet.memory import ShockDetector, MemorySystem
from future_wallet.state import StateManager, SimulationBranch
from future_wallet.output import TrajectoryAnalyzer, OutputGenerator
from future_wallet.validation import ValidationEngine
from future_wallet.optimization import OptimizedSimulationEngine, MemoryEfficientState
from future_wallet.database import FutureWalletDB
from future_wallet.engine import SimulationEngine


# ===================================================================
# 1. Currency Engine
# ===================================================================

class TestCurrencyEngine(unittest.TestCase):

    def setUp(self):
        self.engine = CurrencyEngine()
        self.engine.load_exchange_rates([
            {"date": "2026-02-12", "from": "USD", "to": "EUR", "rate": 0.85},
            {"date": "2026-02-12", "from": "USD", "to": "GBP", "rate": 0.75},
        ])

    def test_direct_conversion(self):
        money = Money(Decimal("100.00"), "USD")
        converted = self.engine.convert(money, "EUR", date(2026, 2, 12))
        self.assertEqual(converted.currency, "EUR")
        self.assertEqual(converted.amount, Decimal("85.00"))

    def test_inverse_conversion(self):
        money = Money(Decimal("85.00"), "EUR")
        converted = self.engine.convert(money, "USD", date(2026, 2, 12))
        expected = Decimal("85.00") / Decimal("0.85")
        self.assertAlmostEqual(float(converted.amount), float(expected), places=2)

    def test_triangulation(self):
        """EUR -> USD -> GBP via triangulation."""
        money = Money(Decimal("100.00"), "EUR")
        converted = self.engine.convert(money, "GBP", date(2026, 2, 12))
        expected = Decimal("100.00") / Decimal("0.85") * Decimal("0.75")
        self.assertAlmostEqual(float(converted.amount), float(expected), places=2)

    def test_round_trip_precision(self):
        money = Money(Decimal("1000.00"), "USD")
        eur = self.engine.convert(money, "EUR", date(2026, 2, 12))
        back = self.engine.convert(eur, "USD", date(2026, 2, 12))
        diff = abs(back.amount - money.amount)
        self.assertLess(diff, Decimal("0.01"))

    def test_same_currency(self):
        money = Money(Decimal("500"), "USD")
        converted = self.engine.convert(money, "USD", date(2026, 2, 12))
        self.assertEqual(converted.amount, money.amount)

    def test_normalize_balances(self):
        balances = {"USD": Decimal("1000"), "EUR": Decimal("850")}
        total = self.engine.normalize_balances(balances, "USD", date(2026, 2, 12))
        # 850 EUR => 850 / 0.85 = 1000 USD
        self.assertAlmostEqual(float(total), 2000.0, places=0)


# ===================================================================
# 2. Dependency Graph
# ===================================================================

class TestDependencyGraph(unittest.TestCase):

    def test_topological_sort(self):
        graph = DependencyGraph()
        comp_a = IncomeComponent("A", Money(Decimal("100"), "USD"), 30)
        comp_b = ExpenseComponent("B", Money(Decimal("50"), "USD"), 30, "rent")
        comp_b.dependencies = {"A"}
        comp_c = ExpenseComponent("C", Money(Decimal("25"), "USD"), 30, "food")
        comp_c.dependencies = {"B"}

        graph.add_component(comp_a)
        graph.add_component(comp_b)
        graph.add_component(comp_c)

        sorted_ids = graph.topological_sort()
        self.assertEqual(sorted_ids, ["A", "B", "C"])

    def test_cycle_detection(self):
        graph = DependencyGraph()
        comp_a = IncomeComponent("A", Money(Decimal("100"), "USD"), 30)
        comp_a.dependencies = {"B"}
        comp_b = ExpenseComponent("B", Money(Decimal("50"), "USD"), 30, "rent")
        comp_b.dependencies = {"A"}

        graph.add_component(comp_a)
        graph.add_component(comp_b)

        cycle = graph.detect_cycles()
        self.assertIsNotNone(cycle)
        self.assertIn("A", cycle)
        self.assertIn("B", cycle)

    def test_no_cycle(self):
        graph = DependencyGraph()
        comp_a = IncomeComponent("A", Money(Decimal("100"), "USD"), 30)
        graph.add_component(comp_a)
        self.assertIsNone(graph.detect_cycles())

    def test_remove_component(self):
        graph = DependencyGraph()
        comp_a = IncomeComponent("A", Money(Decimal("100"), "USD"), 30)
        graph.add_component(comp_a)
        graph.remove_component("A")
        self.assertNotIn("A", graph.nodes)


# ===================================================================
# 3. Assets & Portfolio
# ===================================================================

class TestAsset(unittest.TestCase):

    def _make_asset(self, **kwargs):
        defaults = dict(
            component_id="test_asset",
            name="Test Stock",
            asset_type=AssetType.VOLATILE,
            liquidity_tier=LiquidityTier.MEDIUM_TERM,
            purchase_value=Money(Decimal("1000"), "USD"),
            current_value=Money(Decimal("1200"), "USD"),
            currency="USD",
            volatility_factor=0.02,
            yield_rate=0.0,
            sale_penalty=0.01,
            is_locked=False,
        )
        defaults.update(kwargs)
        return Asset(**defaults)

    def test_can_liquidate_unlocked(self):
        asset = self._make_asset()
        self.assertTrue(asset.can_liquidate(date(2026, 1, 1)))

    def test_can_liquidate_locked_no_expiry(self):
        asset = self._make_asset(is_locked=True, lock_expiry=None)
        self.assertFalse(asset.can_liquidate(date(2026, 1, 1)))

    def test_can_liquidate_locked_before_expiry(self):
        asset = self._make_asset(is_locked=True, lock_expiry=date(2027, 1, 1))
        self.assertFalse(asset.can_liquidate(date(2026, 6, 1)))

    def test_can_liquidate_locked_after_expiry(self):
        asset = self._make_asset(is_locked=True, lock_expiry=date(2026, 1, 1))
        self.assertTrue(asset.can_liquidate(date(2026, 1, 1)))

    def test_liquidate_full(self):
        asset = self._make_asset()
        proceeds = asset.liquidate(date(2026, 1, 1))
        # 1200 * (1 - 0.01) = 1188
        self.assertAlmostEqual(float(proceeds.amount), 1188.0, places=2)
        self.assertEqual(float(asset.current_value.amount), 0.0)

    def test_update_value_volatile(self):
        rng = np.random.RandomState(42)
        asset = self._make_asset()
        old_val = asset.current_value.amount
        asset.update_value(1, rng)
        # Value should change for volatile asset
        self.assertNotEqual(asset.current_value.amount, old_val)

    def test_apply_yield(self):
        asset = self._make_asset(
            asset_type=AssetType.YIELD_GENERATING, yield_rate=0.05,
        )
        growth = asset.apply_yield(1)
        self.assertGreater(growth, Decimal('0'))


class TestPortfolioEngine(unittest.TestCase):

    def setUp(self):
        self.engine = PortfolioEngine()
        self.currency = CurrencyEngine()
        self.currency.load_exchange_rates([
            {"date": "2026-01-01", "from": "USD", "to": "EUR", "rate": 0.85},
        ])
        self.engine.assets.append(Asset(
            component_id="a1", name="Cash", asset_type=AssetType.LIQUID,
            liquidity_tier=LiquidityTier.IMMEDIATE,
            purchase_value=Money(Decimal("5000"), "USD"),
            current_value=Money(Decimal("5000"), "USD"),
            currency="USD",
        ))

    def test_calculate_nav(self):
        nav = self.engine.calculate_nav("USD", self.currency, date(2026, 1, 1))
        self.assertEqual(nav, Decimal("5000"))

    def test_liquid_ratio_all_immediate(self):
        ratio = self.engine.calculate_liquid_ratio(
            "USD", self.currency, date(2026, 1, 1),
        )
        self.assertAlmostEqual(ratio, 1.0)


# ===================================================================
# 4. Credit Engine
# ===================================================================

class TestCreditEngine(unittest.TestCase):

    def test_score_stable(self):
        engine = CreditEngine()
        metrics = CreditMetrics(
            debt_ratio=0.0,
            payment_punctuality=1.0,
            credit_utilization=0.1,
            payment_history_length=365,
            recent_restructuring=0,
            hard_inquiries=0,
        )
        score = engine.calculate_score(metrics, 650.0)
        self.assertGreater(score, 650.0)
        self.assertLessEqual(score, 850.0)

    def test_score_clamped_change(self):
        """Score should not jump more than 50 points per day."""
        engine = CreditEngine()
        metrics = CreditMetrics(0, 1.0, 0.1, 3650, 0, 0)
        score = engine.calculate_score(metrics, 300.0)
        self.assertLessEqual(score - 300.0, 50.0)


# ===================================================================
# 5. Taxation Engine
# ===================================================================

class TestTaxationEngine(unittest.TestCase):

    def setUp(self):
        self.engine = TaxationEngine("US")

    def test_income_tax_low(self):
        tax = self.engine.calculate_income_tax(Decimal("10000"))
        self.assertEqual(tax, Decimal("10000") * Decimal("0.10"))

    def test_income_tax_progressive(self):
        tax = self.engine.calculate_income_tax(Decimal("50000"))
        # First bracket: 11600 * 0.10 = 1160
        # Second bracket: (47150-11600) * 0.12 = 4266
        # Third bracket: (50000-47150) * 0.22 = 627
        expected = (
            Decimal("11600") * Decimal("0.10")
            + Decimal("35550") * Decimal("0.12")
            + Decimal("2850") * Decimal("0.22")
        )
        self.assertAlmostEqual(float(tax), float(expected), places=2)

    def test_capital_gains_short_term(self):
        tax = self.engine.calculate_capital_gains_tax(Decimal("10000"), 100)
        self.assertEqual(tax, Decimal("10000") * Decimal("0.22"))

    def test_capital_gains_long_term(self):
        tax = self.engine.calculate_capital_gains_tax(Decimal("10000"), 400)
        self.assertEqual(tax, Decimal("10000") * Decimal("0.15"))

    def test_capital_gains_negative(self):
        tax = self.engine.calculate_capital_gains_tax(Decimal("-500"), 400)
        self.assertEqual(tax, Decimal("0"))


# ===================================================================
# 6. Deterministic RNG
# ===================================================================

class TestDeterministicRNG(unittest.TestCase):

    def test_reproducibility(self):
        rng1 = DeterministicRNG(42)
        rng2 = DeterministicRNG(42)
        vals1 = [rng1.random() for _ in range(100)]
        vals2 = [rng2.random() for _ in range(100)]
        self.assertEqual(vals1, vals2)

    def test_state_serialisation(self):
        rng = DeterministicRNG(99)
        _ = [rng.random() for _ in range(50)]
        state = rng.get_state()
        val_before = rng.random()

        rng2 = DeterministicRNG(0)
        rng2.set_state(state)
        val_after = rng2.random()
        self.assertEqual(val_before, val_after)

    def test_call_count(self):
        rng = DeterministicRNG(1)
        for _ in range(10):
            rng.normal()
        self.assertEqual(rng.call_count, 10)


# ===================================================================
# 7. Memory / Shock Detection
# ===================================================================

class TestMemorySystem(unittest.TestCase):

    def test_no_shocks_initially(self):
        ms = MemorySystem()
        rm = ms.calculate_recovery_metrics()
        self.assertEqual(rm.resilience_score, 100.0)

    def test_financial_vibe_stable(self):
        ms = MemorySystem()
        for i in range(60):
            ms.add_day_data(i, Decimal("5000"), Decimal("100"), Decimal("200"))
        vibe = ms.calculate_financial_vibe(Decimal("5000"), Decimal("0"), 0.5)
        self.assertIn(vibe, ["Thriving", "Stable", "Stressed", "Critical"])

    def test_pet_state(self):
        ms = MemorySystem()
        rm = RecoveryMetrics(0, 0, 0, 100)
        pet = ms.calculate_pet_state("Thriving", rm)
        self.assertEqual(pet, "Happy")

    def test_pet_state_improving(self):
        ms = MemorySystem()
        rm = RecoveryMetrics(200, 0, 0, 100)
        pet = ms.calculate_pet_state("Stable", rm)
        self.assertEqual(pet, "Content (Improving)")


# ===================================================================
# 8. State Manager & Branching
# ===================================================================

class TestStateManager(unittest.TestCase):

    def _make_state(self, day=0):
        return SimulationState(
            current_day=day,
            simulation_date=date(2026, 1, 1) + timedelta(days=day),
            balances={"USD": Decimal("1000")},
            assets=[],
            liabilities=[],
            credit_score=650.0,
            shock_resilience_index=50.0,
            financial_vibe="Stable",
            pet_state="Content",
            shock_history=[],
            recovery_metrics=RecoveryMetrics(0, 0, 0, 50),
            rng_state={},
            component_graph=None,
        )

    def test_snapshot_roundtrip(self):
        sm = StateManager()
        state = self._make_state(10)
        sid = sm.create_snapshot(state)
        restored = sm.restore_snapshot(sid)
        self.assertEqual(restored.current_day, 10)
        self.assertEqual(restored.balances["USD"], Decimal("1000"))

    def test_snapshot_not_found(self):
        sm = StateManager()
        with self.assertRaises(ValueError):
            sm.restore_snapshot(999)

    def test_branch_creation(self):
        sm = StateManager()
        state = self._make_state(0)
        sm.create_snapshot(state)
        branch = sm.create_branch("test", 0, {"credit_score": 700.0})
        self.assertEqual(branch.initial_state.credit_score, 700.0)


# ===================================================================
# 9. Output & Trajectory Analyser
# ===================================================================

class TestTrajectoryAnalyzer(unittest.TestCase):

    def _make_branch(self, final_balance: Decimal):
        state = SimulationState(
            current_day=30,
            simulation_date=date(2026, 1, 31),
            balances={"USD": final_balance},
            assets=[], liabilities=[],
            credit_score=650, shock_resilience_index=50,
            financial_vibe="Stable", pet_state="Content",
            shock_history=[], recovery_metrics=RecoveryMetrics(0, 0, 0, 50),
            rng_state={}, component_graph=None,
        )
        return SimulationBranch("b", 0, state, [state])

    def test_balance_distribution(self):
        ta = TrajectoryAnalyzer()
        branches = [self._make_branch(Decimal(str(1000 + i * 10))) for i in range(10)]
        dist = ta.calculate_final_balance_distribution(branches, "USD")
        self.assertIn("expected", dist)
        self.assertGreater(dist["expected"], Decimal("0"))

    def test_collapse_probability_zero(self):
        ta = TrajectoryAnalyzer()
        branches = [self._make_branch(Decimal("5000")) for _ in range(5)]
        cp = ta.calculate_collapse_probability(branches)
        self.assertEqual(cp["probability"], 0.0)


# ===================================================================
# 10. Validation Engine (lightweight)
# ===================================================================

class TestValidationEngine(unittest.TestCase):

    def test_dependency_validation_passes(self):
        ve = ValidationEngine()
        graph = DependencyGraph()
        graph.add_component(IncomeComponent("A", Money(Decimal("100"), "USD"), 30))
        self.assertTrue(ve.validate_dependency_resolution(graph))

    def test_deep_equal(self):
        ve = ValidationEngine()
        a = {"x": Decimal("1.0000001"), "y": [1, 2]}
        b = {"x": Decimal("1.0000001"), "y": [1, 2]}
        self.assertTrue(ve._deep_equal(a, b))


# ===================================================================
# 11. Transaction
# ===================================================================

class TestTransaction(unittest.TestCase):

    def test_income_transaction(self):
        state = SimulationState(
            current_day=0, simulation_date=date(2026, 1, 1),
            balances={"USD": Decimal("0")}, assets=[], liabilities=[],
            credit_score=650, shock_resilience_index=50,
            financial_vibe="Stable", pet_state="Content",
            shock_history=[], recovery_metrics=RecoveryMetrics(0, 0, 0, 50),
            rng_state={}, component_graph=None,
        )
        ce = CurrencyEngine()
        tx = Transaction(Money(Decimal("500"), "USD"), "income", "salary", "monthly")
        state = tx.execute(state, ce)
        self.assertEqual(state.balances["USD"], Decimal("500"))

    def test_expense_transaction(self):
        state = SimulationState(
            current_day=0, simulation_date=date(2026, 1, 1),
            balances={"USD": Decimal("1000")}, assets=[], liabilities=[],
            credit_score=650, shock_resilience_index=50,
            financial_vibe="Stable", pet_state="Content",
            shock_history=[], recovery_metrics=RecoveryMetrics(0, 0, 0, 50),
            rng_state={}, component_graph=None,
        )
        ce = CurrencyEngine()
        tx = Transaction(Money(Decimal("300"), "USD"), "expense", "food", "groceries")
        state = tx.execute(state, ce)
        self.assertEqual(state.balances["USD"], Decimal("700"))


# ===================================================================
# 12. Liability
# ===================================================================

class TestLiability(unittest.TestCase):

    def test_apply_payment_full(self):
        liab = Liability("Loan", "loan", Decimal("100"), Decimal("100"),
                         "USD", date(2026, 6, 1), 0.05, 0.0)
        over = liab.apply_payment(Decimal("150"))
        self.assertEqual(liab.remaining_balance, Decimal("0"))
        self.assertEqual(over, Decimal("50"))

    def test_apply_payment_partial(self):
        liab = Liability("Loan", "loan", Decimal("100"), Decimal("100"),
                         "USD", date(2026, 6, 1), 0.05, 0.0)
        over = liab.apply_payment(Decimal("40"))
        self.assertEqual(liab.remaining_balance, Decimal("60"))
        self.assertEqual(over, Decimal("0"))


# ===================================================================
# 13. Optimisation helpers
# ===================================================================

class TestOptimisation(unittest.TestCase):

    def test_exchange_rate_cache(self):
        opt = OptimizedSimulationEngine(seed=42)
        opt.cache_exchange_rate("USD", "EUR", date(2026, 1, 1), Decimal("0.85"))
        cached = opt.get_cached_exchange_rate("USD", "EUR", date(2026, 1, 1))
        self.assertEqual(cached, Decimal("0.85"))
        self.assertIsNone(opt.get_cached_exchange_rate("USD", "GBP", date(2026, 1, 1)))

    def test_memory_efficient_state(self):
        state = SimulationState(
            current_day=0, simulation_date=date(2026, 1, 1),
            balances={"USD": Decimal("1000")}, assets=[], liabilities=[],
            credit_score=650, shock_resilience_index=50,
            financial_vibe="Stable", pet_state="Content",
            shock_history=[], recovery_metrics=RecoveryMetrics(0, 0, 0, 50),
            rng_state={}, component_graph=None,
        )
        mes = MemoryEfficientState(state)
        mes.store_delta(1, {"credit_score": 660.0})
        mes.store_delta(2, {"credit_score": 670.0})
        reconstructed = mes.reconstruct_state(1)
        self.assertEqual(reconstructed.credit_score, 660.0)


# ===================================================================
# 14. Full Integration
# ===================================================================

class TestSimulationEngine(unittest.TestCase):

    def _user_data(self):
        return {
            "initial_balance": {"USD": 10000},
            "income": [
                {"id": "salary", "amount": 5000, "currency": "USD", "frequency_days": 30}
            ],
            "expenses": [
                {"id": "rent", "amount": 1500, "currency": "USD",
                 "frequency_days": 30, "category": "housing"},
                {"id": "food", "amount": 500, "currency": "USD",
                 "frequency_days": 7, "category": "food"},
            ],
            "assets": [],
            "liabilities": [],
            "exchange_rates": [
                {"date": "2026-01-01", "from": "USD", "to": "EUR", "rate": 0.85},
            ],
        }

    def test_basic_simulation(self):
        engine = SimulationEngine(seed=42, start_date=date(2026, 1, 1))
        engine.load_user_data(self._user_data())
        output = engine.run_simulation(num_days=90, create_snapshots=False)

        self.assertIn("finality", output)
        self.assertIn("risk", output)
        self.assertIn("health", output)
        self.assertIn("scores", output)
        self.assertIn("assets", output)
        self.assertIn("metadata", output)

        # With $10k start, salary every 30d, rent every 30d, food every 7d
        # balance should grow
        self.assertGreater(output["finality"]["balance_expected"], 0)

    def test_determinism(self):
        """Same seed + data => same output."""
        data = self._user_data()
        e1 = SimulationEngine(seed=42); e1.load_user_data(data)
        o1 = e1.run_simulation(30, create_snapshots=False)

        e2 = SimulationEngine(seed=42); e2.load_user_data(data)
        o2 = e2.run_simulation(30, create_snapshots=False)

        self.assertEqual(o1["finality"], o2["finality"])
        self.assertEqual(o1["scores"], o2["scores"])

    def test_output_packet_keys(self):
        engine = SimulationEngine(seed=1)
        engine.load_user_data(self._user_data())
        output = engine.run_simulation(30, create_snapshots=False)

        for section in ["finality", "risk", "health", "scores", "assets", "metadata"]:
            self.assertIn(section, output)

        fin = output["finality"]
        for key in ["balance_expected", "balance_p5", "balance_p95",
                     "balance_median", "balance_std"]:
            self.assertIn(key, fin)

    def test_credit_score_evolution(self):
        engine = SimulationEngine(seed=42)
        engine.load_user_data(self._user_data())
        engine.run_simulation(60, create_snapshots=False)
        # Credit score should differ from initial 650 after 60 days
        self.assertNotEqual(engine.state.credit_score, 650.0)

    def test_financial_vibe_set(self):
        engine = SimulationEngine(seed=42)
        engine.load_user_data(self._user_data())
        engine.run_simulation(60, create_snapshots=False)
        self.assertIn(
            engine.state.financial_vibe,
            ["Thriving", "Stable", "Stressed", "Critical"],
        )

    def test_validation_suite(self):
        """Run full validation on a small simulation."""
        ve = ValidationEngine()
        data = self._user_data()

        # determinism
        self.assertTrue(ve.validate_determinism(42, data, num_runs=2))

        # currency precision
        engine = SimulationEngine(seed=42)
        engine.load_user_data(data)
        engine.run_simulation(10, create_snapshots=False)
        self.assertTrue(
            ve.validate_currency_precision(engine.state, engine.currency_engine)
        )

        # dependency resolution
        self.assertTrue(
            ve.validate_dependency_resolution(engine.dependency_graph)
        )

        # tax alignment (no assets => both zero)
        self.assertTrue(
            ve.validate_tax_alignment(
                engine.state, engine.portfolio_engine, engine.taxation_engine,
            )
        )

    def test_with_assets(self):
        """Simulation with assets, testing NAV and liquidity."""
        data = self._user_data()
        data["assets"] = [
            {
                "id": "savings",
                "name": "Savings Account",
                "type": "yield",
                "liquidity_tier": 1,
                "purchase_value": 3000,
                "current_value": 3000,
                "currency": "USD",
                "yield_rate": 0.04,
                "sale_penalty": 0.0,
            },
        ]
        engine = SimulationEngine(seed=42)
        engine.load_user_data(data)
        output = engine.run_simulation(90, create_snapshots=False)
        self.assertGreater(output["assets"]["nav"], 0)
        self.assertEqual(output["assets"]["asset_count"], 1)

    def test_with_liabilities(self):
        data = self._user_data()
        data["liabilities"] = [
            {
                "name": "Car Loan",
                "type": "loan",
                "original_balance": 15000,
                "remaining_balance": 12000,
                "currency": "USD",
                "due_date": "2028-01-01",
                "interest_rate": 0.06,
                "penalty_rate": 0.02,
            },
        ]
        engine = SimulationEngine(seed=42)
        engine.load_user_data(data)
        output = engine.run_simulation(30, create_snapshots=False)
        self.assertIsNotNone(output)


# ===================================================================
# 15. SQLite Database Layer
# ===================================================================

class TestFutureWalletDB(unittest.TestCase):
    """Tests for the SQLite persistence layer."""

    def setUp(self):
        self.db = FutureWalletDB(":memory:")

    def tearDown(self):
        self.db.close()

    def test_create_simulation_run(self):
        sim_id = self.db.create_simulation_run(42, date(2026, 1, 1), 365)
        self.assertIsNotNone(sim_id)
        run = self.db.get_simulation_run(sim_id)
        self.assertEqual(run["seed"], 42)
        self.assertEqual(run["num_days"], 365)

    def test_list_simulation_runs(self):
        self.db.create_simulation_run(1, date(2026, 1, 1))
        self.db.create_simulation_run(2, date(2026, 1, 1))
        runs = self.db.list_simulation_runs()
        self.assertEqual(len(runs), 2)

    def test_exchange_rates_crud(self):
        self.db.save_exchange_rate(
            date(2026, 1, 1), "USD", "EUR", Decimal("0.85"),
        )
        rates = self.db.get_exchange_rates_for_date(date(2026, 1, 1))
        self.assertIn(("USD", "EUR"), rates)
        self.assertEqual(rates[("USD", "EUR")], Decimal("0.85"))

    def test_exchange_rates_bulk(self):
        bulk = [
            (date(2026, 1, 1), "USD", "EUR", Decimal("0.85")),
            (date(2026, 1, 1), "USD", "GBP", Decimal("0.75")),
        ]
        self.db.save_exchange_rates_bulk(bulk)
        currencies = self.db.get_supported_currencies()
        self.assertIn("USD", currencies)
        self.assertIn("EUR", currencies)
        self.assertIn("GBP", currencies)

    def test_daily_balances(self):
        sim_id = self.db.create_simulation_run(42, date(2026, 1, 1))
        self.db.save_daily_balances(sim_id, 0, {"USD": Decimal("10000")})
        balances = self.db.get_daily_balances(sim_id, 0)
        self.assertEqual(balances["USD"], Decimal("10000"))

    def test_daily_history(self):
        sim_id = self.db.create_simulation_run(42, date(2026, 1, 1))
        self.db.save_daily_record(
            sim_id, 0, date(2026, 1, 1),
            Decimal("10000"), Decimal("0"), Decimal("0"),
            650.0, "Stable", "Content", 50.0,
        )
        history = self.db.get_daily_history(sim_id)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["total_balance"], Decimal("10000"))

    def test_balance_history_list(self):
        sim_id = self.db.create_simulation_run(42, date(2026, 1, 1))
        for day in range(10):
            self.db.save_daily_record(
                sim_id, day, date(2026, 1, 1),
                Decimal(str(1000 + day * 10)), Decimal("0"), Decimal("0"),
            )
        bal_list = self.db.get_balance_history(sim_id)
        self.assertEqual(len(bal_list), 10)
        self.assertEqual(bal_list[0], Decimal("1000"))
        # Test last_n
        last3 = self.db.get_balance_history(sim_id, last_n=3)
        self.assertEqual(len(last3), 3)

    def test_shocks(self):
        sim_id = self.db.create_simulation_run(42, date(2026, 1, 1))
        shock = FinancialShock(10, "expense_spike", Decimal("500"))
        self.db.save_shock(sim_id, shock)
        shocks = self.db.get_shocks(sim_id)
        self.assertEqual(len(shocks), 1)
        self.assertEqual(shocks[0].day, 10)
        self.assertEqual(shocks[0].magnitude, Decimal("500"))

    def test_snapshots(self):
        sim_id = self.db.create_simulation_run(42, date(2026, 1, 1))
        blob = b"test_state_bytes"
        self.db.save_snapshot(sim_id, 0, blob)
        restored = self.db.get_snapshot(sim_id, 0)
        self.assertEqual(restored, blob)
        self.assertIsNone(self.db.get_snapshot(sim_id, 999))

    def test_snapshot_days(self):
        sim_id = self.db.create_simulation_run(42, date(2026, 1, 1))
        self.db.save_snapshot(sim_id, 0, b"a")
        self.db.save_snapshot(sim_id, 30, b"b")
        self.db.save_snapshot(sim_id, 60, b"c")
        days = self.db.list_snapshot_days(sim_id)
        self.assertEqual(days, [0, 30, 60])

    def test_simulation_output(self):
        sim_id = self.db.create_simulation_run(42, date(2026, 1, 1))
        output = {"finality": {"balance_expected": 15000}}
        self.db.save_simulation_output(sim_id, output)
        restored = self.db.get_simulation_output(sim_id)
        self.assertEqual(restored["finality"]["balance_expected"], 15000)

    def test_assets_crud(self):
        sim_id = self.db.create_simulation_run(42, date(2026, 1, 1))
        asset = Asset(
            component_id="a1", name="Cash", asset_type=AssetType.LIQUID,
            liquidity_tier=LiquidityTier.IMMEDIATE,
            purchase_value=Money(Decimal("5000"), "USD"),
            current_value=Money(Decimal("5000"), "USD"),
            currency="USD",
        )
        self.db.save_asset(sim_id, asset)
        assets_data = self.db.get_assets(sim_id)
        self.assertEqual(len(assets_data), 1)
        self.assertEqual(assets_data[0]["name"], "Cash")
        self.assertEqual(assets_data[0]["current_value"], Decimal("5000"))

    def test_liabilities_crud(self):
        sim_id = self.db.create_simulation_run(42, date(2026, 1, 1))
        liab = Liability(
            "Car Loan", "loan", Decimal("15000"), Decimal("12000"),
            "USD", date(2028, 1, 1), 0.06, 0.02,
        )
        self.db.save_liability(sim_id, liab)
        liabs = self.db.get_liabilities(sim_id)
        self.assertEqual(len(liabs), 1)
        self.assertEqual(liabs[0]["name"], "Car Loan")

    def test_components(self):
        sim_id = self.db.create_simulation_run(42, date(2026, 1, 1))
        self.db.save_component(
            sim_id, "income_salary", "IncomeComponent",
            {"amount": "5000", "currency": "USD"},
        )
        components = self.db.get_components(sim_id)
        self.assertEqual(len(components), 1)
        self.assertEqual(components[0]["component_type"], "IncomeComponent")

    def test_context_manager(self):
        with FutureWalletDB(":memory:") as db:
            sim_id = db.create_simulation_run(42, date(2026, 1, 1))
            self.assertIsNotNone(sim_id)


class TestDBIntegration(unittest.TestCase):
    """Tests that DB-backed subsystems work correctly together."""

    def test_state_manager_with_db(self):
        db = FutureWalletDB(":memory:")
        sim_id = db.create_simulation_run(42, date(2026, 1, 1))
        sm = StateManager(db=db, simulation_id=sim_id)

        state = SimulationState(
            current_day=10,
            simulation_date=date(2026, 1, 11),
            balances={"USD": Decimal("1000")},
            assets=[], liabilities=[],
            credit_score=650.0, shock_resilience_index=50.0,
            financial_vibe="Stable", pet_state="Content",
            shock_history=[], recovery_metrics=RecoveryMetrics(0, 0, 0, 50),
            rng_state={}, component_graph=None,
        )
        sm.create_snapshot(state)

        # Clear in-memory cache to force DB read
        sm.snapshots.clear()

        restored = sm.restore_snapshot(10)
        self.assertEqual(restored.current_day, 10)
        self.assertEqual(restored.balances["USD"], Decimal("1000"))
        db.close()

    def test_memory_system_with_db(self):
        db = FutureWalletDB(":memory:")
        sim_id = db.create_simulation_run(42, date(2026, 1, 1))
        ms = MemorySystem(db=db, simulation_id=sim_id)

        for i in range(60):
            ms.add_day_data(i, Decimal("5000"), Decimal("100"), Decimal("200"))

        # Shocks persisted to DB
        db_shocks = db.get_shocks(sim_id)
        # (may or may not have shocks depending on data — just assert no crash)
        self.assertIsInstance(db_shocks, list)
        db.close()

    def test_currency_engine_with_db(self):
        db = FutureWalletDB(":memory:")
        engine = CurrencyEngine(db=db)
        engine.load_exchange_rates([
            {"date": "2026-01-01", "from": "USD", "to": "EUR", "rate": 0.85},
        ])
        # Verify rates persisted
        rates = db.get_exchange_rates_for_date(date(2026, 1, 1))
        self.assertIn(("USD", "EUR"), rates)
        self.assertEqual(rates[("USD", "EUR")], Decimal("0.85"))
        db.close()

    def test_portfolio_engine_with_db(self):
        db = FutureWalletDB(":memory:")
        sim_id = db.create_simulation_run(42, date(2026, 1, 1))
        pe = PortfolioEngine(db=db, simulation_id=sim_id)

        asset = Asset(
            component_id="a1", name="Cash", asset_type=AssetType.LIQUID,
            liquidity_tier=LiquidityTier.IMMEDIATE,
            purchase_value=Money(Decimal("5000"), "USD"),
            current_value=Money(Decimal("5000"), "USD"),
            currency="USD",
        )
        pe.assets.append(asset)
        pe._persist_assets()

        assets_data = db.get_assets(sim_id)
        self.assertEqual(len(assets_data), 1)
        self.assertEqual(assets_data[0]["current_value"], Decimal("5000"))
        db.close()

    def test_full_simulation_with_db(self):
        """Run a full simulation and verify DB persistence."""
        engine = SimulationEngine(seed=42, db_path=":memory:")
        engine.load_user_data({
            "initial_balance": {"USD": 10000},
            "income": [
                {"id": "salary", "amount": 5000, "currency": "USD",
                 "frequency_days": 30},
            ],
            "expenses": [
                {"id": "rent", "amount": 1500, "currency": "USD",
                 "frequency_days": 30, "category": "housing"},
            ],
            "exchange_rates": [
                {"date": "2026-01-01", "from": "USD", "to": "EUR",
                 "rate": 0.85},
            ],
        })

        output = engine.run_simulation(
            num_days=60, create_snapshots=True, snapshot_interval=30,
        )

        db = engine.db
        sim_id = engine.simulation_id

        # Verify simulation run recorded
        run = db.get_simulation_run(sim_id)
        self.assertEqual(run["seed"], 42)
        self.assertEqual(run["num_days"], 60)

        # Verify daily history
        history = db.get_daily_history(sim_id)
        self.assertEqual(len(history), 60)

        # Verify snapshots stored
        snap_days = db.list_snapshot_days(sim_id)
        self.assertIn(0, snap_days)
        self.assertIn(30, snap_days)

        # Verify output stored
        saved_output = db.get_simulation_output(sim_id)
        self.assertIsNotNone(saved_output)
        self.assertIn("finality", saved_output)

        # Verify exchange rates persisted
        rates = db.get_exchange_rates_for_date(date(2026, 1, 1))
        self.assertIn(("USD", "EUR"), rates)

        # Verify components persisted
        components = db.get_components(sim_id)
        self.assertGreater(len(components), 0)


# ===================================================================
# Main
# ===================================================================

if __name__ == "__main__":
    unittest.main()
