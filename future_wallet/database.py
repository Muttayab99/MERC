"""
SQLite persistence layer for Future Wallet simulation engine.
Replaces all in-memory dicts/lists with persistent storage.
"""

from __future__ import annotations

import copy
import json
import pickle
import sqlite3
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from future_wallet.core import FinancialShock, Liability


class FutureWalletDB:
    """
    Central SQLite database for all Future Wallet persistence.

    Usage::

        db = FutureWalletDB("simulation.db")   # file-backed
        db = FutureWalletDB(":memory:")         # in-memory (tests)
        db = FutureWalletDB()                   # default file

    The DB object is a **shared resource**: ``copy.deepcopy`` and
    ``pickle`` will return / reconstruct a reference to the *same*
    underlying connection (they never duplicate the connection).
    """

    def __init__(self, db_path: str = "future_wallet.db") -> None:
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self._create_tables()

    # --- copy / pickle safety ------------------------------------------

    def __deepcopy__(self, memo: dict) -> "FutureWalletDB":
        """Return the same instance – DB connections are shared."""
        memo[id(self)] = self
        return self

    def __copy__(self) -> "FutureWalletDB":
        return self

    def __getstate__(self) -> dict:
        """Exclude the unpicklable sqlite3.Connection."""
        return {"db_path": self.db_path}

    def __setstate__(self, state: dict) -> None:
        """Re-open the connection on unpickle."""
        self.__init__(state["db_path"])  # type: ignore[misc]

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------

    def _create_tables(self) -> None:
        """Create all tables if they don't exist."""
        with self.conn:
            self.conn.executescript("""
                CREATE TABLE IF NOT EXISTS simulation_runs (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    seed            INTEGER NOT NULL,
                    start_date      TEXT    NOT NULL,
                    num_days        INTEGER,
                    created_at      TEXT    DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS exchange_rates (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    rate_date       TEXT    NOT NULL,
                    from_currency   TEXT    NOT NULL,
                    to_currency     TEXT    NOT NULL,
                    rate            TEXT    NOT NULL,
                    UNIQUE(rate_date, from_currency, to_currency)
                );

                CREATE TABLE IF NOT EXISTS daily_balances (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    simulation_id   INTEGER NOT NULL,
                    day             INTEGER NOT NULL,
                    currency        TEXT    NOT NULL,
                    amount          TEXT    NOT NULL,
                    FOREIGN KEY(simulation_id) REFERENCES simulation_runs(id)
                );

                CREATE TABLE IF NOT EXISTS assets (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    simulation_id   INTEGER NOT NULL,
                    component_id    TEXT    NOT NULL,
                    name            TEXT    NOT NULL,
                    asset_type      TEXT    NOT NULL,
                    liquidity_tier  INTEGER NOT NULL,
                    purchase_value  TEXT    NOT NULL,
                    current_value   TEXT    NOT NULL,
                    currency        TEXT    NOT NULL,
                    volatility_factor REAL  DEFAULT 0.0,
                    yield_rate      REAL    DEFAULT 0.0,
                    sale_penalty    REAL    DEFAULT 0.0,
                    is_locked       INTEGER DEFAULT 0,
                    lock_expiry     TEXT,
                    unrealized_gains TEXT   DEFAULT '0',
                    realized_gains  TEXT    DEFAULT '0',
                    FOREIGN KEY(simulation_id) REFERENCES simulation_runs(id)
                );

                CREATE TABLE IF NOT EXISTS liabilities (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    simulation_id   INTEGER NOT NULL,
                    name            TEXT    NOT NULL,
                    liability_type  TEXT    NOT NULL,
                    original_balance TEXT   NOT NULL,
                    remaining_balance TEXT  NOT NULL,
                    currency        TEXT    NOT NULL,
                    due_date        TEXT    NOT NULL,
                    interest_rate   REAL    DEFAULT 0.0,
                    penalty_rate    REAL    DEFAULT 0.0,
                    FOREIGN KEY(simulation_id) REFERENCES simulation_runs(id)
                );

                CREATE TABLE IF NOT EXISTS daily_history (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    simulation_id   INTEGER NOT NULL,
                    day             INTEGER NOT NULL,
                    sim_date        TEXT    NOT NULL,
                    total_balance   TEXT    NOT NULL,
                    expenses        TEXT    NOT NULL,
                    income          TEXT    NOT NULL,
                    credit_score    REAL,
                    financial_vibe  TEXT,
                    pet_state       TEXT,
                    shock_resilience_index REAL,
                    FOREIGN KEY(simulation_id) REFERENCES simulation_runs(id)
                );

                CREATE TABLE IF NOT EXISTS shocks (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    simulation_id   INTEGER NOT NULL,
                    day             INTEGER NOT NULL,
                    shock_type      TEXT    NOT NULL,
                    magnitude       TEXT    NOT NULL,
                    recovery_days   INTEGER,
                    FOREIGN KEY(simulation_id) REFERENCES simulation_runs(id)
                );

                CREATE TABLE IF NOT EXISTS snapshots (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    simulation_id   INTEGER NOT NULL,
                    day             INTEGER NOT NULL,
                    state_blob      BLOB    NOT NULL,
                    UNIQUE(simulation_id, day),
                    FOREIGN KEY(simulation_id) REFERENCES simulation_runs(id)
                );

                CREATE TABLE IF NOT EXISTS simulation_output (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    simulation_id   INTEGER NOT NULL,
                    output_json     TEXT    NOT NULL,
                    created_at      TEXT    DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(simulation_id) REFERENCES simulation_runs(id)
                );

                CREATE TABLE IF NOT EXISTS components (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    simulation_id   INTEGER NOT NULL,
                    component_id    TEXT    NOT NULL,
                    component_type  TEXT    NOT NULL,
                    config_json     TEXT    NOT NULL,
                    FOREIGN KEY(simulation_id) REFERENCES simulation_runs(id)
                );

                -- Indexes for frequent queries
                CREATE INDEX IF NOT EXISTS idx_daily_balances_sim_day
                    ON daily_balances(simulation_id, day);
                CREATE INDEX IF NOT EXISTS idx_daily_history_sim_day
                    ON daily_history(simulation_id, day);
                CREATE INDEX IF NOT EXISTS idx_exchange_rates_date
                    ON exchange_rates(rate_date);
                CREATE INDEX IF NOT EXISTS idx_snapshots_sim_day
                    ON snapshots(simulation_id, day);
                CREATE INDEX IF NOT EXISTS idx_shocks_sim
                    ON shocks(simulation_id);
                CREATE INDEX IF NOT EXISTS idx_assets_sim
                    ON assets(simulation_id);
                CREATE INDEX IF NOT EXISTS idx_liabilities_sim
                    ON liabilities(simulation_id);
            """)

    # ------------------------------------------------------------------
    # Simulation Runs
    # ------------------------------------------------------------------

    def create_simulation_run(
        self, seed: int, start_date: date, num_days: Optional[int] = None,
    ) -> int:
        """Insert a new simulation run and return its ID."""
        cursor = self.conn.execute(
            "INSERT INTO simulation_runs (seed, start_date, num_days) VALUES (?, ?, ?)",
            (seed, start_date.isoformat(), num_days),
        )
        self.conn.commit()
        return cursor.lastrowid  # type: ignore[return-value]

    def update_simulation_days(self, sim_id: int, num_days: int) -> None:
        self.conn.execute(
            "UPDATE simulation_runs SET num_days = ? WHERE id = ?",
            (num_days, sim_id),
        )
        self.conn.commit()

    def get_simulation_run(self, sim_id: int) -> Optional[Dict[str, Any]]:
        row = self.conn.execute(
            "SELECT id, seed, start_date, num_days, created_at "
            "FROM simulation_runs WHERE id = ?",
            (sim_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "id": row[0], "seed": row[1], "start_date": row[2],
            "num_days": row[3], "created_at": row[4],
        }

    def list_simulation_runs(self) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT id, seed, start_date, num_days, created_at "
            "FROM simulation_runs ORDER BY id DESC"
        ).fetchall()
        return [
            {"id": r[0], "seed": r[1], "start_date": r[2],
             "num_days": r[3], "created_at": r[4]}
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Exchange Rates
    # ------------------------------------------------------------------

    def save_exchange_rate(
        self,
        rate_date: date,
        from_currency: str,
        to_currency: str,
        rate: Decimal,
    ) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO exchange_rates "
            "(rate_date, from_currency, to_currency, rate) VALUES (?, ?, ?, ?)",
            (rate_date.isoformat(), from_currency, to_currency, str(rate)),
        )
        self.conn.commit()

    def save_exchange_rates_bulk(
        self, rates: List[Tuple[date, str, str, Decimal]],
    ) -> None:
        """Bulk insert exchange rates."""
        self.conn.executemany(
            "INSERT OR REPLACE INTO exchange_rates "
            "(rate_date, from_currency, to_currency, rate) VALUES (?, ?, ?, ?)",
            [(d.isoformat(), f, t, str(r)) for d, f, t, r in rates],
        )
        self.conn.commit()

    def get_exchange_rates_for_date(
        self, rate_date: date,
    ) -> Dict[Tuple[str, str], Decimal]:
        rows = self.conn.execute(
            "SELECT from_currency, to_currency, rate "
            "FROM exchange_rates WHERE rate_date = ?",
            (rate_date.isoformat(),),
        ).fetchall()
        return {(r[0], r[1]): Decimal(r[2]) for r in rows}

    def get_all_exchange_rates(
        self,
    ) -> Dict[date, Dict[Tuple[str, str], Decimal]]:
        rows = self.conn.execute(
            "SELECT rate_date, from_currency, to_currency, rate "
            "FROM exchange_rates ORDER BY rate_date"
        ).fetchall()
        result: Dict[date, Dict[Tuple[str, str], Decimal]] = {}
        for r in rows:
            d = date.fromisoformat(r[0])
            if d not in result:
                result[d] = {}
            result[d][(r[1], r[2])] = Decimal(r[3])
        return result

    def get_supported_currencies(self) -> set:
        rows = self.conn.execute(
            "SELECT DISTINCT from_currency FROM exchange_rates "
            "UNION SELECT DISTINCT to_currency FROM exchange_rates"
        ).fetchall()
        return {r[0] for r in rows}

    # ------------------------------------------------------------------
    # Daily Balances
    # ------------------------------------------------------------------

    def save_daily_balances(
        self, sim_id: int, day: int, balances: Dict[str, Decimal],
    ) -> None:
        rows = [(sim_id, day, cur, str(amt)) for cur, amt in balances.items()]
        self.conn.executemany(
            "INSERT INTO daily_balances (simulation_id, day, currency, amount) "
            "VALUES (?, ?, ?, ?)",
            rows,
        )
        self.conn.commit()

    def get_daily_balances(
        self, sim_id: int, day: int,
    ) -> Dict[str, Decimal]:
        rows = self.conn.execute(
            "SELECT currency, amount FROM daily_balances "
            "WHERE simulation_id = ? AND day = ?",
            (sim_id, day),
        ).fetchall()
        return {r[0]: Decimal(r[1]) for r in rows}

    # ------------------------------------------------------------------
    # Assets
    # ------------------------------------------------------------------

    def save_asset(self, sim_id: int, asset: Any) -> int:
        """Save an asset and return its row ID."""
        cursor = self.conn.execute(
            "INSERT INTO assets "
            "(simulation_id, component_id, name, asset_type, liquidity_tier, "
            "purchase_value, current_value, currency, volatility_factor, "
            "yield_rate, sale_penalty, is_locked, lock_expiry, "
            "unrealized_gains, realized_gains) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                sim_id, asset.id, asset.name, asset.asset_type.value,
                asset.liquidity_tier.value,
                str(asset.purchase_value.amount),
                str(asset.current_value.amount),
                asset.currency,
                asset.volatility_factor, asset.yield_rate, asset.sale_penalty,
                int(asset.is_locked),
                asset.lock_expiry.isoformat() if asset.lock_expiry else None,
                str(asset.unrealized_gains), str(asset.realized_gains),
            ),
        )
        self.conn.commit()
        return cursor.lastrowid  # type: ignore[return-value]

    def save_assets_bulk(self, sim_id: int, assets: List[Any]) -> None:
        """Save multiple assets."""
        rows = [
            (
                sim_id, a.id, a.name, a.asset_type.value,
                a.liquidity_tier.value,
                str(a.purchase_value.amount), str(a.current_value.amount),
                a.currency,
                a.volatility_factor, a.yield_rate, a.sale_penalty,
                int(a.is_locked),
                a.lock_expiry.isoformat() if a.lock_expiry else None,
                str(a.unrealized_gains), str(a.realized_gains),
            )
            for a in assets
        ]
        self.conn.executemany(
            "INSERT INTO assets "
            "(simulation_id, component_id, name, asset_type, liquidity_tier, "
            "purchase_value, current_value, currency, volatility_factor, "
            "yield_rate, sale_penalty, is_locked, lock_expiry, "
            "unrealized_gains, realized_gains) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )
        self.conn.commit()

    def update_asset(self, sim_id: int, asset: Any) -> None:
        """Update an existing asset's current values."""
        self.conn.execute(
            "UPDATE assets SET current_value = ?, unrealized_gains = ?, "
            "realized_gains = ? "
            "WHERE simulation_id = ? AND component_id = ?",
            (
                str(asset.current_value.amount),
                str(asset.unrealized_gains),
                str(asset.realized_gains),
                sim_id, asset.id,
            ),
        )
        self.conn.commit()

    def get_assets(self, sim_id: int) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT component_id, name, asset_type, liquidity_tier, "
            "purchase_value, current_value, currency, volatility_factor, "
            "yield_rate, sale_penalty, is_locked, lock_expiry, "
            "unrealized_gains, realized_gains "
            "FROM assets WHERE simulation_id = ?",
            (sim_id,),
        ).fetchall()
        return [
            {
                "component_id": r[0], "name": r[1], "asset_type": r[2],
                "liquidity_tier": r[3], "purchase_value": Decimal(r[4]),
                "current_value": Decimal(r[5]), "currency": r[6],
                "volatility_factor": r[7], "yield_rate": r[8],
                "sale_penalty": r[9], "is_locked": bool(r[10]),
                "lock_expiry": r[11], "unrealized_gains": Decimal(r[12]),
                "realized_gains": Decimal(r[13]),
            }
            for r in rows
        ]

    def delete_assets(self, sim_id: int) -> None:
        self.conn.execute(
            "DELETE FROM assets WHERE simulation_id = ?", (sim_id,),
        )
        self.conn.commit()

    # ------------------------------------------------------------------
    # Liabilities
    # ------------------------------------------------------------------

    def save_liability(self, sim_id: int, liab: Liability) -> int:
        cursor = self.conn.execute(
            "INSERT INTO liabilities "
            "(simulation_id, name, liability_type, original_balance, "
            "remaining_balance, currency, due_date, interest_rate, penalty_rate) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                sim_id, liab.name, liab.liability_type,
                str(liab.original_balance), str(liab.remaining_balance),
                liab.currency, liab.due_date.isoformat(),
                liab.interest_rate, liab.penalty_rate,
            ),
        )
        self.conn.commit()
        return cursor.lastrowid  # type: ignore[return-value]

    def save_liabilities_bulk(
        self, sim_id: int, liabs: List[Liability],
    ) -> None:
        rows = [
            (
                sim_id, l.name, l.liability_type,
                str(l.original_balance), str(l.remaining_balance),
                l.currency, l.due_date.isoformat(),
                l.interest_rate, l.penalty_rate,
            )
            for l in liabs
        ]
        self.conn.executemany(
            "INSERT INTO liabilities "
            "(simulation_id, name, liability_type, original_balance, "
            "remaining_balance, currency, due_date, interest_rate, penalty_rate) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )
        self.conn.commit()

    def get_liabilities(self, sim_id: int) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT name, liability_type, original_balance, remaining_balance, "
            "currency, due_date, interest_rate, penalty_rate "
            "FROM liabilities WHERE simulation_id = ?",
            (sim_id,),
        ).fetchall()
        return [
            {
                "name": r[0], "liability_type": r[1],
                "original_balance": Decimal(r[2]),
                "remaining_balance": Decimal(r[3]),
                "currency": r[4], "due_date": r[5],
                "interest_rate": r[6], "penalty_rate": r[7],
            }
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Daily History
    # ------------------------------------------------------------------

    def save_daily_record(
        self,
        sim_id: int,
        day: int,
        sim_date: date,
        total_balance: Decimal,
        expenses: Decimal,
        income: Decimal,
        credit_score: float = 0.0,
        financial_vibe: str = "",
        pet_state: str = "",
        shock_resilience_index: float = 0.0,
    ) -> None:
        self.conn.execute(
            "INSERT INTO daily_history "
            "(simulation_id, day, sim_date, total_balance, expenses, income, "
            "credit_score, financial_vibe, pet_state, shock_resilience_index) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                sim_id, day, sim_date.isoformat(),
                str(total_balance), str(expenses), str(income),
                credit_score, financial_vibe, pet_state,
                shock_resilience_index,
            ),
        )
        self.conn.commit()

    def get_daily_history(
        self, sim_id: int,
    ) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT day, sim_date, total_balance, expenses, income, "
            "credit_score, financial_vibe, pet_state, shock_resilience_index "
            "FROM daily_history WHERE simulation_id = ? ORDER BY day",
            (sim_id,),
        ).fetchall()
        return [
            {
                "day": r[0], "sim_date": r[1],
                "total_balance": Decimal(r[2]),
                "expenses": Decimal(r[3]), "income": Decimal(r[4]),
                "credit_score": r[5], "financial_vibe": r[6],
                "pet_state": r[7], "shock_resilience_index": r[8],
            }
            for r in rows
        ]

    def get_balance_history(
        self, sim_id: int, last_n: Optional[int] = None,
    ) -> List[Decimal]:
        """Return total_balance column as list (for MemorySystem)."""
        query = (
            "SELECT total_balance FROM daily_history "
            "WHERE simulation_id = ? ORDER BY day"
        )
        if last_n is not None:
            query = (
                "SELECT total_balance FROM ("
                "  SELECT total_balance, day FROM daily_history "
                "  WHERE simulation_id = ? ORDER BY day DESC LIMIT ?"
                ") sub ORDER BY day"
            )
            rows = self.conn.execute(query, (sim_id, last_n)).fetchall()
        else:
            rows = self.conn.execute(query, (sim_id,)).fetchall()
        return [Decimal(r[0]) for r in rows]

    def get_expense_history(
        self, sim_id: int, last_n: Optional[int] = None,
    ) -> List[Decimal]:
        query = (
            "SELECT expenses FROM daily_history "
            "WHERE simulation_id = ? ORDER BY day"
        )
        if last_n is not None:
            query = (
                "SELECT expenses FROM ("
                "  SELECT expenses, day FROM daily_history "
                "  WHERE simulation_id = ? ORDER BY day DESC LIMIT ?"
                ") sub ORDER BY day"
            )
            rows = self.conn.execute(query, (sim_id, last_n)).fetchall()
        else:
            rows = self.conn.execute(query, (sim_id,)).fetchall()
        return [Decimal(r[0]) for r in rows]

    def get_income_history(
        self, sim_id: int, last_n: Optional[int] = None,
    ) -> List[Decimal]:
        query = (
            "SELECT income FROM daily_history "
            "WHERE simulation_id = ? ORDER BY day"
        )
        if last_n is not None:
            query = (
                "SELECT income FROM ("
                "  SELECT income, day FROM daily_history "
                "  WHERE simulation_id = ? ORDER BY day DESC LIMIT ?"
                ") sub ORDER BY day"
            )
            rows = self.conn.execute(query, (sim_id, last_n)).fetchall()
        else:
            rows = self.conn.execute(query, (sim_id,)).fetchall()
        return [Decimal(r[0]) for r in rows]

    # ------------------------------------------------------------------
    # Shocks
    # ------------------------------------------------------------------

    def save_shock(self, sim_id: int, shock: FinancialShock) -> int:
        cursor = self.conn.execute(
            "INSERT INTO shocks "
            "(simulation_id, day, shock_type, magnitude, recovery_days) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                sim_id, shock.day, shock.shock_type,
                str(shock.magnitude), shock.recovery_days,
            ),
        )
        self.conn.commit()
        return cursor.lastrowid  # type: ignore[return-value]

    def get_shocks(self, sim_id: int) -> List[FinancialShock]:
        rows = self.conn.execute(
            "SELECT day, shock_type, magnitude, recovery_days "
            "FROM shocks WHERE simulation_id = ? ORDER BY day",
            (sim_id,),
        ).fetchall()
        return [
            FinancialShock(
                day=r[0], shock_type=r[1],
                magnitude=Decimal(r[2]), recovery_days=r[3],
            )
            for r in rows
        ]

    def get_recent_shocks(
        self, sim_id: int, since_day: int,
    ) -> List[FinancialShock]:
        rows = self.conn.execute(
            "SELECT day, shock_type, magnitude, recovery_days "
            "FROM shocks WHERE simulation_id = ? AND day >= ? ORDER BY day",
            (sim_id, since_day),
        ).fetchall()
        return [
            FinancialShock(
                day=r[0], shock_type=r[1],
                magnitude=Decimal(r[2]), recovery_days=r[3],
            )
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Snapshots
    # ------------------------------------------------------------------

    def save_snapshot(
        self, sim_id: int, day: int, state_blob: bytes,
    ) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO snapshots "
            "(simulation_id, day, state_blob) VALUES (?, ?, ?)",
            (sim_id, day, state_blob),
        )
        self.conn.commit()

    def get_snapshot(
        self, sim_id: int, day: int,
    ) -> Optional[bytes]:
        row = self.conn.execute(
            "SELECT state_blob FROM snapshots "
            "WHERE simulation_id = ? AND day = ?",
            (sim_id, day),
        ).fetchone()
        return row[0] if row else None

    def list_snapshot_days(self, sim_id: int) -> List[int]:
        rows = self.conn.execute(
            "SELECT day FROM snapshots "
            "WHERE simulation_id = ? ORDER BY day",
            (sim_id,),
        ).fetchall()
        return [r[0] for r in rows]

    # ------------------------------------------------------------------
    # Simulation Output
    # ------------------------------------------------------------------

    def save_simulation_output(
        self, sim_id: int, output: Dict[str, Any],
    ) -> None:
        self.conn.execute(
            "INSERT INTO simulation_output (simulation_id, output_json) "
            "VALUES (?, ?)",
            (sim_id, json.dumps(output, default=str)),
        )
        self.conn.commit()

    def get_simulation_output(
        self, sim_id: int,
    ) -> Optional[Dict[str, Any]]:
        row = self.conn.execute(
            "SELECT output_json FROM simulation_output "
            "WHERE simulation_id = ? ORDER BY id DESC LIMIT 1",
            (sim_id,),
        ).fetchone()
        return json.loads(row[0]) if row else None

    # ------------------------------------------------------------------
    # Components
    # ------------------------------------------------------------------

    def save_component(
        self, sim_id: int, component_id: str,
        component_type: str, config: Dict[str, Any],
    ) -> None:
        self.conn.execute(
            "INSERT INTO components "
            "(simulation_id, component_id, component_type, config_json) "
            "VALUES (?, ?, ?, ?)",
            (sim_id, component_id, component_type, json.dumps(config, default=str)),
        )
        self.conn.commit()

    def get_components(
        self, sim_id: int,
    ) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT component_id, component_type, config_json "
            "FROM components WHERE simulation_id = ?",
            (sim_id,),
        ).fetchall()
        return [
            {
                "component_id": r[0],
                "component_type": r[1],
                "config": json.loads(r[2]),
            }
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def close(self) -> None:
        """Close the database connection."""
        self.conn.close()

    def __enter__(self) -> "FutureWalletDB":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    def __del__(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass
