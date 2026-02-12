"""
Flask REST API for the Future Wallet simulation engine.
Connects the React frontend to the Python simulation backend.

Run:
    python api.py
    # or: flask --app api run --port 5000 --debug
"""

from __future__ import annotations

import json
import os
import traceback
from datetime import date
from decimal import Decimal
from typing import Any, Dict

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from future_wallet.engine import SimulationEngine
from future_wallet.database import FutureWalletDB

# ── App Setup ──────────────────────────────────────────────────────────
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, static_folder=PROJECT_DIR)
CORS(app)

DB_PATH = os.path.join(PROJECT_DIR, "future_wallet.db")


# ── Serve Frontend ────────────────────────────────────────────────────
@app.route("/")
def serve_index():
    return send_from_directory(PROJECT_DIR, "index.html")


@app.route("/FutureWallet.jsx")
def serve_jsx():
    return send_from_directory(PROJECT_DIR, "FutureWallet.jsx", mimetype="text/babel")


# ── JSON Encoder for Decimal / date ───────────────────────────────────
class SimEncoder(json.JSONEncoder):
    def default(self, obj: Any) -> Any:
        if isinstance(obj, Decimal):
            return float(obj)
        if isinstance(obj, date):
            return obj.isoformat()
        return super().default(obj)


app.json_provider_class = None  # use jsonify's default, we patch responses


def _jsonify(data: Any, status: int = 200):
    """Return a Flask response with our custom encoder."""
    body = json.dumps(data, cls=SimEncoder)
    return app.response_class(body, status=status, mimetype="application/json")


# ── Default Configuration ─────────────────────────────────────────────
DEFAULT_USER_DATA: Dict[str, Any] = {
    "initial_balance": {"USD": 10000},
    "income": [
        {"id": "salary", "amount": 5000, "currency": "USD", "frequency_days": 30},
    ],
    "expenses": [
        {"id": "rent", "amount": 1500, "currency": "USD", "frequency_days": 30, "category": "housing"},
        {"id": "food", "amount": 500, "currency": "USD", "frequency_days": 7, "category": "food"},
    ],
    "assets": [
        {
            "id": "savings", "name": "Savings Account", "type": "yield",
            "liquidity_tier": 1, "purchase_value": 3000, "current_value": 3000,
            "currency": "USD", "yield_rate": 0.04, "sale_penalty": 0,
        },
    ],
    "liabilities": [
        {
            "name": "Car Loan", "type": "loan",
            "original_balance": 15000, "remaining_balance": 12000,
            "currency": "USD", "due_date": "2028-01-01",
            "interest_rate": 0.06, "penalty_rate": 0.02,
        },
    ],
    "exchange_rates": [
        {"date": "2026-01-01", "from": "USD", "to": "EUR", "rate": 0.85},
        {"date": "2026-01-01", "from": "USD", "to": "GBP", "rate": 0.75},
    ],
}


# ── Helpers ────────────────────────────────────────────────────────────

def _extract_balance_trajectory(engine: SimulationEngine) -> list:
    """Get the daily total balance (summed across all currencies) from the timeline."""
    trajectory = []
    for state in engine._timeline:
        total = sum(float(v) for v in state.balances.values())
        trajectory.append(round(total, 2))
    return trajectory


def _extract_credit_history(engine: SimulationEngine) -> list:
    return [round(s.credit_score, 1) for s in engine._timeline]


def _build_user_data(data: dict) -> dict:
    """Merge request body into user_data, using defaults for missing keys."""
    return {
        "initial_balance": data.get("initial_balance", DEFAULT_USER_DATA["initial_balance"]),
        "income": data.get("income", DEFAULT_USER_DATA["income"]),
        "expenses": data.get("expenses", DEFAULT_USER_DATA["expenses"]),
        "assets": data.get("assets", DEFAULT_USER_DATA["assets"]),
        "liabilities": data.get("liabilities", DEFAULT_USER_DATA["liabilities"]),
        "exchange_rates": data.get("exchange_rates", DEFAULT_USER_DATA["exchange_rates"]),
    }


# ── Routes ─────────────────────────────────────────────────────────────

