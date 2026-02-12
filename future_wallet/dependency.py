"""
Dependency Graph resolution – DAG topological sort with cycle detection.
"""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Dict, List, Optional, Set

from future_wallet.core import FinancialComponent, SimulationState


class DependencyGraph:
    """Directed Acyclic Graph for component dependency resolution."""

    def __init__(self) -> None:
        self.nodes: Dict[str, FinancialComponent] = {}
        self.edges: Dict[str, Set[str]] = defaultdict(set)          # node -> dependencies
        self.reverse_edges: Dict[str, Set[str]] = defaultdict(set)  # node -> dependents

    # ------------------------------------------------------------------
    # Graph mutation
    # ------------------------------------------------------------------

    def add_component(self, component: FinancialComponent) -> None:
        """Add a component to the graph."""
        self.nodes[component.id] = component

        for dep_id in component.get_dependencies():
            self.edges[component.id].add(dep_id)
            self.reverse_edges[dep_id].add(component.id)

    def remove_component(self, component_id: str) -> None:
        """Remove a component from the graph."""
        if component_id not in self.nodes:
            return

        del self.nodes[component_id]

        if component_id in self.edges:
            for dep_id in self.edges[component_id]:
                self.reverse_edges[dep_id].discard(component_id)
            del self.edges[component_id]

        if component_id in self.reverse_edges:
            for dependent_id in self.reverse_edges[component_id]:
                self.edges[dependent_id].discard(component_id)
            del self.reverse_edges[component_id]

    # ------------------------------------------------------------------
    # Cycle detection (DFS)
    # ------------------------------------------------------------------

    def detect_cycles(self) -> Optional[List[str]]:
        """Detect cycles using DFS.  Returns cycle path if found, else None."""
        visited: Set[str] = set()
        rec_stack: Set[str] = set()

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

    # ------------------------------------------------------------------
    # Topological sort (Kahn's algorithm)
    # ------------------------------------------------------------------

    def topological_sort(self) -> List[str]:
        """
        Return topologically sorted list of component IDs.
        Dependencies come before dependents.
        """
        cycle = self.detect_cycles()
        if cycle:
            raise ValueError(
                f"Cycle detected in dependency graph: {' -> '.join(cycle)}"
            )

        in_degree: Dict[str, int] = {
            node: len(self.edges.get(node, set()))
            for node in self.nodes
        }
        queue: deque[str] = deque(
            node for node, degree in in_degree.items() if degree == 0
        )
        sorted_nodes: List[str] = []

        while queue:
            node = queue.popleft()
            sorted_nodes.append(node)

            for dependent in self.reverse_edges.get(node, []):
                in_degree[dependent] -= 1
                if in_degree[dependent] == 0:
                    queue.append(dependent)

        if len(sorted_nodes) != len(self.nodes):
            raise ValueError("Graph has cycles or disconnected components")

        return sorted_nodes

    # ------------------------------------------------------------------
    # Daily execution
    # ------------------------------------------------------------------

    def execute_day(self, state: SimulationState) -> SimulationState:
        """
        Execute one day of simulation.
        Components execute in dependency order.
        """
        execution_order = self.topological_sort()

        for component_id in execution_order:
            component = self.nodes[component_id]

            if not component.is_active:
                continue

            state = component.compute(state)

            if not component.validate_state(state):
                raise ValueError(
                    f"Component {component_id} produced invalid state"
                )

        return state
