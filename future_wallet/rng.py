"""
Deterministic random number generation for reproducible simulations.
"""

from __future__ import annotations

from typing import Dict, Any

import numpy as np


class DeterministicRNG:
    """Wrapper for deterministic random number generation (Mersenne Twister)."""

    def __init__(self, seed: int):
        self.seed: int = seed
        self.rng: np.random.RandomState = np.random.RandomState(seed)
        self.call_count: int = 0

    # ------------------------------------------------------------------
    # Random value generators
    # ------------------------------------------------------------------

    def random(self) -> float:
        """Generate random float [0, 1)."""
        self.call_count += 1
        return float(self.rng.random())

    def normal(self, mu: float = 0.0, sigma: float = 1.0) -> float:
        """Generate normal random variable."""
        self.call_count += 1
        return float(self.rng.normal(mu, sigma))

    def randint(self, low: int, high: int) -> int:
        """Generate random integer [low, high)."""
        self.call_count += 1
        return int(self.rng.randint(low, high))

    # ------------------------------------------------------------------
    # State serialisation
    # ------------------------------------------------------------------

    def get_state(self) -> Dict[str, Any]:
        """Get complete RNG state for serialisation."""
        return {
            "seed": self.seed,
            "call_count": self.call_count,
            "state": self.rng.get_state(),
        }

    def set_state(self, state_dict: Dict[str, Any]) -> None:
        """Restore RNG state."""
        self.seed = state_dict["seed"]
        self.call_count = state_dict["call_count"]
        self.rng.set_state(state_dict["state"])
