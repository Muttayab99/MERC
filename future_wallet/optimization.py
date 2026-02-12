"""
Performance optimisation: caching, batch processing, parallel branches,
and delta-based memory-efficient state storage.
"""

from __future__ import annotations

import copy
from decimal import Decimal
from datetime import date
from typing import Any, Dict, List, Optional

from future_wallet.core import SimulationState
from future_wallet.rng import DeterministicRNG
from future_wallet.dependency import DependencyGraph
from future_wallet.state import SimulationBranch


# ---------------------------------------------------------------------------
# Optimised Simulation Engine
# ---------------------------------------------------------------------------

class OptimizedSimulationEngine:
    """Performance-optimised simulation engine with caching & batching."""

    def __init__(self, seed: int):
        self.seed = seed
        self.rng = DeterministicRNG(seed)

        # Caching
        self.exchange_rate_cache: Dict[tuple, Decimal] = {}
        self.nav_cache: Dict[int, Decimal] = {}

        # Batch processing
        self.batch_size: int = 30

    def cache_exchange_rate(
        self,
        from_curr: str,
        to_curr: str,
        date_key: date,
        rate: Decimal,
    ) -> None:
        """Cache exchange rate lookups."""
        cache_key = (from_curr, to_curr, date_key)
        self.exchange_rate_cache[cache_key] = rate

    def get_cached_exchange_rate(
        self,
        from_curr: str,
        to_curr: str,
        date_key: date,
    ) -> Optional[Decimal]:
        """Retrieve cached exchange rate."""
        cache_key = (from_curr, to_curr, date_key)
        return self.exchange_rate_cache.get(cache_key)

    def batch_process_days(
        self,
        start_day: int,
        end_day: int,
        state: SimulationState,
        dependency_graph: DependencyGraph,
    ) -> SimulationState:
        """Process multiple days in batch for efficiency."""
        for day in range(start_day, end_day):
            state.current_day = day
            state = dependency_graph.execute_day(state)
        return state

    def parallel_branch_execution(
        self,
        branches: List[SimulationBranch],
        target_day: int,
        dependency_graph: DependencyGraph,
    ) -> List[SimulationBranch]:
        """
        Execute multiple branches in parallel (multiprocessing).
        Falls back to sequential on platforms that don't support fork.
        """
        try:
            from multiprocessing import Pool, cpu_count

            def run_branch(branch_data):
                branch, target, graph = branch_data
                return branch.run_to_day(target, graph)

            with Pool(min(cpu_count(), len(branches))) as pool:
                branch_data = [
                    (b, target_day, dependency_graph) for b in branches
                ]
                results = pool.map(run_branch, branch_data)
            return results
        except Exception:
            # Fallback: sequential
            for branch in branches:
                branch.run_to_day(target_day, dependency_graph)
            return branches


# ---------------------------------------------------------------------------
# Memory Efficient State (delta storage)
# ---------------------------------------------------------------------------

class MemoryEfficientState:
    """Memory-efficient state storage using deltas."""

    def __init__(self, initial_state: SimulationState):
        self.base_state = initial_state
        self.deltas: List[Dict[str, Any]] = []

    def store_delta(self, day: int, changes: Dict[str, Any]) -> None:
        """Store only changes from base state."""
        self.deltas.append({"day": day, "changes": changes})

    def reconstruct_state(self, day: int) -> SimulationState:
        """Reconstruct state at specific day from deltas."""
        state = copy.deepcopy(self.base_state)
        for delta in self.deltas:
            if delta["day"] <= day:
                for key, value in delta["changes"].items():
                    if hasattr(state, key):
                        setattr(state, key, value)
        return state
