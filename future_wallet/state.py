"""
State management: snapshots, branching, and branch comparison.
Snapshots are persisted to SQLite when a database handle is provided.
"""

from __future__ import annotations

import copy
import pickle
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from decimal import Decimal

from future_wallet.core import SimulationState
from future_wallet.dependency import DependencyGraph

if TYPE_CHECKING:
    from future_wallet.database import FutureWalletDB


# ---------------------------------------------------------------------------
# State Manager
# ---------------------------------------------------------------------------

class StateManager:
    """Manages simulation state snapshots and branching.

    If *db* and *simulation_id* are supplied, snapshots are persisted to
    SQLite.  Otherwise, they live in-memory (backward-compatible).
    """

    def __init__(
        self,
        db: Optional["FutureWalletDB"] = None,
        simulation_id: Optional[int] = None,
    ) -> None:
        self.db = db
        self.simulation_id = simulation_id
        self.snapshots: Dict[int, bytes] = {}          # in-memory fallback
        self.branches: Dict[str, SimulationBranch] = {}

    def create_snapshot(self, state: SimulationState) -> int:
        """Create a snapshot of current state. Returns snapshot ID (= day)."""
        snapshot_id = state.current_day
        state_copy = copy.deepcopy(state)
        serialized = pickle.dumps(state_copy)

        if self.db is not None and self.simulation_id is not None:
            self.db.save_snapshot(self.simulation_id, snapshot_id, serialized)
        # Always keep in local dict too (for fast in-process access)
        self.snapshots[snapshot_id] = serialized
        return snapshot_id

    def restore_snapshot(self, snapshot_id: int) -> SimulationState:
        """Restore state from snapshot (tries in-memory first, then DB)."""
        if snapshot_id in self.snapshots:
            return pickle.loads(self.snapshots[snapshot_id])

        if self.db is not None and self.simulation_id is not None:
            blob = self.db.get_snapshot(self.simulation_id, snapshot_id)
            if blob is not None:
                self.snapshots[snapshot_id] = blob  # cache locally
                return pickle.loads(blob)

        raise ValueError(f"Snapshot {snapshot_id} not found")

    def create_branch(
        self,
        branch_name: str,
        snapshot_id: int,
        modifications: Dict[str, Any],
    ) -> SimulationBranch:
        """
        Create a new simulation branch from a snapshot.
        *modifications*: attribute overrides to apply to the branched state.
        """
        base_state = self.restore_snapshot(snapshot_id)

        for key, value in modifications.items():
            if hasattr(base_state, key):
                setattr(base_state, key, value)

        branch = SimulationBranch(
            name=branch_name,
            base_snapshot_id=snapshot_id,
            initial_state=base_state,
        )

        self.branches[branch_name] = branch
        return branch

    def compare_branches(
        self,
        branch_a: str,
        branch_b: str,
        day: int,
    ) -> Dict[str, Any]:
        """Compare two branches at a specific day. Returns dict of differences."""
        if branch_a not in self.branches or branch_b not in self.branches:
            raise ValueError("One or both branches not found")

        state_a = self.branches[branch_a].get_state_at_day(day)
        state_b = self.branches[branch_b].get_state_at_day(day)

        differences: Dict[str, Any] = {}

        # Compare balances
        for currency in set(state_a.balances.keys()) | set(state_b.balances.keys()):
            balance_a = state_a.balances.get(currency, Decimal('0'))
            balance_b = state_b.balances.get(currency, Decimal('0'))
            if balance_a != balance_b:
                differences[f"balance_{currency}"] = {
                    branch_a: balance_a,
                    branch_b: balance_b,
                    "delta": balance_b - balance_a,
                }

        # Compare credit scores
        if state_a.credit_score != state_b.credit_score:
            differences["credit_score"] = {
                branch_a: state_a.credit_score,
                branch_b: state_b.credit_score,
                "delta": state_b.credit_score - state_a.credit_score,
            }

        # Compare NAV (asset counts as proxy)
        differences["nav_comparison"] = {
            branch_a: len(state_a.assets),
            branch_b: len(state_b.assets),
        }

        return differences


# ---------------------------------------------------------------------------
# Simulation Branch
# ---------------------------------------------------------------------------

@dataclass
class SimulationBranch:
    """A branched simulation timeline."""

    name: str
    base_snapshot_id: int
    initial_state: SimulationState
    timeline: List[SimulationState] = field(default_factory=list)

    def run_to_day(
        self,
        target_day: int,
        dependency_graph: DependencyGraph,
    ) -> SimulationState:
        """Run simulation from initial state to *target_day*."""
        current_state = copy.deepcopy(self.initial_state)
        self.timeline = [copy.deepcopy(current_state)]

        while current_state.current_day < target_day:
            current_state.current_day += 1
            current_state.simulation_date = (
                current_state.simulation_date + timedelta(days=1)
            )
            current_state = dependency_graph.execute_day(current_state)
            self.timeline.append(copy.deepcopy(current_state))

        return current_state

    def get_state_at_day(self, day: int) -> SimulationState:
        """Get state at specific day in branch timeline."""
        if day >= len(self.timeline):
            raise ValueError(
                f"Day {day} not yet simulated in branch {self.name}"
            )
        return self.timeline[day]
