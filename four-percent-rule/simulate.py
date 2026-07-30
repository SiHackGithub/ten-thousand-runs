#!/usr/bin/env python3
"""
simulate.py - The 4% rule tested against 150+ years of real market data.

Three methods, on purpose. The difference BETWEEN them is the story:

  1. HISTORICAL   - every real 30-year window since 1871. Preserves the order
                    events actually happened in (the "sequence of returns" that
                    makes or breaks a retirement).
  2. MONTE CARLO  - 10,000 retirements built by drawing single months at
     (iid)          random. Destroys sequence. This is what most retirement
                    calculators do.
  3. MONTE CARLO  - 10,000 retirements built from 12-month blocks. Keeps some
     (block)        structure, because bad years cluster - they are not a
                    scattering of unrelated bad months.

The rule under test: withdraw 4% of the STARTING portfolio in year one, then
keep that same amount in real terms (inflation-adjusted) for 30 years. Failure
= the portfolio hits zero before the 30 years are up.

Everything here is in REAL returns (inflation already stripped out), which is
why the withdrawal is a constant and inflation never appears in the loop.

Data: ie_data.xls from http://shillerdata.com (Robert J. Shiller's series).
Free and public. Download it next to this file before running.

Bonds: an approximation, documented in bond_returns(). Read it before quoting
any number from this script.

The random seed is fixed. Run this and you get the same numbers I did.
"""

import json
import os
import statistics
import sys

import numpy as np
import xlrd

HORIZON_YEARS = 30
MONTHS = HORIZON_YEARS * 12
WITHDRAWAL_RATE = 0.04
N_SIMULATIONS = 10_000
BLOCK_SIZE = 12              # months per block in the block bootstrap
DURATION_10Y = 8.5           # approximate duration of a 10-year bond
SEED = 20260730              # fixed: same seed, same numbers

GROWING = 1.30               # recent >= 130% of old
FALLING = 0.70               # recent <= 70% of old


def load_shiller(path):
    """Read the Data sheet and return aligned monthly arrays."""
    sheet = xlrd.open_workbook(path).sheet_by_name("Data")

    cpi, real_total_return, rates = [], [], []
    for row in range(8, sheet.nrows):
        date = sheet.cell_value(row, 0)
        if not isinstance(date, float) or date < 1871:
            break
        values = [sheet.cell_value(row, c) for c in (4, 9, 6)]
        if any(not isinstance(v, float) or v == "" for v in values):
            break
        cpi.append(values[0])
        real_total_return.append(values[1])   # Real Total Return Price (stocks)
        rates.append(values[2] / 100)         # GS10 as a fraction

    return np.array(cpi), np.array(real_total_return), np.array(rates)


def stock_returns(real_total_return):
    """Monthly REAL stock returns, straight from the real total return index."""
    return real_total_return[1:] / real_total_return[:-1] - 1.0


def bond_returns(rates, cpi):
    """Monthly REAL return on a 10-year bond.

    THIS IS AN APPROXIMATION, and I want to be upfront about it. A bond's
    return has two parts: the coupon you collect, and the price change when
    market rates move. I model it as:

        nominal ~= rate/12  +  duration * (rate_today - rate_next_month)

    Dropping the second part would be worse: it would erase both the bond
    massacre of the 1970s and the bond party of the 1980s - and those are
    exactly the periods that decide whether the 4% rule holds.

    It is still not a real bond index. If you need one, swap this function.
    """
    coupon = rates[:-1] / 12.0
    price_change = DURATION_10Y * (rates[:-1] - rates[1:])
    nominal = coupon + price_change

    inflation = cpi[1:] / cpi[:-1] - 1.0
    return (1 + nominal) / (1 + inflation) - 1.0


def survives(returns):
    """Does the portfolio last 30 years while withdrawing 4% a year, real?

    Returns (survived, final_balance_as_multiple_of_starting_value).
    """
    balance = 1.0
    withdrawal = WITHDRAWAL_RATE / 12.0
    for r in returns:
        balance = balance * (1 + r) - withdrawal
        if balance <= 0:
            return False, 0.0
    return True, balance


