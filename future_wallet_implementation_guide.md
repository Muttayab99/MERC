# Future Wallet: Complete Implementation Guide
## High-Fidelity Financial Projection & Simulation Engine

**Version:** 1.0  
**Target:** DATAFEST'26  
**Date:** February 12, 2026

---

## Table of Contents

1. [System Architecture Overview](#1-system-architecture-overview)
2. [Core Data Structures](#2-core-data-structures)
3. [Multi-Currency & Exchange Dynamics](#3-multi-currency--exchange-dynamics)
4. [Asset Portfolio & Liquidity Engine](#4-asset-portfolio--liquidity-engine)
5. [Credit & Taxation Subsystems](#5-credit--taxation-subsystems)
6. [Dependency Graph Resolution](#6-dependency-graph-resolution)
7. [Long-Term Memory & Metrics](#7-long-term-memory--metrics)
8. [Simulation Branching & State Management](#8-simulation-branching--state-management)
9. [Output Generation](#9-output-generation)
10. [Validation & Testing](#10-validation--testing)
11. [Performance Optimization](#11-performance-optimization)

---

## 1. System Architecture Overview

### 1.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   Simulation Engine                      │
│  ┌────────────────────────────────────────────────────┐ │
│  │         Deterministic State Manager                │ │
│  │  (Seed-based RNG, State Snapshots, Rollback)      │ │
│  └────────────────────────────────────────────────────┘ │
│                          ↓                               │
│  ┌────────────────────────────────────────────────────┐ │
│  │          Dependency Graph Resolver                 │ │
│  │  (DAG Topological Sort, Cycle Detection)          │ │
│  └────────────────────────────────────────────────────┘ │
│                          ↓                               │
│  ┌──────────┬──────────┬──────────┬──────────┐         │
│  │ Currency │  Assets  │  Credit  │ Taxation │         │
│  │  Engine  │  Engine  │  Engine  │  Engine  │         │
│  └──────────┴──────────┴──────────┴──────────┘         │
│                          ↓                               │
│  ┌────────────────────────────────────────────────────┐ │
│  │          Metrics & Memory System                   │ │
│  │  (Rolling Windows, Vibe Calculation, Pet State)   │ │
│  └────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

### 1.2 Design Principles

**Determinism:**
- Use seeded random number generators (e.g., Mersenne Twister with fixed seed)
- Store and restore complete state at any timestamp
- No system clock dependencies for state transitions
- All external data (exchange rates, market data) must be pre-loaded

**Daily Granularity:**
- Minimum time unit: 1 day
- All computations operate on day boundaries
- Events scheduled to specific day indices

**Modularity:**
- Each subsystem is a self-contained component
- Clear interfaces between components
- Dependencies explicitly declared

---

## 2. Core Data Structures

### 2.1 Base State Container

```python
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from datetime import date
from decimal import Decimal
import numpy as np

@dataclass
class SimulationState:
    """Complete state snapshot for a single point in time"""
    
    # Temporal
    current_day: int  # Days since simulation start
    simulation_date: date
    
    # Financial Core
    balances: Dict[str, Decimal]  # currency -> amount
    assets: List['Asset']
    liabilities: List['Liability']
    
    # Behavioral
    credit_score: float
    shock_resilience_index: float
    financial_vibe: str  # "Thriving", "Stable", "Stressed", "Critical"
    pet_state: str  # Visual metaphor state
    
    # Memory
    shock_history: List['FinancialShock']
    recovery_metrics: 'RecoveryMetrics'
    
    # Metadata
    rng_state: np.random.RandomState
    component_graph: 'DependencyGraph'

@dataclass
class Money:
    """Precise currency representation"""
    amount: Decimal
    currency: str
    
    def convert_to(self, target_currency: str, exchange_rate: Decimal) -> 'Money':
        """Convert with full precision"""
        return Money(
            amount=self.amount * exchange_rate,
            currency=target_currency
        )
```

### 2.2 Component Base Class

```python
from abc import ABC, abstractmethod
from typing import Set

class FinancialComponent(ABC):
    """Base class for all financial components"""
    
    def __init__(self, component_id: str):
        self.id = component_id
        self.dependencies: Set[str] = set()
        self.is_active = True
        
    @abstractmethod
    def compute(self, state: SimulationState) -> SimulationState:
        """
        Execute daily computation
        Returns modified state
        """
        pass
    
    @abstractmethod
    def get_dependencies(self) -> Set[str]:
        """Return component IDs this depends on"""
        pass
    
    @abstractmethod
    def validate_state(self, state: SimulationState) -> bool:
        """Validate component-specific invariants"""
        pass
```

---

## 3. Multi-Currency & Exchange Dynamics

### 3.1 Exchange Rate Management

```python
@dataclass
class ExchangeRateTable:
    """Daily exchange rate snapshot"""
    date: date
    rates: Dict[tuple[str, str], Decimal]  # (from, to) -> rate
    
    def get_rate(self, from_currency: str, to_currency: str) -> Decimal:
        """Get conversion rate with triangulation support"""
        if from_currency == to_currency:
            return Decimal('1.0')
        
        # Direct rate
        if (from_currency, to_currency) in self.rates:
            return self.rates[(from_currency, to_currency)]
        
        # Inverse rate
        if (to_currency, from_currency) in self.rates:
            return Decimal('1.0') / self.rates[(to_currency, from_currency)]
        
        # Triangulation through USD (or other base currency)
        base = "USD"
        if from_currency != base and to_currency != base:
            rate_to_base = self.get_rate(from_currency, base)
            rate_from_base = self.get_rate(base, to_currency)
            return rate_to_base * rate_from_base
        
        raise ValueError(f"No conversion path from {from_currency} to {to_currency}")

class CurrencyEngine:
    """Manages multi-currency operations"""
    
    def __init__(self):
        self.historical_rates: Dict[date, ExchangeRateTable] = {}
        self.supported_currencies: Set[str] = set()
        
    def load_exchange_rates(self, rates_data: List[Dict]):
        """
        Pre-load all exchange rate data
        rates_data format: [
            {"date": "2026-01-01", "from": "USD", "to": "EUR", "rate": 0.85},
            ...
        ]
        """
        for entry in rates_data:
            date_key = date.fromisoformat(entry['date'])
            if date_key not in self.historical_rates:
                self.historical_rates[date_key] = ExchangeRateTable(
                    date=date_key,
                    rates={}
                )
            
            pair = (entry['from'], entry['to'])
            self.historical_rates[date_key].rates[pair] = Decimal(str(entry['rate']))
            self.supported_currencies.add(entry['from'])
            self.supported_currencies.add(entry['to'])
    
    def convert(self, money: Money, to_currency: str, 
                conversion_date: date) -> Money:
        """
        Convert currency at specific date
        CRITICAL: This is where precision must be maintained
        """
        if conversion_date not in self.historical_rates:
            raise ValueError(f"No exchange rate data for {conversion_date}")
        
        rate_table = self.historical_rates[conversion_date]
        rate = rate_table.get_rate(money.currency, to_currency)
        
        # Use Decimal for precision
        converted_amount = money.amount * rate
        
        return Money(amount=converted_amount, currency=to_currency)
    
    def normalize_balances(self, balances: Dict[str, Decimal], 
                          base_currency: str,
                          conversion_date: date) -> Decimal:
        """Convert all balances to single currency for comparison"""
        total = Decimal('0')
        
        for currency, amount in balances.items():
            money = Money(amount=amount, currency=currency)
            converted = self.convert(money, base_currency, conversion_date)
            total += converted.amount
        
        return total
```

### 3.2 Transaction Processing

```python
class Transaction:
    """Atomic financial transaction"""
    
    def __init__(self, amount: Money, transaction_type: str, 
                 category: str, description: str):
        self.amount = amount
        self.type = transaction_type  # "income", "expense", "transfer"
        self.category = category
        self.description = description
        self.timestamp: Optional[date] = None
    
    def execute(self, state: SimulationState, currency_engine: CurrencyEngine) -> SimulationState:
        """
        Execute transaction and update state
        Handles currency conversion at realization time
        """
        # Convert to account's base currency if needed
        base_currency = "USD"  # Or user's primary currency
        
        if self.amount.currency != base_currency:
            converted = currency_engine.convert(
                self.amount, 
                base_currency, 
                state.simulation_date
            )
        else:
            converted = self.amount
        
        # Update balance
        if self.type == "income":
            state.balances[base_currency] = \
                state.balances.get(base_currency, Decimal('0')) + converted.amount
        elif self.type == "expense":
            state.balances[base_currency] = \
                state.balances.get(base_currency, Decimal('0')) - converted.amount
        
        return state
```

---

## 4. Asset Portfolio & Liquidity Engine

### 4.1 Asset Types & Behaviors

```python
from enum import Enum

class AssetType(Enum):
    LIQUID = "liquid"
    ILLIQUID = "illiquid"
    YIELD_GENERATING = "yield"
    VOLATILE = "volatile"

class LiquidityTier(Enum):
    IMMEDIATE = 0  # Cash, checking accounts
    SAME_DAY = 1   # Savings, money market
    SHORT_TERM = 7  # Bonds, CDs with early withdrawal
    MEDIUM_TERM = 30  # Stocks (settlement time)
    LONG_TERM = 90  # Real estate, private equity
    LOCKED = 365  # Retirement accounts with penalties

@dataclass
class Asset(FinancialComponent):
    """Individual asset representation"""
    
    name: str
    asset_type: AssetType
    liquidity_tier: LiquidityTier
    
    # Value tracking
    purchase_value: Money
    current_value: Money
    currency: str
    
    # Behavioral parameters
    volatility_factor: float  # Daily std deviation
    yield_rate: float  # Annual yield (if applicable)
    
    # Liquidation parameters
    sale_penalty: float  # % fee for early liquidation
    is_locked: bool
    lock_expiry: Optional[date]
    
    # Tax tracking
    unrealized_gains: Decimal
    realized_gains: Decimal
    
    def update_value(self, day: int, rng: np.random.RandomState) -> None:
        """
        Update asset value based on volatility
        Uses deterministic random walk
        """
        if self.asset_type == AssetType.VOLATILE:
            # Geometric Brownian Motion for price evolution
            daily_return = rng.normal(0, self.volatility_factor)
            growth_factor = Decimal(str(1 + daily_return))
            
            new_amount = self.current_value.amount * growth_factor
            self.current_value = Money(new_amount, self.currency)
            
            # Update unrealized gains
            self.unrealized_gains = new_amount - self.purchase_value.amount
    
    def apply_yield(self, days_elapsed: int) -> Decimal:
        """Calculate and apply yield for yield-generating assets"""
        if self.asset_type == AssetType.YIELD_GENERATING:
            # Daily compound interest
            daily_rate = (1 + self.yield_rate) ** (1/365) - 1
            growth = self.current_value.amount * Decimal(str(daily_rate)) * days_elapsed
            self.current_value.amount += growth
            return growth
        return Decimal('0')
    
    def can_liquidate(self, current_date: date) -> bool:
        """Check if asset can be sold"""
        if self.is_locked:
            if self.lock_expiry is None:
                return False
            return current_date >= self.lock_expiry
        return True
    
    def liquidate(self, current_date: date, amount: Optional[Decimal] = None) -> Money:
        """
        Sell asset (partial or full)
        Returns cash proceeds after penalties
        """
        if not self.can_liquidate(current_date):
            raise ValueError(f"Asset {self.name} is locked until {self.lock_expiry}")
        
        # Determine amount to sell
        sell_amount = amount if amount else self.current_value.amount
        
        # Apply penalty
        penalty = sell_amount * Decimal(str(self.sale_penalty))
        net_proceeds = sell_amount - penalty
        
        # Track realized gains
        portion_sold = sell_amount / self.current_value.amount
        gain_realized = self.unrealized_gains * portion_sold
        self.realized_gains += gain_realized
        self.unrealized_gains -= gain_realized
        
        # Update current value
        self.current_value.amount -= sell_amount
        
        return Money(net_proceeds, self.currency)

class PortfolioEngine:
    """Manages asset portfolio and liquidity"""
    
    def __init__(self):
        self.assets: List[Asset] = []
    
    def calculate_nav(self, base_currency: str, 
                     currency_engine: CurrencyEngine,
                     current_date: date) -> Decimal:
        """Calculate Net Asset Value in base currency"""
        total = Decimal('0')
        
        for asset in self.assets:
            if asset.current_value.currency != base_currency:
                converted = currency_engine.convert(
                    asset.current_value,
                    base_currency,
                    current_date
                )
                total += converted.amount
            else:
                total += asset.current_value.amount
        
        return total
    
    def calculate_liquid_ratio(self, base_currency: str,
                              currency_engine: CurrencyEngine,
                              current_date: date) -> float:
        """
        Calculate ratio of liquid assets to total NAV
        Liquid = IMMEDIATE + SAME_DAY tiers
        """
        liquid_value = Decimal('0')
        total_value = Decimal('0')
        
        for asset in self.assets:
            # Convert to base currency
            value = asset.current_value
            if value.currency != base_currency:
                value = currency_engine.convert(value, base_currency, current_date)
            
            total_value += value.amount
            
            if asset.liquidity_tier in [LiquidityTier.IMMEDIATE, LiquidityTier.SAME_DAY]:
                liquid_value += value.amount
        
        if total_value == 0:
            return 0.0
        
        return float(liquid_value / total_value)
    
    def auto_liquidate_for_deficit(self, 
                                   deficit: Decimal,
                                   base_currency: str,
                                   current_date: date,
                                   currency_engine: CurrencyEngine) -> Decimal:
        """
        Automatically sell assets to cover deficit
        Priority: Most liquid first, then by lowest penalty
        """
        # Sort by liquidity tier, then by sale penalty
        sorted_assets = sorted(
            [a for a in self.assets if a.can_liquidate(current_date)],
            key=lambda x: (x.liquidity_tier.value, x.sale_penalty)
        )
        
        total_raised = Decimal('0')
        
        for asset in sorted_assets:
            if total_raised >= deficit:
                break
            
            # Liquidate entire asset
            proceeds = asset.liquidate(current_date)
            
            # Convert to base currency
            if proceeds.currency != base_currency:
                proceeds = currency_engine.convert(
                    proceeds, base_currency, current_date
                )
            
            total_raised += proceeds.amount
        
        return total_raised
    
    def update_all_assets(self, current_day: int, 
                         rng: np.random.RandomState) -> None:
        """Daily update of all asset values"""
        for asset in self.assets:
            asset.update_value(current_day, rng)
            asset.apply_yield(1)  # 1 day elapsed
```

---

## 5. Credit & Taxation Subsystems

### 5.1 Credit Score Evolution

```python
@dataclass
class CreditMetrics:
    """Metrics used in credit score calculation"""
    debt_ratio: float  # Total debt / Total assets
    payment_punctuality: float  # % of on-time payments (0-1)
    credit_utilization: float  # Used credit / Total credit available
    payment_history_length: int  # Days since first credit event
    recent_restructuring: int  # Number of restructuring events in last 90 days
    hard_inquiries: int  # Credit checks in last 6 months

class CreditEngine:
    """Credit score calculation and evolution"""
    
    def __init__(self):
        self.base_score = 650  # Starting credit score
        self.min_score = 300
        self.max_score = 850
        
    def calculate_score(self, metrics: CreditMetrics, 
                       previous_score: float) -> float:
        """
        Calculate credit score using weighted factors
        Based on FICO-like model
        """
        # Weights
        WEIGHTS = {
            'payment_history': 0.35,
            'debt_ratio': 0.30,
            'credit_utilization': 0.15,
            'history_length': 0.10,
            'restructuring': 0.05,
            'inquiries': 0.05
        }
        
        # Component scores (0-100 scale)
        payment_score = metrics.payment_punctuality * 100
        
        # Debt ratio: lower is better (inverse)
        debt_score = max(0, 100 - (metrics.debt_ratio * 100))
        
        # Credit utilization: < 30% is ideal
        if metrics.credit_utilization < 0.3:
            util_score = 100
        elif metrics.credit_utilization < 0.7:
            util_score = 70
        else:
            util_score = 30
        
        # History length: logarithmic growth
        history_score = min(100, (np.log(max(1, metrics.payment_history_length)) / np.log(3650)) * 100)
        
        # Restructuring penalty
        restructuring_score = max(0, 100 - (metrics.recent_restructuring * 20))
        
        # Hard inquiries penalty
        inquiry_score = max(0, 100 - (metrics.hard_inquiries * 10))
        
        # Weighted sum
        raw_score = (
            payment_score * WEIGHTS['payment_history'] +
            debt_score * WEIGHTS['debt_ratio'] +
            util_score * WEIGHTS['credit_utilization'] +
            history_score * WEIGHTS['history_length'] +
            restructuring_score * WEIGHTS['restructuring'] +
            inquiry_score * WEIGHTS['inquiries']
        )
        
        # Convert to credit score scale (300-850)
        new_score = self.min_score + (raw_score / 100) * (self.max_score - self.min_score)
        
        # Smooth transition: don't change more than 50 points per day
        max_daily_change = 50
        if abs(new_score - previous_score) > max_daily_change:
            direction = 1 if new_score > previous_score else -1
            new_score = previous_score + (direction * max_daily_change)
        
        return round(new_score, 2)
    
    def compute_debt_ratio(self, state: SimulationState,
                          base_currency: str,
                          currency_engine: CurrencyEngine,
                          portfolio_engine: PortfolioEngine) -> float:
        """Calculate total debt to total assets ratio"""
        total_debt = Decimal('0')
        for liability in state.liabilities:
            # Convert to base currency
            debt_money = Money(liability.remaining_balance, liability.currency)
            if debt_money.currency != base_currency:
                debt_money = currency_engine.convert(
                    debt_money, base_currency, state.simulation_date
                )
            total_debt += debt_money.amount
        
        total_assets = portfolio_engine.calculate_nav(
            base_currency, currency_engine, state.simulation_date
        )
        
        if total_assets == 0:
            return 1.0 if total_debt > 0 else 0.0
        
        return float(total_debt / total_assets)
```

### 5.2 Taxation System

```python
@dataclass
class TaxBracket:
    """Progressive tax bracket"""
    lower_bound: Decimal
    upper_bound: Optional[Decimal]  # None for highest bracket
    rate: float

class TaxationEngine:
    """Handles tax calculations and liabilities"""
    
    def __init__(self, country_code: str = "US"):
        self.country_code = country_code
        self.income_brackets: List[TaxBracket] = []
        self.capital_gains_rates: Dict[str, float] = {}  # "short_term", "long_term"
        self.load_tax_rules(country_code)
    
    def load_tax_rules(self, country_code: str):
        """Load country-specific tax rules"""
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
                "short_term": 0.22,  # Same as ordinary income
                "long_term": 0.15    # Preferential rate
            }
    
    def calculate_income_tax(self, annual_income: Decimal) -> Decimal:
        """Calculate progressive income tax"""
        tax_owed = Decimal('0')
        remaining_income = annual_income
        
        for bracket in self.income_brackets:
            if remaining_income <= 0:
                break
            
            # Calculate taxable amount in this bracket
            if bracket.upper_bound is None:
                taxable_in_bracket = remaining_income
            else:
                bracket_size = bracket.upper_bound - bracket.lower_bound
                taxable_in_bracket = min(remaining_income, bracket_size)
            
            # Calculate tax for this bracket
            tax_in_bracket = taxable_in_bracket * Decimal(str(bracket.rate))
            tax_owed += tax_in_bracket
            
            remaining_income -= taxable_in_bracket
        
        return tax_owed
    
    def calculate_capital_gains_tax(self, 
                                   realized_gains: Decimal,
                                   holding_period_days: int) -> Decimal:
        """
        Calculate tax on realized capital gains
        Distinction between short-term (<365 days) and long-term (>=365 days)
        """
        if realized_gains <= 0:
            return Decimal('0')
        
        if holding_period_days < 365:
            rate = self.capital_gains_rates["short_term"]
        else:
            rate = self.capital_gains_rates["long_term"]
        
        return realized_gains * Decimal(str(rate))
    
    def calculate_annual_tax_liability(self, 
                                      state: SimulationState,
                                      annual_income: Decimal,
                                      portfolio_engine: PortfolioEngine) -> Decimal:
        """Calculate total tax liability for the year"""
        # Income tax
        income_tax = self.calculate_income_tax(annual_income)
        
        # Capital gains tax
        total_capital_gains = Decimal('0')
        for asset in portfolio_engine.assets:
            if asset.realized_gains > 0:
                # Simplified: assume holding period is current_day
                holding_days = state.current_day
                cg_tax = self.calculate_capital_gains_tax(
                    asset.realized_gains,
                    holding_days
                )
                total_capital_gains += cg_tax
        
        return income_tax + total_capital_gains
    
    def create_tax_liability(self, 
                            tax_amount: Decimal,
                            due_date: date,
                            currency: str) -> 'Liability':
        """Create a liability for tax payment"""
        return Liability(
            name="Tax Payment",
            liability_type="tax",
            original_balance=tax_amount,
            remaining_balance=tax_amount,
            currency=currency,
            due_date=due_date,
            interest_rate=0.0,  # No interest on timely tax payments
            penalty_rate=0.05   # 5% penalty for late payment
        )
```

---

## 6. Dependency Graph Resolution

### 6.1 DAG Implementation

```python
from collections import defaultdict, deque
from typing import List, Set, Dict

class DependencyGraph:
    """Directed Acyclic Graph for component dependencies"""
    
    def __init__(self):
        self.nodes: Dict[str, FinancialComponent] = {}
        self.edges: Dict[str, Set[str]] = defaultdict(set)  # node -> dependencies
        self.reverse_edges: Dict[str, Set[str]] = defaultdict(set)  # node -> dependents
    
    def add_component(self, component: FinancialComponent):
        """Add a component to the graph"""
        self.nodes[component.id] = component
        
        # Register dependencies
        for dep_id in component.get_dependencies():
            self.edges[component.id].add(dep_id)
            self.reverse_edges[dep_id].add(component.id)
    
    def remove_component(self, component_id: str):
        """Remove a component from the graph"""
        if component_id not in self.nodes:
            return
        
        # Remove from nodes
        del self.nodes[component_id]
        
        # Remove edges
        if component_id in self.edges:
            for dep_id in self.edges[component_id]:
                self.reverse_edges[dep_id].discard(component_id)
            del self.edges[component_id]
        
        # Remove reverse edges
        if component_id in self.reverse_edges:
            for dependent_id in self.reverse_edges[component_id]:
                self.edges[dependent_id].discard(component_id)
            del self.reverse_edges[component_id]
    
    def detect_cycles(self) -> Optional[List[str]]:
        """
        Detect cycles in the graph using DFS
        Returns cycle path if found, None otherwise
        """
        visited = set()
        rec_stack = set()
        
        def dfs(node: str, path: List[str]) -> Optional[List[str]]:
            visited.add(node)
            rec_stack.add(node)
            path.append(node)
            
            for neighbor in self.edges.get(node, []):
                if neighbor not in visited:
                    cycle = dfs(neighbor, path.copy())
                    if cycle:
                        return cycle
                elif neighbor in rec_stack:
                    # Found cycle
                    cycle_start = path.index(neighbor)
                    return path[cycle_start:] + [neighbor]
            
            rec_stack.remove(node)
            return None
        
        for node in self.nodes:
            if node not in visited:
                cycle = dfs(node, [])
                if cycle:
                    return cycle
        
        return None
    
    def topological_sort(self) -> List[str]:
        """
        Return topologically sorted list of component IDs
        Dependencies come before dependents
        """
        # Check for cycles
        cycle = self.detect_cycles()
        if cycle:
            raise ValueError(f"Cycle detected in dependency graph: {' -> '.join(cycle)}")
        
        # Kahn's algorithm
        in_degree = {node: len(self.edges.get(node, [])) for node in self.nodes}
        queue = deque([node for node, degree in in_degree.items() if degree == 0])
        sorted_nodes = []
        
        while queue:
            node = queue.popleft()
            sorted_nodes.append(node)
            
            # Reduce in-degree for dependents
            for dependent in self.reverse_edges.get(node, []):
                in_degree[dependent] -= 1
                if in_degree[dependent] == 0:
                    queue.append(dependent)
        
        if len(sorted_nodes) != len(self.nodes):
            raise ValueError("Graph has cycles or disconnected components")
        
        return sorted_nodes
    
    def execute_day(self, state: SimulationState) -> SimulationState:
        """
        Execute one day of simulation
        Components execute in dependency order
        """
        execution_order = self.topological_sort()
        
        for component_id in execution_order:
            component = self.nodes[component_id]
            
            if not component.is_active:
                continue
            
            # Execute component
            state = component.compute(state)
            
            # Validate state after execution
            if not component.validate_state(state):
                raise ValueError(f"Component {component_id} produced invalid state")
        
        return state
```

### 6.2 Example Component Implementations

```python
class IncomeComponent(FinancialComponent):
    """Processes recurring income"""
    
    def __init__(self, component_id: str, 
                 amount: Money, 
                 frequency_days: int):
        super().__init__(component_id)
        self.amount = amount
        self.frequency_days = frequency_days
        self.last_payment_day = 0
    
    def get_dependencies(self) -> Set[str]:
        return set()  # No dependencies
    
    def compute(self, state: SimulationState) -> SimulationState:
        """Add income on scheduled days"""
        if (state.current_day - self.last_payment_day) >= self.frequency_days:
            # Add income
            currency = self.amount.currency
            state.balances[currency] = \
                state.balances.get(currency, Decimal('0')) + self.amount.amount
            
            self.last_payment_day = state.current_day
        
        return state
    
    def validate_state(self, state: SimulationState) -> bool:
        return True

class ExpenseComponent(FinancialComponent):
    """Processes recurring expenses"""
    
    def __init__(self, component_id: str,
                 amount: Money,
                 frequency_days: int,
                 category: str):
        super().__init__(component_id)
        self.amount = amount
        self.frequency_days = frequency_days
        self.category = category
        self.last_payment_day = 0
        self.dependencies = {"liquidity_manager"}  # Needs liquidity check first
    
    def get_dependencies(self) -> Set[str]:
        return self.dependencies
    
    def compute(self, state: SimulationState) -> SimulationState:
        """Deduct expense on scheduled days"""
        if (state.current_day - self.last_payment_day) >= self.frequency_days:
            currency = self.amount.currency
            current_balance = state.balances.get(currency, Decimal('0'))
            
            if current_balance >= self.amount.amount:
                # Sufficient funds
                state.balances[currency] = current_balance - self.amount.amount
            else:
                # Trigger deficit handling (logged for liquidity manager)
                state.balances[currency] = current_balance - self.amount.amount
                # Negative balance will trigger auto-liquidation
            
            self.last_payment_day = state.current_day
        
        return state
    
    def validate_state(self, state: SimulationState) -> bool:
        return True

class LiquidityComponent(FinancialComponent):
    """Manages liquidity and auto-liquidation"""
    
    def __init__(self, component_id: str,
                 portfolio_engine: PortfolioEngine,
                 currency_engine: CurrencyEngine):
        super().__init__(component_id)
        self.portfolio_engine = portfolio_engine
        self.currency_engine = currency_engine
        self.dependencies = set()  # Executes before expenses
    
    def get_dependencies(self) -> Set[str]:
        return self.dependencies
    
    def compute(self, state: SimulationState) -> SimulationState:
        """Check for deficits and auto-liquidate if needed"""
        base_currency = "USD"
        
        # Check each currency balance
        for currency, balance in state.balances.items():
            if balance < 0:
                # Deficit detected
                deficit = abs(balance)
                
                # Convert to base currency for asset liquidation
                deficit_money = Money(deficit, currency)
                if currency != base_currency:
                    deficit_money = self.currency_engine.convert(
                        deficit_money, base_currency, state.simulation_date
                    )
                
                # Auto-liquidate assets
                raised = self.portfolio_engine.auto_liquidate_for_deficit(
                    deficit_money.amount,
                    base_currency,
                    state.simulation_date,
                    self.currency_engine
                )
                
                # Convert back to original currency and credit account
                if currency != base_currency:
                    raised_money = self.currency_engine.convert(
                        Money(raised, base_currency),
                        currency,
                        state.simulation_date
                    )
                    raised = raised_money.amount
                
                state.balances[currency] = state.balances[currency] + raised
        
        return state
    
    def validate_state(self, state: SimulationState) -> bool:
        # Ensure no currency has deficit after liquidation
        # (or deficit is acceptable if no assets left)
        return True
```

---

## 7. Long-Term Memory & Metrics

### 7.1 Financial Shock Detection

```python
@dataclass
class FinancialShock:
    """Record of a financial shock event"""
    day: int
    shock_type: str  # "expense_spike", "income_loss", "market_crash", "debt_default"
    magnitude: Decimal  # In base currency
    recovery_days: Optional[int] = None  # Days to recover to pre-shock level

class ShockDetector:
    """Detects and classifies financial shocks"""
    
    def __init__(self, sensitivity: float = 2.0):
        self.sensitivity = sensitivity  # Standard deviations for shock threshold
    
    def detect_expense_shock(self, 
                            current_expenses: Decimal,
                            historical_expenses: List[Decimal]) -> Optional[FinancialShock]:
        """Detect abnormal expense spikes"""
        if len(historical_expenses) < 30:
            return None  # Need baseline
        
        mean_expense = np.mean([float(e) for e in historical_expenses])
        std_expense = np.std([float(e) for e in historical_expenses])
        
        if float(current_expenses) > mean_expense + (self.sensitivity * std_expense):
            magnitude = current_expenses - Decimal(str(mean_expense))
            return FinancialShock(
                day=0,  # Set by caller
                shock_type="expense_spike",
                magnitude=magnitude
            )
        
        return None
    
    def detect_income_shock(self,
                           current_income: Decimal,
                           historical_income: List[Decimal]) -> Optional[FinancialShock]:
        """Detect income loss events"""
        if len(historical_income) < 30:
            return None
        
        mean_income = np.mean([float(i) for i in historical_income])
        std_income = np.std([float(i) for i in historical_income])
        
        if float(current_income) < mean_income - (self.sensitivity * std_income):
            magnitude = Decimal(str(mean_income)) - current_income
            return FinancialShock(
                day=0,
                shock_type="income_loss",
                magnitude=magnitude
            )
        
        return None

@dataclass
class RecoveryMetrics:
    """Metrics tracking recovery from financial shocks"""
    recovery_slope: float  # Rate of balance restoration ($/day)
    average_recovery_time: float  # Average days to recover from shocks
    shock_clustering_density: float  # Shocks per 90-day window
    resilience_score: float  # Overall resilience (0-100)

class MemorySystem:
    """Long-term memory and behavioral metrics"""
    
    def __init__(self, window_size: int = 365):
        self.window_size = window_size
        self.shock_history: List[FinancialShock] = []
        self.balance_history: List[Decimal] = []
        self.shock_detector = ShockDetector()
    
    def add_day_data(self, day: int, balance: Decimal, 
                    expenses: Decimal, income: Decimal):
        """Record daily data"""
        self.balance_history.append(balance)
        
        # Detect shocks
        if len(self.balance_history) >= 30:
            expense_shock = self.shock_detector.detect_expense_shock(
                expenses,
                self.balance_history[-30:]
            )
            if expense_shock:
                expense_shock.day = day
                self.shock_history.append(expense_shock)
            
            income_shock = self.shock_detector.detect_income_shock(
                income,
                self.balance_history[-30:]
            )
            if income_shock:
                income_shock.day = day
                self.shock_history.append(income_shock)
        
        # Maintain window
        if len(self.balance_history) > self.window_size:
            self.balance_history.pop(0)
    
    def calculate_recovery_metrics(self) -> RecoveryMetrics:
        """Calculate recovery metrics from shock history"""
        if not self.shock_history:
            return RecoveryMetrics(
                recovery_slope=0.0,
                average_recovery_time=0.0,
                shock_clustering_density=0.0,
                resilience_score=100.0
            )
        
        # Calculate recovery times
        recovery_times = []
        for shock in self.shock_history:
            if shock.recovery_days is not None:
                recovery_times.append(shock.recovery_days)
        
        avg_recovery = np.mean(recovery_times) if recovery_times else 0.0
        
        # Calculate shock clustering (shocks per 90 days)
        recent_shocks = [s for s in self.shock_history if s.day >= len(self.balance_history) - 90]
        clustering_density = len(recent_shocks) / 90.0
        
        # Calculate recovery slope
        if len(self.balance_history) >= 2:
            # Fit linear regression to recovery periods
            recovery_slope = np.mean(np.diff([float(b) for b in self.balance_history[-30:]]))
        else:
            recovery_slope = 0.0
        
        # Calculate resilience score (inverse of shock frequency and recovery time)
        resilience = 100.0 - (clustering_density * 10) - (avg_recovery / 10)
        resilience = max(0.0, min(100.0, resilience))
        
        return RecoveryMetrics(
            recovery_slope=recovery_slope,
            average_recovery_time=avg_recovery,
            shock_clustering_density=clustering_density,
            resilience_score=resilience
        )
    
    def calculate_financial_vibe(self, 
                                current_balance: Decimal,
                                nav: Decimal,
                                liquidity_ratio: float) -> str:
        """
        Calculate qualitative financial state
        Returns: "Thriving", "Stable", "Stressed", "Critical"
        """
        recovery_metrics = self.calculate_recovery_metrics()
        
        # Normalize balance relative to historical average
        avg_balance = np.mean([float(b) for b in self.balance_history]) if self.balance_history else 0
        balance_ratio = float(current_balance) / avg_balance if avg_balance > 0 else 1.0
        
        # Scoring system
        score = 0
        
        # Balance health (40 points)
        if balance_ratio > 1.5:
            score += 40
        elif balance_ratio > 1.0:
            score += 30
        elif balance_ratio > 0.5:
            score += 15
        elif balance_ratio > 0:
            score += 5
        
        # Liquidity (30 points)
        score += liquidity_ratio * 30
        
        # Resilience (30 points)
        score += (recovery_metrics.resilience_score / 100) * 30
        
        # Classify
        if score >= 75:
            return "Thriving"
        elif score >= 50:
            return "Stable"
        elif score >= 25:
            return "Stressed"
        else:
            return "Critical"
    
    def calculate_pet_state(self, financial_vibe: str,
                           recovery_metrics: RecoveryMetrics) -> str:
        """
        Calculate pet state (visual metaphor)
        Maps financial health to pet emotional state
        """
        mapping = {
            "Thriving": ["Happy", "Energetic", "Playful"],
            "Stable": ["Content", "Calm", "Healthy"],
            "Stressed": ["Anxious", "Worried", "Restless"],
            "Critical": ["Sick", "Weak", "Distressed"]
        }
        
        base_state = mapping.get(financial_vibe, ["Neutral"])[0]
        
        # Modify based on trend
        if recovery_metrics.recovery_slope > 100:
            return f"{base_state} (Improving)"
        elif recovery_metrics.recovery_slope < -100:
            return f"{base_state} (Declining)"
        else:
            return base_state
```

---

## 8. Simulation Branching & State Management

### 8.1 State Snapshotting

```python
import pickle
import copy
from typing import Dict, Any

class StateManager:
    """Manages simulation state snapshots and branching"""
    
    def __init__(self):
        self.snapshots: Dict[int, bytes] = {}  # day -> serialized state
        self.branches: Dict[str, 'SimulationBranch'] = {}
    
    def create_snapshot(self, state: SimulationState) -> int:
        """
        Create a snapshot of current state
        Returns snapshot ID
        """
        snapshot_id = state.current_day
        
        # Deep copy state to avoid reference issues
        state_copy = copy.deepcopy(state)
        
        # Serialize state
        serialized = pickle.dumps(state_copy)
        
        self.snapshots[snapshot_id] = serialized
        
        return snapshot_id
    
    def restore_snapshot(self, snapshot_id: int) -> SimulationState:
        """Restore state from snapshot"""
        if snapshot_id not in self.snapshots:
            raise ValueError(f"Snapshot {snapshot_id} not found")
        
        serialized = self.snapshots[snapshot_id]
        state = pickle.loads(serialized)
        
        return state
    
    def create_branch(self, branch_name: str,
                     snapshot_id: int,
                     modifications: Dict[str, Any]) -> 'SimulationBranch':
        """
        Create a new simulation branch from a snapshot
        Modifications: changes to apply to the branched state
        """
        # Restore base state
        base_state = self.restore_snapshot(snapshot_id)
        
        # Apply modifications
        for key, value in modifications.items():
            if hasattr(base_state, key):
                setattr(base_state, key, value)
        
        # Create branch
        branch = SimulationBranch(
            name=branch_name,
            base_snapshot_id=snapshot_id,
            initial_state=base_state
        )
        
        self.branches[branch_name] = branch
        
        return branch
    
    def compare_branches(self, branch_a: str, branch_b: str,
                        day: int) -> Dict[str, Any]:
        """
        Compare two branches at a specific day
        Returns dictionary of differences
        """
        if branch_a not in self.branches or branch_b not in self.branches:
            raise ValueError("One or both branches not found")
        
        state_a = self.branches[branch_a].get_state_at_day(day)
        state_b = self.branches[branch_b].get_state_at_day(day)
        
        differences = {}
        
        # Compare balances
        for currency in set(state_a.balances.keys()) | set(state_b.balances.keys()):
            balance_a = state_a.balances.get(currency, Decimal('0'))
            balance_b = state_b.balances.get(currency, Decimal('0'))
            if balance_a != balance_b:
                differences[f"balance_{currency}"] = {
                    branch_a: balance_a,
                    branch_b: balance_b,
                    "delta": balance_b - balance_a
                }
        
        # Compare credit scores
        if state_a.credit_score != state_b.credit_score:
            differences["credit_score"] = {
                branch_a: state_a.credit_score,
                branch_b: state_b.credit_score,
                "delta": state_b.credit_score - state_a.credit_score
            }
        
        # Compare NAV
        differences["nav_comparison"] = {
            branch_a: len(state_a.assets),
            branch_b: len(state_b.assets)
        }
        
        return differences

@dataclass
class SimulationBranch:
    """A branched simulation timeline"""
    name: str
    base_snapshot_id: int
    initial_state: SimulationState
    timeline: List[SimulationState] = field(default_factory=list)
    
    def run_to_day(self, target_day: int, 
                   dependency_graph: DependencyGraph) -> SimulationState:
        """Run simulation from initial state to target day"""
        current_state = copy.deepcopy(self.initial_state)
        self.timeline = [current_state]
        
        while current_state.current_day < target_day:
            # Execute one day
            current_state.current_day += 1
            current_state.simulation_date = current_state.simulation_date + timedelta(days=1)
            
            current_state = dependency_graph.execute_day(current_state)
            
            self.timeline.append(copy.deepcopy(current_state))
        
        return current_state
    
    def get_state_at_day(self, day: int) -> SimulationState:
        """Get state at specific day in branch timeline"""
        if day >= len(self.timeline):
            raise ValueError(f"Day {day} not yet simulated in branch {self.name}")
        
        return self.timeline[day]
```

### 8.2 Deterministic RNG Management

```python
class DeterministicRNG:
    """Wrapper for deterministic random number generation"""
    
    def __init__(self, seed: int):
        self.seed = seed
        self.rng = np.random.RandomState(seed)
        self.call_count = 0
    
    def random(self) -> float:
        """Generate random float [0, 1)"""
        self.call_count += 1
        return self.rng.random()
    
    def normal(self, mu: float = 0.0, sigma: float = 1.0) -> float:
        """Generate normal random variable"""
        self.call_count += 1
        return self.rng.normal(mu, sigma)
    
    def randint(self, low: int, high: int) -> int:
        """Generate random integer [low, high)"""
        self.call_count += 1
        return self.rng.randint(low, high)
    
    def get_state(self) -> Dict[str, Any]:
        """Get complete RNG state for serialization"""
        return {
            "seed": self.seed,
            "call_count": self.call_count,
            "state": self.rng.get_state()
        }
    
    def set_state(self, state_dict: Dict[str, Any]):
        """Restore RNG state"""
        self.seed = state_dict["seed"]
        self.call_count = state_dict["call_count"]
        self.rng.set_state(state_dict["state"])
```

---

## 9. Output Generation

### 9.1 Statistical Trajectory Analysis

```python
from scipy import stats

class TrajectoryAnalyzer:
    """Analyzes simulation trajectories and generates statistics"""
    
    def __init__(self):
        pass
    
    def calculate_final_balance_distribution(self, 
                                             branches: List[SimulationBranch],
                                             base_currency: str) -> Dict[str, Decimal]:
        """
        Calculate statistical distribution of final balances
        Returns: Expected value, 5th percentile, 95th percentile
        """
        final_balances = []
        
        for branch in branches:
            final_state = branch.timeline[-1]
            balance = final_state.balances.get(base_currency, Decimal('0'))
            final_balances.append(float(balance))
        
        # Calculate statistics
        return {
            "expected": Decimal(str(np.mean(final_balances))),
            "p5": Decimal(str(np.percentile(final_balances, 5))),
            "p95": Decimal(str(np.percentile(final_balances, 95))),
            "median": Decimal(str(np.median(final_balances))),
            "std": Decimal(str(np.std(final_balances)))
        }
    
    def calculate_collapse_probability(self,
                                       branches: List[SimulationBranch],
                                       threshold: Decimal = Decimal('0')) -> Dict[str, Any]:
        """
        Calculate probability of financial collapse (balance < threshold)
        Returns probability and temporal density
        """
        total_branches = len(branches)
        collapsed_branches = 0
        collapse_days = []
        
        for branch in branches:
            for day, state in enumerate(branch.timeline):
                total_balance = sum(state.balances.values())
                if total_balance < threshold:
                    collapsed_branches += 1
                    collapse_days.append(day)
                    break
        
        probability = collapsed_branches / total_branches
        
        # Temporal density: distribution of collapse timing
        if collapse_days:
            density, bins = np.histogram(collapse_days, bins=20)
            temporal_density = {
                "bins": bins.tolist(),
                "density": density.tolist()
            }
        else:
            temporal_density = None
        
        return {
            "probability": probability,
            "temporal_density": temporal_density,
            "mean_collapse_day": np.mean(collapse_days) if collapse_days else None
        }

class OutputGenerator:
    """Generates required output data packets"""
    
    def __init__(self, 
                 trajectory_analyzer: TrajectoryAnalyzer,
                 memory_system: MemorySystem,
                 portfolio_engine: PortfolioEngine,
                 currency_engine: CurrencyEngine):
        self.analyzer = trajectory_analyzer
        self.memory = memory_system
        self.portfolio = portfolio_engine
        self.currency = currency_engine
    
    def generate_output_packet(self,
                               final_state: SimulationState,
                               all_branches: List[SimulationBranch],
                               base_currency: str) -> Dict[str, Any]:
        """
        Generate complete output packet as per specification
        """
        # Calculate balance distribution
        balance_dist = self.analyzer.calculate_final_balance_distribution(
            all_branches, base_currency
        )
        
        # Calculate collapse probability
        collapse_stats = self.analyzer.calculate_collapse_probability(all_branches)
        
        # Calculate NAV
        nav = self.portfolio.calculate_nav(
            base_currency,
            self.currency,
            final_state.simulation_date
        )
        
        # Calculate liquidity ratio
        liquidity_ratio = self.portfolio.calculate_liquid_ratio(
            base_currency,
            self.currency,
            final_state.simulation_date
        )
        
        # Get recovery metrics
        recovery_metrics = self.memory.calculate_recovery_metrics()
        
        # Compile output packet
        output = {
            "finality": {
                "balance_expected": float(balance_dist["expected"]),
                "balance_p5": float(balance_dist["p5"]),
                "balance_p95": float(balance_dist["p95"]),
                "balance_median": float(balance_dist["median"]),
                "balance_std": float(balance_dist["std"])
            },
            "risk": {
                "collapse_probability": collapse_stats["probability"],
                "mean_collapse_day": collapse_stats["mean_collapse_day"],
                "temporal_density": collapse_stats["temporal_density"]
            },
            "health": {
                "financial_vibe": final_state.financial_vibe,
                "pet_state": final_state.pet_state,
                "recovery_slope": recovery_metrics.recovery_slope
            },
            "scores": {
                "credit_score": final_state.credit_score,
                "shock_resilience_index": final_state.shock_resilience_index,
                "resilience_score": recovery_metrics.resilience_score
            },
            "assets": {
                "nav": float(nav),
                "liquidity_ratio": liquidity_ratio,
                "asset_count": len(self.portfolio.assets)
            },
            "metadata": {
                "simulation_days": final_state.current_day,
                "end_date": final_state.simulation_date.isoformat(),
                "base_currency": base_currency,
                "branches_analyzed": len(all_branches)
            }
        }
        
        return output
```

---

## 10. Validation & Testing

### 10.1 Validation Framework

```python
class ValidationEngine:
    """Validates simulation compliance with requirements"""
    
    def __init__(self):
        self.validation_errors: List[str] = []
    
    def validate_determinism(self, 
                            seed: int,
                            input_data: Dict[str, Any],
                            num_runs: int = 3) -> bool:
        """
        Validate that identical seeds produce identical outputs
        """
        results = []
        
        for i in range(num_runs):
            # Run simulation with same seed and inputs
            sim = SimulationEngine(seed=seed)
            sim.load_inputs(input_data)
            output = sim.run()
            results.append(output)
        
        # Compare all results
        for i in range(1, num_runs):
            if not self._deep_equal(results[0], results[i]):
                self.validation_errors.append(
                    f"Determinism violation: Run 0 and Run {i} produced different outputs"
                )
                return False
        
        return True
    
    def validate_currency_precision(self,
                                    state: SimulationState,
                                    currency_engine: CurrencyEngine) -> bool:
        """
        Validate that currency conversions maintain precision
        Test round-trip conversions
        """
        base_currency = "USD"
        test_amount = Money(Decimal("1000.00"), base_currency)
        
        # Convert to another currency and back
        for target_currency in currency_engine.supported_currencies:
            if target_currency == base_currency:
                continue
            
            # Forward conversion
            converted = currency_engine.convert(
                test_amount,
                target_currency,
                state.simulation_date
            )
            
            # Reverse conversion
            back_converted = currency_engine.convert(
                converted,
                base_currency,
                state.simulation_date
            )
            
            # Check precision (allow tiny floating point error)
            diff = abs(back_converted.amount - test_amount.amount)
            if diff > Decimal("0.01"):  # 1 cent tolerance
                self.validation_errors.append(
                    f"Currency precision drift: {base_currency} -> {target_currency} -> {base_currency} "
                    f"resulted in {diff} difference"
                )
                return False
        
        return True
    
    def validate_snapshot_restoration(self,
                                     state_manager: StateManager,
                                     dependency_graph: DependencyGraph) -> bool:
        """
        Validate that snapshot restoration produces identical trajectories
        """
        # Run simulation to day 100
        sim = SimulationEngine(seed=42)
        state = sim.run_to_day(100)
        
        # Create snapshot at day 50
        snapshot_id = state_manager.create_snapshot(
            sim.get_state_at_day(50)
        )
        
        # Continue original simulation to day 100
        original_state_100 = state
        
        # Restore from snapshot and run to day 100
        restored_state = state_manager.restore_snapshot(snapshot_id)
        
        sim2 = SimulationEngine(seed=42)
        sim2.set_state(restored_state)
        restored_state_100 = sim2.run_to_day(100)
        
        # Compare states
        if not self._states_equal(original_state_100, restored_state_100):
            self.validation_errors.append(
                "Snapshot restoration divergence: restored trajectory differs from original"
            )
            return False
        
        return True
    
    def validate_tax_alignment(self,
                              final_state: SimulationState,
                              portfolio_engine: PortfolioEngine,
                              taxation_engine: TaxationEngine) -> bool:
        """
        Validate that tax liabilities align with realized gains
        """
        # Calculate expected tax based on realized gains
        total_realized_gains = Decimal('0')
        for asset in portfolio_engine.assets:
            total_realized_gains += asset.realized_gains
        
        # Calculate expected tax
        expected_tax = taxation_engine.calculate_capital_gains_tax(
            total_realized_gains,
            365  # Assume long-term for this test
        )
        
        # Find tax liabilities in state
        actual_tax = Decimal('0')
        for liability in final_state.liabilities:
            if liability.liability_type == "tax":
                actual_tax += liability.remaining_balance
        
        # Allow small rounding difference
        diff = abs(expected_tax - actual_tax)
        if diff > Decimal("1.00"):
            self.validation_errors.append(
                f"Tax alignment error: Expected {expected_tax}, found {actual_tax}"
            )
            return False
        
        return True
    
    def validate_dependency_resolution(self,
                                      dependency_graph: DependencyGraph) -> bool:
        """
        Validate that dependency graph has no cycles
        """
        try:
            dependency_graph.topological_sort()
            return True
        except ValueError as e:
            self.validation_errors.append(f"Dependency graph error: {str(e)}")
            return False
    
    def run_all_validations(self,
                           simulation: 'SimulationEngine') -> bool:
        """Run complete validation suite"""
        self.validation_errors = []
        
        validations = [
            self.validate_determinism(simulation.seed, simulation.input_data),
            self.validate_currency_precision(simulation.state, simulation.currency_engine),
            self.validate_snapshot_restoration(simulation.state_manager, simulation.dependency_graph),
            self.validate_tax_alignment(simulation.state, simulation.portfolio_engine, simulation.taxation_engine),
            self.validate_dependency_resolution(simulation.dependency_graph)
        ]
        
        return all(validations)
    
    def _deep_equal(self, obj1: Any, obj2: Any) -> bool:
        """Deep equality comparison"""
        if isinstance(obj1, Decimal) and isinstance(obj2, Decimal):
            return abs(obj1 - obj2) < Decimal("0.000001")
        elif isinstance(obj1, dict) and isinstance(obj2, dict):
            if obj1.keys() != obj2.keys():
                return False
            return all(self._deep_equal(obj1[k], obj2[k]) for k in obj1.keys())
        elif isinstance(obj1, list) and isinstance(obj2, list):
            if len(obj1) != len(obj2):
                return False
            return all(self._deep_equal(a, b) for a, b in zip(obj1, obj2))
        else:
            return obj1 == obj2
    
    def _states_equal(self, state1: SimulationState, state2: SimulationState) -> bool:
        """Compare two simulation states"""
        return (
            state1.current_day == state2.current_day and
            state1.simulation_date == state2.simulation_date and
            self._deep_equal(state1.balances, state2.balances) and
            state1.credit_score == state2.credit_score
        )
```

### 10.2 Unit Test Examples

```python
import unittest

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
    
    def test_triangulation(self):
        money = Money(Decimal("100.00"), "EUR")
        converted = self.engine.convert(money, "GBP", date(2026, 2, 12))
        
        # EUR -> USD -> GBP
        # 100 EUR = 117.65 USD (1/0.85)
        # 117.65 USD = 88.24 GBP (117.65 * 0.75)
        expected = Decimal("100.00") / Decimal("0.85") * Decimal("0.75")
        
        self.assertAlmostEqual(converted.amount, expected, places=2)
    
    def test_round_trip_precision(self):
        money = Money(Decimal("1000.00"), "USD")
        
        # USD -> EUR -> USD
        eur = self.engine.convert(money, "EUR", date(2026, 2, 12))
        back_to_usd = self.engine.convert(eur, "USD", date(2026, 2, 12))
        
        diff = abs(back_to_usd.amount - money.amount)
        self.assertLess(diff, Decimal("0.01"))

class TestDependencyGraph(unittest.TestCase):
    
    def test_topological_sort(self):
        graph = DependencyGraph()
        
        # Create components with dependencies
        # A -> B -> C (C depends on B, B depends on A)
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
        
        # Create circular dependency: A -> B -> A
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
```

---

## 11. Performance Optimization

### 11.1 Optimization Strategies

```python
class OptimizedSimulationEngine:
    """Performance-optimized simulation engine"""
    
    def __init__(self, seed: int):
        self.seed = seed
        self.rng = DeterministicRNG(seed)
        
        # Caching
        self.exchange_rate_cache: Dict[tuple, Decimal] = {}
        self.nav_cache: Dict[int, Decimal] = {}
        
        # Batch processing
        self.batch_size = 30  # Process 30 days at once
    
    def cache_exchange_rate(self, from_curr: str, to_curr: str, 
                           date_key: date, rate: Decimal):
        """Cache exchange rate lookups"""
        cache_key = (from_curr, to_curr, date_key)
        self.exchange_rate_cache[cache_key] = rate
    
    def get_cached_exchange_rate(self, from_curr: str, to_curr: str,
                                date_key: date) -> Optional[Decimal]:
        """Retrieve cached exchange rate"""
        cache_key = (from_curr, to_curr, date_key)
        return self.exchange_rate_cache.get(cache_key)
    
    def batch_process_days(self, start_day: int, end_day: int,
                          state: SimulationState,
                          dependency_graph: DependencyGraph) -> SimulationState:
        """
        Process multiple days in batch for efficiency
        """
        for day in range(start_day, end_day):
            state.current_day = day
            state = dependency_graph.execute_day(state)
        
        return state
    
    def parallel_branch_execution(self, 
                                 branches: List[SimulationBranch],
                                 target_day: int,
                                 dependency_graph: DependencyGraph) -> List[SimulationBranch]:
        """
        Execute multiple branches in parallel (multiprocessing)
        """
        from multiprocessing import Pool, cpu_count
        
        def run_branch(branch_data):
            branch, target, graph = branch_data
            return branch.run_to_day(target, graph)
        
        with Pool(cpu_count()) as pool:
            branch_data = [(b, target_day, dependency_graph) for b in branches]
            results = pool.map(run_branch, branch_data)
        
        return results
```

### 11.2 Memory Management

```python
class MemoryEfficientState:
    """Memory-efficient state storage using deltas"""
    
    def __init__(self, initial_state: SimulationState):
        self.base_state = initial_state
        self.deltas: List[Dict[str, Any]] = []
    
    def store_delta(self, day: int, changes: Dict[str, Any]):
        """Store only changes from base state"""
        self.deltas.append({
            "day": day,
            "changes": changes
        })
    
    def reconstruct_state(self, day: int) -> SimulationState:
        """Reconstruct state at specific day from deltas"""
        state = copy.deepcopy(self.base_state)
        
        for delta in self.deltas:
            if delta["day"] <= day:
                for key, value in delta["changes"].items():
                    if hasattr(state, key):
                        setattr(state, key, value)
        
        return state
```

---

## 12. Complete Simulation Engine Integration

### 12.1 Main Simulation Engine

```python
from datetime import datetime, timedelta

class SimulationEngine:
    """Main simulation engine integrating all components"""
    
    def __init__(self, seed: int = 42, start_date: date = date.today()):
        # Core components
        self.seed = seed
        self.rng = DeterministicRNG(seed)
        self.start_date = start_date
        
        # Engines
        self.currency_engine = CurrencyEngine()
        self.portfolio_engine = PortfolioEngine()
        self.credit_engine = CreditEngine()
        self.taxation_engine = TaxationEngine()
        
        # Systems
        self.dependency_graph = DependencyGraph()
        self.memory_system = MemorySystem()
        self.state_manager = StateManager()
        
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
            component_graph=self.dependency_graph
        )
        
        # Output
        self.trajectory_analyzer = TrajectoryAnalyzer()
        self.output_generator = OutputGenerator(
            self.trajectory_analyzer,
            self.memory_system,
            self.portfolio_engine,
            self.currency_engine
        )
        
        # Validation
        self.validator = ValidationEngine()
    
    def load_user_data(self, user_data: Dict[str, Any]):
        """
        Load user financial data
        Expected format:
        {
            "initial_balance": {"USD": 5000, "EUR": 1000},
            "income": [...],
            "expenses": [...],
            "assets": [...],
            "liabilities": [...],
            "exchange_rates": [...]
        }
        """
        # Load balances
        for currency, amount in user_data.get("initial_balance", {}).items():
            self.state.balances[currency] = Decimal(str(amount))
        
        # Load exchange rates
        self.currency_engine.load_exchange_rates(user_data.get("exchange_rates", []))
        
        # Create income components
        for income in user_data.get("income", []):
            component = IncomeComponent(
                component_id=f"income_{income['id']}",
                amount=Money(Decimal(str(income['amount'])), income['currency']),
                frequency_days=income['frequency_days']
            )
            self.dependency_graph.add_component(component)
        
        # Create expense components
        for expense in user_data.get("expenses", []):
            component = ExpenseComponent(
                component_id=f"expense_{expense['id']}",
                amount=Money(Decimal(str(expense['amount'])), expense['currency']),
                frequency_days=expense['frequency_days'],
                category=expense['category']
            )
            self.dependency_graph.add_component(component)
        
        # Load assets
        for asset_data in user_data.get("assets", []):
            asset = Asset(
                id=f"asset_{asset_data['id']}",
                name=asset_data['name'],
                asset_type=AssetType(asset_data['type']),
                liquidity_tier=LiquidityTier(asset_data['liquidity_tier']),
                purchase_value=Money(Decimal(str(asset_data['purchase_value'])), asset_data['currency']),
                current_value=Money(Decimal(str(asset_data['current_value'])), asset_data['currency']),
                currency=asset_data['currency'],
                volatility_factor=asset_data.get('volatility', 0.0),
                yield_rate=asset_data.get('yield_rate', 0.0),
                sale_penalty=asset_data.get('sale_penalty', 0.0),
                is_locked=asset_data.get('is_locked', False),
                lock_expiry=date.fromisoformat(asset_data['lock_expiry']) if asset_data.get('lock_expiry') else None,
                unrealized_gains=Decimal('0'),
                realized_gains=Decimal('0')
            )
            self.portfolio_engine.assets.append(asset)
    
    def run_simulation(self, num_days: int, 
                      create_snapshots: bool = True,
                      snapshot_interval: int = 30) -> Dict[str, Any]:
        """
        Run complete simulation
        """
        print(f"Starting simulation for {num_days} days with seed {self.seed}")
        
        for day in range(num_days):
            # Update day
            self.state.current_day = day
            self.state.simulation_date = self.start_date + timedelta(days=day)
            
            # Execute daily computations
            self.state = self.dependency_graph.execute_day(self.state)
            
            # Update asset values
            self.portfolio_engine.update_all_assets(day, self.rng.rng)
            
            # Update credit score
            metrics = self._calculate_credit_metrics()
            self.state.credit_score = self.credit_engine.calculate_score(
                metrics, self.state.credit_score
            )
            
            # Update memory system
            base_currency = "USD"
            total_balance = self.currency_engine.normalize_balances(
                self.state.balances, base_currency, self.state.simulation_date
            )
            self.memory_system.add_day_data(day, total_balance, Decimal('0'), Decimal('0'))
            
            # Update financial vibe
            nav = self.portfolio_engine.calculate_nav(
                base_currency, self.currency_engine, self.state.simulation_date
            )
            liquidity_ratio = self.portfolio_engine.calculate_liquid_ratio(
                base_currency, self.currency_engine, self.state.simulation_date
            )
            self.state.financial_vibe = self.memory_system.calculate_financial_vibe(
                total_balance, nav, liquidity_ratio
            )
            
            # Update pet state
            recovery_metrics = self.memory_system.calculate_recovery_metrics()
            self.state.pet_state = self.memory_system.calculate_pet_state(
                self.state.financial_vibe, recovery_metrics
            )
            
            # Create snapshots
            if create_snapshots and day % snapshot_interval == 0:
                self.state_manager.create_snapshot(self.state)
            
            # Progress update
            if day % 100 == 0:
                print(f"Day {day}/{num_days} - Balance: {total_balance} USD")
        
        # Generate output packet
        output = self.output_generator.generate_output_packet(
            self.state,
            [SimulationBranch("main", 0, self.state, [self.state])],
            "USD"
        )
        
        return output
    
    def run_monte_carlo(self, num_simulations: int, num_days: int) -> Dict[str, Any]:
        """
        Run Monte Carlo simulation with multiple random trajectories
        """
        branches = []
        
        for i in range(num_simulations):
            # Create new seed for each branch
            branch_seed = self.seed + i
            
            # Create branch
            branch = self.state_manager.create_branch(
                f"mc_{i}",
                0,
                {"rng_state": DeterministicRNG(branch_seed).get_state()}
            )
            
            # Run branch
            branch.run_to_day(num_days, self.dependency_graph)
            branches.append(branch)
            
            print(f"Monte Carlo {i+1}/{num_simulations} complete")
        
        # Generate comprehensive output
        output = self.output_generator.generate_output_packet(
            branches[0].timeline[-1],
            branches,
            "USD"
        )
        
        return output
    
    def _calculate_credit_metrics(self) -> CreditMetrics:
        """Calculate metrics for credit score"""
        debt_ratio = self.credit_engine.compute_debt_ratio(
            self.state, "USD", self.currency_engine, self.portfolio_engine
        )
        
        return CreditMetrics(
            debt_ratio=debt_ratio,
            payment_punctuality=0.95,  # Placeholder
            credit_utilization=0.3,     # Placeholder
            payment_history_length=self.state.current_day,
            recent_restructuring=0,
            hard_inquiries=0
        )

# Example usage
if __name__ == "__main__":
    # Initialize engine
    engine = SimulationEngine(seed=42, start_date=date(2026, 1, 1))
    
    # Load user data
    user_data = {
        "initial_balance": {"USD": 10000},
        "income": [
            {"id": "salary", "amount": 5000, "currency": "USD", "frequency_days": 30}
        ],
        "expenses": [
            {"id": "rent", "amount": 1500, "currency": "USD", "frequency_days": 30, "category": "housing"},
            {"id": "food", "amount": 500, "currency": "USD", "frequency_days": 7, "category": "food"}
        ],
        "assets": [],
        "liabilities": [],
        "exchange_rates": [
            {"date": "2026-01-01", "from": "USD", "to": "EUR", "rate": 0.85}
        ]
    }
    
    engine.load_user_data(user_data)
    
    # Run simulation
    output = engine.run_simulation(num_days=365)
    
    # Print results
    print("\n=== SIMULATION RESULTS ===")
    print(f"Final Balance (Expected): ${output['finality']['balance_expected']:.2f}")
    print(f"Credit Score: {output['scores']['credit_score']:.0f}")
    print(f"Financial Vibe: {output['health']['financial_vibe']}")
    print(f"Pet State: {output['health']['pet_state']}")
    
    # Run validations
    validator = ValidationEngine()
    if validator.run_all_validations(engine):
        print("\n✓ All validations passed")
    else:
        print("\n✗ Validation errors:")
        for error in validator.validation_errors:
            print(f"  - {error}")
```

---

## 13. Implementation Checklist

### Phase 1: Foundation (Week 1)
- [ ] Implement core data structures (SimulationState, Money, Component base class)
- [ ] Implement DeterministicRNG wrapper
- [ ] Create basic CurrencyEngine with exchange rate loading
- [ ] Write unit tests for currency conversions

### Phase 2: Components (Week 2)
- [ ] Implement IncomeComponent, ExpenseComponent
- [ ] Create Asset class with all behavioral parameters
- [ ] Implement PortfolioEngine with NAV calculation
- [ ] Build DependencyGraph with topological sort
- [ ] Test component execution order

### Phase 3: Advanced Systems (Week 3)
- [ ] Implement CreditEngine with score calculation
- [ ] Create TaxationEngine with progressive brackets
- [ ] Build MemorySystem with shock detection
- [ ] Implement financial vibe calculation
- [ ] Test long-term metrics

### Phase 4: State Management (Week 4)
- [ ] Implement StateManager with snapshot/restore
- [ ] Create branching functionality
- [ ] Build comparison tools
- [ ] Test determinism with multiple runs

### Phase 5: Output & Validation (Week 5)
- [ ] Implement TrajectoryAnalyzer
- [ ] Create OutputGenerator
- [ ] Build ValidationEngine
- [ ] Write comprehensive test suite
- [ ] Performance optimization

### Phase 6: Integration & Testing (Week 6)
- [ ] Integrate all components into SimulationEngine
- [ ] Implement Monte Carlo simulation
- [ ] Run full validation suite
- [ ] Performance benchmarking
- [ ] Documentation finalization

---

## 14. API Reference

### Quick Start Example

```python
from future_wallet import SimulationEngine

# Initialize
engine = SimulationEngine(seed=42)

# Load data
engine.load_user_data({
    "initial_balance": {"USD": 10000},
    "income": [{"id": "salary", "amount": 5000, "currency": "USD", "frequency_days": 30}],
    "expenses": [{"id": "rent", "amount": 1500, "currency": "USD", "frequency_days": 30, "category": "housing"}]
})

# Run simulation
result = engine.run_simulation(num_days=365)

# Access results
print(f"Expected final balance: ${result['finality']['balance_expected']}")
print(f"Collapse probability: {result['risk']['collapse_probability']:.2%}")
```

---

**End of Implementation Guide**

This comprehensive guide provides all necessary components to implement the Future Wallet system according to specification. Each section includes detailed code examples, architectural patterns, and validation criteria to ensure compliance with all requirements.