@app.route("/api/simulate", methods=["POST"])
def simulate():
    """
    Run a full simulation + Monte Carlo branches.

    Request JSON
    -------------
    seed              : int  (default 42)
    start_date        : str  ISO date (default "2026-01-01")
    num_days          : int  (default 365)
    num_branches      : int  (default 10)
    initial_balance   : dict
    income            : list
    expenses          : list
    assets            : list
    liabilities       : list
    exchange_rates    : list
    """
    try:
        data = request.get_json(force=True) or {}

        seed = int(data.get("seed", 42))
        start_date_str = data.get("start_date", "2026-01-01")
        num_days = int(data.get("num_days", 365))
        num_branches = int(data.get("num_branches", 10))

        start_dt = date.fromisoformat(start_date_str)
        user_data = _build_user_data(data)

        # ── Main simulation ───────────────────────────────────────
        engine = SimulationEngine(seed=seed, start_date=start_dt, db_path=DB_PATH)
        engine.load_user_data(user_data)
        output = engine.run_simulation(
            num_days=num_days,
            create_snapshots=True,
            snapshot_interval=30,
        )

        # Balance trajectory for sparkline / main line
        main_balances = _extract_balance_trajectory(engine)
        credit_history = _extract_credit_history(engine)

        # Shocks from DB (enriched with recovery_days)
        shocks = []
        snapshot_days = []
        if engine.db and engine.simulation_id:
            shock_objs = engine.db.get_shocks(engine.simulation_id)
            shocks = [
                {
                    "day": s.day,
                    "type": s.shock_type,
                    "magnitude": float(s.magnitude),
                    "recovery_days": getattr(s, "recovery_days", None),
                }
                for s in shock_objs
            ]
            snapshot_days = engine.db.list_snapshot_days(engine.simulation_id)

        # Also pull from memory system shock_history for richer data
        if hasattr(engine, "memory_system") and engine.memory_system:
            mem_shocks = engine.memory_system.shock_history
            if mem_shocks:
                shocks = [
                    {
                        "day": s.day,
                        "type": s.shock_type,
                        "magnitude": float(s.magnitude),
                        "recovery_days": s.recovery_days,
                    }
                    for s in mem_shocks
                ]

        # Recovery metrics from MemorySystem
        recovery_metrics = {}
        if hasattr(engine, "memory_system") and engine.memory_system:
            try:
                rm = engine.memory_system.calculate_recovery_metrics()
                recovery_metrics = {
                    "recovery_slope": round(rm.recovery_slope, 4),
                    "average_recovery_time": round(rm.average_recovery_time, 2),
                    "shock_clustering_density": round(rm.shock_clustering_density, 4),
                    "resilience_score": round(rm.resilience_score, 4),
                }
            except Exception:
                pass

        # Asset details (enriched)
        asset_details = []
        for a in engine.portfolio_engine.assets:
            asset_details.append({
                "id": a.id,
                "name": a.name,
                "type": a.asset_type.value,
                "liquidity_tier": a.liquidity_tier.value,
                "current_value": float(a.current_value.amount),
                "purchase_value": float(a.purchase_value.amount),
                "currency": a.currency,
                "yield_rate": a.yield_rate,
                "volatility": a.volatility_factor,
                "unrealized_gains": float(a.unrealized_gains),
                "realized_gains": float(a.realized_gains),
                "is_locked": a.is_locked,
                "lock_expiry": a.lock_expiry.isoformat() if a.lock_expiry else None,
                "sale_penalty": float(a.sale_penalty),
            })

        # Liability details
        liability_details = []
        for liab in engine.state.liabilities:
            liability_details.append({
                "name": liab.name,
                "type": liab.liability_type,
                "original_balance": float(liab.original_balance),
                "remaining_balance": float(liab.remaining_balance),
                "currency": liab.currency,
                "due_date": liab.due_date.isoformat(),
                "interest_rate": liab.interest_rate,
            })

        # ── Monte Carlo branches ──────────────────────────────────
        branches: list = []
        for i in range(num_branches):
            branch_seed = seed + (i + 1) * 997
            try:
                b_engine = SimulationEngine(
                    seed=branch_seed, start_date=start_dt, db_path=":memory:",
                )
                b_engine.load_user_data(user_data)
                b_engine.run_simulation(num_days=num_days, create_snapshots=False)
                branches.append(_extract_balance_trajectory(b_engine))
            except Exception:
                pass  # skip failed branches silently

        # MC summary stats
        if branches:
            import numpy as np
            finals = [b[-1] for b in branches if b]
            mc_p5 = float(np.percentile(finals, 5))
            mc_p95 = float(np.percentile(finals, 95))
            collapse_count = sum(1 for b in branches if any(v < 0 for v in b))
            collapse_pct = collapse_count / len(branches) if branches else 0.0
        else:
            mc_p5 = float(output.get("finality", {}).get("balance_p5", 0))
            mc_p95 = float(output.get("finality", {}).get("balance_p95", 0))
            collapse_pct = float(output.get("risk", {}).get("collapse_probability", 0))
            collapse_count = 0

        result = {
            "simulation_id": engine.simulation_id,
            "output": output,
            "balances": main_balances,
            "branches": branches,
            "shocks": shocks,
            "credit_history": credit_history,
            "asset_details": asset_details,
            "liability_details": liability_details,
            "snapshot_days": snapshot_days,
            "recovery_metrics": recovery_metrics,
            "monte_carlo": {
                "p5": mc_p5,
                "p95": mc_p95,
                "collapse_probability": collapse_pct,
                "collapse_count": collapse_count,
                "num_branches": len(branches),
            },
        }
        return _jsonify(result)

    except Exception as e:
        traceback.print_exc()
        return _jsonify({"error": str(e)}, status=500)


@app.route("/api/simulations", methods=["GET"])
def list_simulations():
    """List past simulation runs."""
    try:
        db = FutureWalletDB(DB_PATH)
        runs = db.list_simulation_runs()
        db.close()
        return _jsonify(runs)
    except Exception as e:
        return _jsonify({"error": str(e)}, status=500)


@app.route("/api/simulation/<int:sim_id>", methods=["GET"])
def get_simulation(sim_id: int):
    """Retrieve a stored simulation's output + history."""
    try:
        db = FutureWalletDB(DB_PATH)
        output = db.get_simulation_output(sim_id)
        if output is None:
            db.close()
            return _jsonify({"error": "Simulation not found"}, status=404)

        history = db.get_daily_history(sim_id)
        shock_objs = db.get_shocks(sim_id)
        snapshots = db.list_snapshot_days(sim_id)
        db.close()

        balances = [float(h["total_balance"]) for h in history]
        shocks = [
            {"day": s.day, "type": s.shock_type, "magnitude": float(s.magnitude)}
            for s in shock_objs
        ]

        return _jsonify({
            "simulation_id": sim_id,
            "output": output,
            "balances": balances,
            "shocks": shocks,
            "snapshot_days": snapshots,
        })
    except Exception as e:
        return _jsonify({"error": str(e)}, status=500)


@app.route("/api/defaults", methods=["GET"])
def get_defaults():
    """Return the default configuration for the frontend to populate forms."""
    return _jsonify(DEFAULT_USER_DATA)


@app.route("/api/branch", methods=["POST"])
def run_branch():
    """
    Run a scenario branch comparison.

    Request JSON
    -------------
    seed              : int
    start_date        : str ISO date
    num_days          : int
    branch_day        : int  – day to fork
    base_config       : dict – original user data
    branch_config     : dict – modified user data for branch
    """
    try:
        data = request.get_json(force=True) or {}
        seed = int(data.get("seed", 42))
        start_date_str = data.get("start_date", "2026-01-01")
        num_days = int(data.get("num_days", 365))
        branch_day = int(data.get("branch_day", 90))
        base_config = _build_user_data(data.get("base_config", {}))
        branch_config = _build_user_data(data.get("branch_config", {}))

        start_dt = date.fromisoformat(start_date_str)

        # Run baseline
        base_engine = SimulationEngine(seed=seed, start_date=start_dt, db_path=":memory:")
        base_engine.load_user_data(base_config)
        base_engine.run_simulation(num_days=num_days, create_snapshots=False)
        base_balances = _extract_balance_trajectory(base_engine)
        base_credits = _extract_credit_history(base_engine)

        # Run branch
        br_engine = SimulationEngine(seed=seed, start_date=start_dt, db_path=":memory:")
        br_engine.load_user_data(branch_config)
        br_engine.run_simulation(num_days=num_days, create_snapshots=False)
        branch_balances = _extract_balance_trajectory(br_engine)
        branch_credits = _extract_credit_history(br_engine)

        # Compare at final day
        base_final = base_balances[-1] if base_balances else 0
        branch_final = branch_balances[-1] if branch_balances else 0
        delta = branch_final - base_final

        return _jsonify({
            "base": {
                "balances": base_balances,
                "credit_history": base_credits,
                "final_balance": base_final,
                "vibe": base_engine.state.financial_vibe,
                "credit_score": base_engine.state.credit_score,
            },
            "branch": {
                "balances": branch_balances,
                "credit_history": branch_credits,
                "final_balance": branch_final,
                "vibe": br_engine.state.financial_vibe,
                "credit_score": br_engine.state.credit_score,
            },
            "branch_day": branch_day,
            "delta": delta,
            "delta_pct": (delta / base_final * 100) if base_final else 0,
        })
    except Exception as e:
        traceback.print_exc()
        return _jsonify({"error": str(e)}, status=500)


# ── Entry Point ────────────────────────────────────────────────────────
if __name__ == "__main__":
    print(f"  Database: {DB_PATH}")
    print(f"  Starting Future Wallet API on http://localhost:5000")
    app.run(debug=False, host="0.0.0.0", port=5000)
