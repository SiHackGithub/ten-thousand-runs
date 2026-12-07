#!/usr/bin/env python3
"""
simulate_fire.py - The 4% rule was never tested at a FIRE horizon.

The artefact behind video 3 of Ten Thousand Runs.

Video 1 showed that the 4% rule failed 58 times across 1,485 real 30-year
retirements, and that EVERY failure started between 1964 and 1969. Video 2
showed that spending flexibly does not save 1965 - it only moves the pain.

This script asks the question that closes the three: what if the retirement
has to last 40, 45 or 50 years? Bengen calibrated the rule on 30 years, the
horizon of someone retiring at 65. Someone retiring at 40 needs the money to
last almost twice as long, and uses the same number.

Two measurements, on the SAME Shiller series and the SAME 60/40 portfolio:

  1. The failure rate of 4% at 30, 40, 45 and 50 years.
  2. The highest rate that, at each horizon, carries the SAME risk that 4%
     carries at 30 years - and the highest rate that never failed in any
     window.

The point is not "4% is wrong". It is that 4% carries a built-in horizon that
almost nobody quotes alongside it, and that horizon is about half of what an
early retiree needs.

Built-in check: at 30 years this script must reproduce video 1 exactly
(1,485 windows, 58 failures). If it does not, something is broken.

Data: ie_data.xls, http://shillerdata.com (Robert J. Shiller's series).
The portfolio, the spreadsheet reader and the withdrawal engine are the SAME
as video 2 (`../flexible-rule/simulate_flexible.py`). Bonds use the same
documented approximation (coupon income plus a duration-based price change) -
it is not a real bond index.

Usage:
    python simulate_fire.py ie_data.xls     # prints two tables, writes results.json
"""

import json
import os
import sys

import numpy as np
import xlrd

BASE_RATE = 0.04
HORIZONS = [30, 40, 45, 50]
SEED = 20260820
DURATION_10Y = 8.5
PAIN_FLOOR = 0.80

# rate sweep: 3.00% to 5.00% in steps of 0.05 points
RATES = [round(0.0300 + 0.0005 * i, 4) for i in range(41)]


def load_shiller(path):
    """Read the Data sheet and return aligned monthly arrays. Identical to video 2."""
    sheet = xlrd.open_workbook(path).sheet_by_name("Data")
    cpi, tr_real, rates = [], [], []
    for row in range(8, sheet.nrows):
        date = sheet.cell_value(row, 0)
        if not isinstance(date, float) or date < 1871:
            break
        values = [sheet.cell_value(row, c) for c in (4, 9, 6)]
        if any(not isinstance(v, float) or v == "" for v in values):
            break
        cpi.append(values[0])
        tr_real.append(values[1])
        rates.append(values[2] / 100)
    return np.array(cpi), np.array(tr_real), np.array(rates)


def stock_returns(tr_real):
    return tr_real[1:] / tr_real[:-1] - 1.0


def bond_returns(rates, cpi):
    coupon = rates[:-1] / 12.0
    change = rates[1:] - rates[:-1]
    price_gain = -DURATION_10Y * change
    nominal = coupon + price_gain
    inflation = cpi[1:] / cpi[:-1] - 1.0
    return (1 + nominal) / (1 + inflation) - 1.0


def simulate(returns, start, horizon, rate):
    """One retirement: fixed real withdrawal, reviewed once a year.

    Same engine as the `fixed` rule in video 2, with horizon and rate open.
    """
    balance = 1.0
    annual_withdrawal = rate
    total_income = 0.0
    lean_years = 0
    depleted = False
    year_it_broke = None

    for year in range(horizon):
        if depleted:
            lean_years += 1
            continue
        monthly = annual_withdrawal / 12.0
        for m in range(12):
            balance = balance * (1 + returns[start + year * 12 + m]) - monthly
            if balance <= 0:
                balance = 0.0
                depleted = True
                year_it_broke = year + 1
                total_income += monthly * (m + 1)
                break
        if not depleted:
            total_income += annual_withdrawal
        elif (monthly * 12) / rate < PAIN_FLOOR:
            lean_years += 1

    return {
        "survived": not depleted,
        "year_it_broke": year_it_broke,
        "total_income": float(total_income / (rate * horizon)),
        "years_without_money": int(lean_years),
    }


