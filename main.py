"""
Future Wallet – Interactive Entry Point
Collects all simulation inputs from the user via the terminal,
runs the simulation, displays results, and persists to SQLite.
"""

import os
import sys
from datetime import date
from future_wallet.engine import SimulationEngine
from future_wallet.validation import ValidationEngine

DB_PATH = os.path.join(os.path.dirname(__file__), "future_wallet.db")


# ── Helpers for safe input ─────────────────────────────────────────────

def ask_int(prompt: str, default: int | None = None) -> int:
    """Prompt for an integer. Show default in brackets if provided."""
    suffix = f" [{default}]" if default is not None else ""
    while True:
        raw = input(f"{prompt}{suffix}: ").strip()
        if raw == "" and default is not None:
            return default
        try:
            return int(raw)
        except ValueError:
            print("  ⚠ Please enter a valid integer.")


def ask_float(prompt: str, default: float | None = None) -> float:
    """Prompt for a float. Show default in brackets if provided."""
    suffix = f" [{default}]" if default is not None else ""
    while True:
        raw = input(f"{prompt}{suffix}: ").strip()
        if raw == "" and default is not None:
            return default
        try:
            return float(raw)
        except ValueError:
            print("  ⚠ Please enter a valid number.")


def ask_str(prompt: str, default: str = "") -> str:
    """Prompt for a string. Show default in brackets if provided."""
    suffix = f" [{default}]" if default else ""
    raw = input(f"{prompt}{suffix}: ").strip()
    return raw if raw else default


def ask_date(prompt: str, default: str = "2026-01-01") -> str:
    """Prompt for a date in YYYY-MM-DD format."""
    while True:
        raw = input(f"{prompt} [{default}]: ").strip()
        if raw == "":
            return default
        try:
            date.fromisoformat(raw)
            return raw
        except ValueError:
            print("  ⚠ Please enter a valid date (YYYY-MM-DD).")


def ask_yes_no(prompt: str, default: bool = True) -> bool:
    """Yes/No prompt."""
    hint = "Y/n" if default else "y/N"
    raw = input(f"{prompt} [{hint}]: ").strip().lower()
    if raw == "":
        return default
    return raw in ("y", "yes")


# ── Collect user data ──────────────────────────────────────────────────