def historical_test(monthly, start_dates):
    """Every real 30-year window, in the order the facts happened."""
    failures, results = [], []
    for i in range(len(monthly) - MONTHS + 1):
        ok, final = survives(monthly[i:i + MONTHS])
        results.append((start_dates[i], ok, final))
        if not ok:
            failures.append(start_dates[i])
    return results, failures


def monte_carlo(monthly, rng, blocks=False):
    """10,000 drawn retirements, with or without preserving local order."""
    finals = np.empty(N_SIMULATIONS)
    broke = 0

    for s in range(N_SIMULATIONS):
        if blocks:
            n_blocks = MONTHS // BLOCK_SIZE
            starts = rng.integers(0, len(monthly) - BLOCK_SIZE, n_blocks)
            seq = np.concatenate([monthly[i:i + BLOCK_SIZE] for i in starts])
        else:
            seq = monthly[rng.integers(0, len(monthly), MONTHS)]

        ok, final = survives(seq)
        finals[s] = final
        if not ok:
            broke += 1

    return broke / N_SIMULATIONS, finals


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "ie_data.xls"
    if not os.path.exists(path):
        sys.exit(f"ERROR: {path} not found. Download ie_data.xls from shillerdata.com")

    cpi, real_total_return, rates = load_shiller(path)
    stocks = stock_returns(real_total_return)
    bonds = bond_returns(rates, cpi)

    n = min(len(stocks), len(bonds))
    stocks, bonds = stocks[:n], bonds[:n]
    start_year = 1871 + np.arange(n) / 12.0

    portfolios = {
        "100% stocks": stocks,
        "60/40": 0.60 * stocks + 0.40 * bonds,
        "50/50": 0.50 * stocks + 0.50 * bonds,
    }

    rng = np.random.default_rng(SEED)
    out = {
        "months_of_history": int(n),
        "period": f"{start_year[0]:.2f} to {start_year[-1]:.2f}",
        "seed": SEED,
        "portfolios": {},
    }

    print(f"\nSeries: {n} months ({start_year[0]:.0f}-{start_year[-1]:.0f})")
    print(f"Rule:   withdraw {WITHDRAWAL_RATE:.0%} a year, real, for {HORIZON_YEARS} years\n")
    print(f"{'Portfolio':<13} {'Historical':>11} {'MC iid':>9} {'MC blocks':>11}")
    print("-" * 47)

    for name, monthly in portfolios.items():
        hist, failures = historical_test(monthly, start_year)
        rate_hist = len(failures) / len(hist)
        rate_iid, _ = monte_carlo(monthly, rng, blocks=False)
        rate_block, finals_block = monte_carlo(monthly, rng, blocks=True)

        print(f"{name:<13} {rate_hist:>10.1%} {rate_iid:>9.1%} {rate_block:>11.1%}")

        out["portfolios"][name] = {
            "historical_windows": len(hist),
            "historical_failures": len(failures),
            "historical_failure_rate": rate_hist,
            "mc_iid_failure_rate": rate_iid,
            "mc_block_failure_rate": rate_block,
            "failing_start_years": sorted({int(y) for y in failures}),
            "median_final_balance_historical": float(np.median([f for _, _, f in hist])),
            "worst_final_balance_historical": float(min(f for _, _, f in hist)),
            "mc_block_percentiles": {
                p: float(np.percentile(finals_block, p)) for p in (5, 25, 50, 75, 95)
            },
        }

    with open("results.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)

    print("\nRetirement start years that ran out of money (historical):")
    for name, d in out["portfolios"].items():
        years = d["failing_start_years"]
        print(f"  {name:<13} {years if years else 'none'}")

    print("\nresults.json written.")


if __name__ == "__main__":
    main()