def sweep(portfolio, start_year, horizon, rate):
    """Run EVERY window of `horizon` years that fits in the series."""
    months = horizon * 12
    n = len(portfolio)
    windows = n - months + 1
    failures, failed_years, first_zero = 0, [], []
    for i in range(windows):
        r = simulate(portfolio, i, horizon, rate)
        if not r["survived"]:
            failures += 1
            failed_years.append(int(start_year[i]))
            first_zero.append(r["year_it_broke"])
    return {
        "windows": int(windows),
        "failures": int(failures),
        "failure_rate": failures / windows if windows else 0.0,
        "start_years_that_failed": sorted(set(failed_years)),
        "earliest_break_year": int(min(first_zero)) if first_zero else None,
    }


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "ie_data.xls"
    if not os.path.exists(path):
        sys.exit("ERROR: %s not found. Download ie_data.xls from shillerdata.com" % path)

    cpi, tr_real, rates = load_shiller(path)
    stocks = stock_returns(tr_real)
    bonds = bond_returns(rates, cpi)
    n = min(len(stocks), len(bonds))
    portfolio = 0.60 * stocks[:n] + 0.40 * bonds[:n]
    start_year = 1871 + np.arange(n) / 12.0

    print("\nSeries: %d months (%.0f-%.0f) · 60/40 portfolio" % (n, start_year[0], start_year[-1]))
    print("\n1. The 4% rule, stretched:\n")
    print("%-10s %9s %8s %8s %16s" % ("Horizon", "Windows", "Failures", "Rate", "Earliest break"))
    print("-" * 56)

    out = {
        "months_of_history": int(n),
        "period": "%.2f to %.2f" % (start_year[0], start_year[-1]),
        "portfolio": "60/40",
        "seed": SEED,
        "base_rate": BASE_RATE,
        "by_horizon": {},
        "equivalent_rate": {},
    }

    for h in HORIZONS:
        r = sweep(portfolio, start_year, h, BASE_RATE)
        out["by_horizon"][str(h)] = r
        print("%-10s %9d %8d %7.1f%% %16s" % (
            "%d years" % h, r["windows"], r["failures"], r["failure_rate"] * 100,
            "year %d" % r["earliest_break_year"] if r["earliest_break_year"] else "-"))

    # The safety reference is 4% itself at 30 years: it is what the rule
    # promises. The question is "how much can I withdraw over 45 years and
    # carry the SAME risk the 65-year-old retiree carries with 4%?"
    target = out["by_horizon"]["30"]["failure_rate"]
    print("\n2. The rate that carries, at each horizon, the same risk as 4%% at 30 years")
    print("   (target: failure rate <= %.2f%%)\n" % (target * 100))
    print("%-10s %16s %16s" % ("Horizon", "Same risk", "Never failed"))
    print("-" * 46)

    for h in HORIZONS:
        equivalent, never_failed = None, None
        for rate in sorted(RATES, reverse=True):
            r = sweep(portfolio, start_year, h, rate)
            if equivalent is None and r["failure_rate"] <= target:
                equivalent = rate
            if never_failed is None and r["failures"] == 0:
                never_failed = rate
            if equivalent is not None and never_failed is not None:
                break
        out["equivalent_rate"][str(h)] = {
            "same_risk_as_4pct_at_30y": equivalent,
            "rate_that_never_failed": never_failed,
            "target_failure_rate": target,
        }
        print("%-10s %15s %16s" % (
            "%d years" % h,
            "%.2f%%" % (equivalent * 100) if equivalent else "none",
            "%.2f%%" % (never_failed * 100) if never_failed else "none"))

    with open("results.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print("\nresults.json written.")


if __name__ == "__main__":
    main()