def collect_user_data() -> dict:
    """Interactive wizard that gathers all simulation parameters."""
    print("\n" + "=" * 60)
    print("     FUTURE WALLET — SIMULATION SETUP WIZARD")
    print("=" * 60)
    print("  Press Enter to accept [default] values.\n")

    # ── Initial balances ───────────────────────────────────────────
    print("─── Initial Balances ───────────────────────────────────")
    balances: dict = {}
    while True:
        currency = ask_str("  Currency code (e.g. USD, EUR)", default="USD")
        amount = ask_float(f"  Starting balance in {currency}", default=10000.0)
        balances[currency] = amount
        if not ask_yes_no("  Add another currency?", default=False):
            break

    # ── Income sources ─────────────────────────────────────────────
    print("\n─── Income Sources ─────────────────────────────────────")
    incomes: list = []
    if ask_yes_no("  Add income sources?", default=True):
        idx = 1
        while True:
            print(f"\n  Income #{idx}")
            inc_id = ask_str("    Name / ID", default=f"income_{idx}")
            amount = ask_float("    Amount per occurrence", default=5000.0)
            currency = ask_str("    Currency", default="USD")
            freq = ask_int("    Frequency (every N days)", default=30)
            incomes.append({
                "id": inc_id, "amount": amount,
                "currency": currency, "frequency_days": freq,
            })
            idx += 1
            if not ask_yes_no("  Add another income source?", default=False):
                break

    # ── Expenses ───────────────────────────────────────────────────
    print("\n─── Expenses ───────────────────────────────────────────")
    expenses: list = []
    if ask_yes_no("  Add expenses?", default=True):
        idx = 1
        while True:
            print(f"\n  Expense #{idx}")
            exp_id = ask_str("    Name / ID", default=f"expense_{idx}")
            amount = ask_float("    Amount per occurrence", default=1500.0)
            currency = ask_str("    Currency", default="USD")
            freq = ask_int("    Frequency (every N days)", default=30)
            category = ask_str("    Category (housing/food/transport/other)", default="other")
            expenses.append({
                "id": exp_id, "amount": amount,
                "currency": currency, "frequency_days": freq,
                "category": category,
            })
            idx += 1
            if not ask_yes_no("  Add another expense?", default=False):
                break

    # ── Assets ─────────────────────────────────────────────────────
    print("\n─── Assets ─────────────────────────────────────────────")
    assets: list = []
    if ask_yes_no("  Add assets?", default=False):
        idx = 1
        while True:
            print(f"\n  Asset #{idx}")
            asset_id = ask_str("    Asset ID", default=f"asset_{idx}")
            name = ask_str("    Asset name", default="Savings Account")
            print("    Types: liquid, illiquid, yield, volatile")
            asset_type = ask_str("    Asset type", default="yield")
            print("    Liquidity tiers: 0=Immediate, 1=Same-day, 7=Short-term,")
            print("                     30=Medium-term, 90=Long-term, 365=Locked")
            tier = ask_int("    Liquidity tier", default=1)
            purchase_val = ask_float("    Purchase value", default=3000.0)
            current_val = ask_float("    Current value", default=3000.0)
            currency = ask_str("    Currency", default="USD")
            yield_rate = ask_float("    Annual yield rate (0.0-1.0)", default=0.04)
            volatility = ask_float("    Volatility factor (0.0 for stable)", default=0.0)
            sale_penalty = ask_float("    Sale penalty (0.0-1.0)", default=0.0)
            is_locked = ask_yes_no("    Is locked?", default=False)
            lock_expiry = None
            if is_locked:
                lock_expiry = ask_date("    Lock expiry date")

            asset_dict: dict = {
                "id": asset_id, "name": name, "type": asset_type,
                "liquidity_tier": tier,
                "purchase_value": purchase_val,
                "current_value": current_val,
                "currency": currency,
                "yield_rate": yield_rate,
                "volatility": volatility,
                "sale_penalty": sale_penalty,
                "is_locked": is_locked,
            }
            if lock_expiry:
                asset_dict["lock_expiry"] = lock_expiry
            assets.append(asset_dict)
            idx += 1
            if not ask_yes_no("  Add another asset?", default=False):
                break

    # ── Liabilities ────────────────────────────────────────────────
    print("\n─── Liabilities / Debts ────────────────────────────────")
    liabilities: list = []
    if ask_yes_no("  Add liabilities?", default=False):
        idx = 1
        while True:
            print(f"\n  Liability #{idx}")
            name = ask_str("    Name", default=f"Loan {idx}")
            liab_type = ask_str("    Type (loan/credit_card/tax/other)", default="loan")
            original = ask_float("    Original balance", default=15000.0)
            remaining = ask_float("    Remaining balance", default=12000.0)
            currency = ask_str("    Currency", default="USD")
            due = ask_date("    Due date", default="2028-01-01")
            interest = ask_float("    Annual interest rate (e.g. 0.06)", default=0.06)
            penalty = ask_float("    Penalty rate for late payment", default=0.02)
            liabilities.append({
                "name": name, "type": liab_type,
                "original_balance": original,
                "remaining_balance": remaining,
                "currency": currency, "due_date": due,
                "interest_rate": interest, "penalty_rate": penalty,
            })
            idx += 1
            if not ask_yes_no("  Add another liability?", default=False):
                break

    # ── Exchange rates ─────────────────────────────────────────────
    print("\n─── Exchange Rates ─────────────────────────────────────")
    exchange_rates: list = []
    if len(balances) > 1 or ask_yes_no("  Add exchange rates?", default=True):
        idx = 1
        while True:
            print(f"\n  Rate #{idx}")
            rate_date = ask_date("    Date", default="2026-01-01")
            from_cur = ask_str("    From currency", default="USD")
            to_cur = ask_str("    To currency", default="EUR")
            rate = ask_float(f"    Rate ({from_cur} → {to_cur})", default=0.85)
            exchange_rates.append({
                "date": rate_date, "from": from_cur,
                "to": to_cur, "rate": rate,
            })
            idx += 1
            if not ask_yes_no("  Add another exchange rate?", default=False):
                break

    return {
        "initial_balance": balances,
        "income": incomes,
        "expenses": expenses,
        "assets": assets,
        "liabilities": liabilities,
        "exchange_rates": exchange_rates,
    }


# ── Main ───────────────────────────────────────────────────────────────

