"""
Future Wallet: High-Fidelity Financial Projection & Simulation Engine
Version 1.0 - DATAFEST'26
"""

from future_wallet.core import (
    SimulationState, Money, FinancialComponent, Liability,
    RecoveryMetrics, FinancialShock
)
from future_wallet.rng import DeterministicRNG
from future_wallet.currency import ExchangeRateTable, CurrencyEngine, Transaction
from future_wallet.assets import AssetType, LiquidityTier, Asset, PortfolioEngine
from future_wallet.credit import CreditMetrics, CreditEngine
from future_wallet.taxation import TaxBracket, TaxationEngine
from future_wallet.dependency import DependencyGraph
from future_wallet.components import IncomeComponent, ExpenseComponent, LiquidityComponent
from future_wallet.memory import ShockDetector, MemorySystem
from future_wallet.state import StateManager, SimulationBranch
from future_wallet.output import TrajectoryAnalyzer, OutputGenerator
from future_wallet.validation import ValidationEngine
from future_wallet.optimization import OptimizedSimulationEngine, MemoryEfficientState
from future_wallet.database import FutureWalletDB
from future_wallet.engine import SimulationEngine

__version__ = "1.0"
__all__ = [
    "SimulationState", "Money", "FinancialComponent", "Liability",
    "RecoveryMetrics", "FinancialShock",
    "DeterministicRNG",
    "ExchangeRateTable", "CurrencyEngine", "Transaction",
    "AssetType", "LiquidityTier", "Asset", "PortfolioEngine",
    "CreditMetrics", "CreditEngine",
    "TaxBracket", "TaxationEngine",
    "DependencyGraph",
    "IncomeComponent", "ExpenseComponent", "LiquidityComponent",
    "ShockDetector", "MemorySystem",
    "StateManager", "SimulationBranch",
    "TrajectoryAnalyzer", "OutputGenerator",
    "ValidationEngine",
    "OptimizedSimulationEngine", "MemoryEfficientState",
    "FutureWalletDB",
    "SimulationEngine",
]