def main():
    print("\n" + "=" * 60)
    print("        ◈  FUTURE WALLET — SIMULATION ENGINE  ◈")
    print("          High-Fidelity Financial Projection")
    print("=" * 60)

    # ── Simulation parameters ──────────────────────────────────────
    print("\n─── Simulation Parameters ──────────────────────────────")
    seed = ask_int("  Random seed (for determinism)", default=42)
    start_date_str = ask_date("  Start date", default="2026-01-01")
    start = date.fromisoformat(start_date_str)
    num_days = ask_int("  Number of simulation days", default=365)
    create_snapshots = ask_yes_no("  Create state snapshots?", default=True)
    snapshot_interval = 30
    if create_snapshots:
        snapshot_interval = ask_int("  Snapshot interval (days)", default=30)
    run_validations = ask_yes_no("  Run validation suite after simulation?", default=True)

    # ── Collect financial data ─────────────────────────────────────
    user_data = collect_user_data()

    # ── Summary before running ─────────────────────────────────────
    print("\n" + "=" * 60)
    print("           SIMULATION CONFIGURATION SUMMARY")
    print("=" * 60)
    print(f"    Seed:               {seed}")
    print(f"    Start Date:         {start}")
    print(f"    Duration:           {num_days} days")
    print(f"    Snapshots:          {'Every ' + str(snapshot_interval) + 'd' if create_snapshots else 'Off'}")
    print(f"    Balances:           {user_data['initial_balance']}")
    print(f"    Income Sources:     {len(user_data['income'])}")
    print(f"    Expenses:           {len(user_data['expenses'])}")
    print(f"    Assets:             {len(user_data['assets'])}")
    print(f"    Liabilities:        {len(user_data['liabilities'])}")
    print(f"    Exchange Rates:     {len(user_data['exchange_rates'])}")
    print(f"    Database:           {DB_PATH}")

    if not ask_yes_no("\n  Proceed with simulation?", default=True):
        print("  Aborted.")
        return

    # ── Initialise & run ───────────────────────────────────────────
    engine = SimulationEngine(seed=seed, start_date=start, db_path=DB_PATH)
    engine.load_user_data(user_data)

    output = engine.run_simulation(
        num_days=num_days,
        create_snapshots=create_snapshots,
        snapshot_interval=snapshot_interval,
    )

    # ── Display results ────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("           FUTURE WALLET — SIMULATION RESULTS")
    print("=" * 60)

    print(f"\n📊  Final Balance (Expected):  ${output['finality']['balance_expected']:,.2f}")
    print(f"    5th-percentile:            ${output['finality']['balance_p5']:,.2f}")
    print(f"    95th-percentile:           ${output['finality']['balance_p95']:,.2f}")
    print(f"    Median:                    ${output['finality']['balance_median']:,.2f}")
    print(f"    Std Dev:                   ${output['finality']['balance_std']:,.2f}")

    print(f"\n🏦  Credit Score:              {output['scores']['credit_score']:.0f}")
    print(f"    Resilience Score:          {output['scores']['resilience_score']:.1f}")

    print(f"\n💚  Financial Vibe:            {output['health']['financial_vibe']}")
    print(f"    Pet State:                 {output['health']['pet_state']}")
    print(f"    Recovery Slope:            {output['health']['recovery_slope']:.2f} $/day")

    print(f"\n📈  Collapse Probability:      {output['risk']['collapse_probability']:.2%}")

    print(f"\n🏠  Net Asset Value:           ${output['assets']['nav']:,.2f}")
    print(f"    Liquidity Ratio:           {output['assets']['liquidity_ratio']:.2%}")
    print(f"    Asset Count:               {output['assets']['asset_count']}")

    print(f"\n📅  Simulation Days:           {output['metadata']['simulation_days']}")
    print(f"    End Date:                  {output['metadata']['end_date']}")
    print(f"    Branches Analysed:         {output['metadata']['branches_analyzed']}")

    # ── Validations ────────────────────────────────────────────────
    if run_validations:
        print("\n" + "=" * 60)
        print("           VALIDATION SUITE")
        print("=" * 60)

        validator = ValidationEngine()
        ok = validator.run_all_validations(engine)
        if ok:
            print("\n  ✓ All validations passed")
        else:
            print("\n  ✗ Validation errors:")
            for err in validator.validation_errors:
                print(f"    - {err}")

    # ── Database summary ───────────────────────────────────────────
    if engine.db is not None:
        print("\n" + "=" * 60)
        print("           DATABASE SUMMARY")
        print("=" * 60)
        print(f"\n    DB Path:              {DB_PATH}")
        print(f"    Simulation ID:        {engine.simulation_id}")

        runs = engine.db.list_simulation_runs()
        print(f"    Total Runs Stored:    {len(runs)}")

        history = engine.db.get_daily_history(engine.simulation_id)
        print(f"    Daily Records:        {len(history)}")

        snapshot_days = engine.db.list_snapshot_days(engine.simulation_id)
        print(f"    Snapshots Stored:     {len(snapshot_days)}")

        shocks = engine.db.get_shocks(engine.simulation_id)
        print(f"    Shocks Detected:      {len(shocks)}")

        saved_output = engine.db.get_simulation_output(engine.simulation_id)
        print(f"    Output Saved:         {'Yes' if saved_output else 'No'}")

    print()


if __name__ == "__main__":
    main()
