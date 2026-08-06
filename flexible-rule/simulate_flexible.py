#!/usr/bin/env python3
"""
simulate_flexible.py - Does a flexible withdrawal rule fix 1965, or just move
the pain around?

The artefact behind video 2 of Ten Thousand Runs.

Video 1 showed that the 4% rule broke in 1964-69 on a 60/40 portfolio. The
standard answer in personal finance is: "just be flexible - cut your spending
in the bad years." This script tests whether that is true, and what it costs.

The question this artefact answers is NOT "does the flexible rule fail less?".
Of course it fails less: if you are allowed to cut the withdrawal, the
portfolio never hits zero. The question is a different one:

    When a flexible rule "saves" a retirement, how much did the retiree
    actually get to live on? Did the failure disappear, or just change name?

So besides the failure rate, this script measures what nobody publishes:
  - TOTAL REAL INCOME over the 30 years (as a multiple of the original plan)
  - the DEEPEST CUT the retiree had to accept in a single year
  - HOW MANY YEARS they spent below 80% of what they planned to spend

Four rules tested:
  1. FIXED        - withdraw 4% of the starting balance, inflation-adjusted.
                    The rule from video 1.
  2. SKIP-THE-RAISE - same as fixed, but skip the inflation adjustment after a
                    year in which the portfolio fell (Bengen's own suggestion).
  3. GUARDRAILS   - simplified Guyton-Klinger: if the withdrawal rises above
                    4.8% of the current balance, cut it by 10%; if it drops
                    below 3.2%, raise it by 10%.
  4. PERCENTAGE   - withdraw 4% of the CURRENT balance every year. Cannot fail
                    by construction - it is the limiting case that exposes the
                    trade.

Data: ie_data.xls, http://shillerdata.com (Robert J. Shiller's series).
Bonds: the same documented approximation as video 1 (coupon income plus a
duration-based price change). It is not a real bond index - the same caveat
applies here.

The random seed is fixed. Run this and you get the same numbers I did.
"""

import json
import os
import sys

import numpy as np
import xlrd

HORIZON_YEARS = 30
MONTHS = HORIZON_YEARS * 12
WITHDRAWAL_RATE = 0.04
SEED = 20260731             # fixed seed: same seed, same numbers
DURATION_10Y = 8.5

# Guyton-Klinger guardrails (simplified)
GUARDRAIL_CEILING = 0.048   # withdrawal above this = cut
GUARDRAIL_FLOOR = 0.032     # withdrawal below this = raise
GUARDRAIL_STEP = 0.10       # size of the cut / raise

PAIN_FLOOR = 0.80           # a "lean year" = living on <80% of plan


def load_shiller(path):
    """Read the Data sheet and return aligned monthly arrays."""
    sheet = xlrd.open_workbook(path).sheet_by_name("Data")
    cpi, real_tr, rates = [], [], []
    for row in range(8, sheet.nrows):
        date = sheet.cell_value(row, 0)
        if not isinstance(date, float) or date < 1871:
            break
        values = [sheet.cell_value(row, c) for c in (4, 9, 6)]
        if any(not isinstance(v, float) or v == "" for v in values):
            break
        cpi.append(values[0])
        real_tr.append(values[1])
        rates.append(values[2] / 100)
    return np.array(cpi), np.array(real_tr), np.array(rates)


def stock_returns(real_tr):
    return real_tr[1:] / real_tr[:-1] - 1.0


def bond_returns(rates, cpi):
    coupon = rates[:-1] / 12.0
    change = rates[1:] - rates[:-1]
    price_gain = -DURATION_10Y * change
    nominal = coupon + price_gain
    inflation = cpi[1:] / cpi[:-1] - 1.0
    return (1 + nominal) / (1 + inflation) - 1.0


def simulate(returns, rule):
    """Run 30 years of one retirement under one of the four rules.

    Everything in REAL terms. The target withdrawal starts at 4% of the
    starting balance (= 1.0) and is revised ONCE A YEAR, never mid-year - a
    retiree does not re-plan the household budget every month.

    Returns a dict with: survived, final balance, total income (as a multiple
    of the original plan), worst year, and how many years were lean.
    """
    balance = 1.0
    annual_withdrawal = WITHDRAWAL_RATE   # real terms, off the original plan
    total_income = 0.0
    worst_year = 1.0
    lean_years = 0
    broke = False
    series = []                           # what they lived on EACH year, 1.0 = plan

    for year in range(HORIZON_YEARS):
        if not broke:
            # --- annual revision of the withdrawal, BEFORE the year starts ---
            if year > 0:
                if rule == "fixed":
                    pass                                   # already real: nothing changes
                elif rule == "skip_the_raise":
                    # in real terms, "skipping the inflation adjustment" means
                    # letting the withdrawal lose purchasing power. We
                    # approximate the effect of freezing the nominal payment
                    # for one year as a 3% real haircut.
                    if fell_last_year:
                        annual_withdrawal *= 0.97
                elif rule == "guardrails":
                    current_rate = annual_withdrawal / balance if balance > 0 else 99
                    if current_rate > GUARDRAIL_CEILING:
                        annual_withdrawal *= (1 - GUARDRAIL_STEP)
                    elif current_rate < GUARDRAIL_FLOOR:
                        annual_withdrawal *= (1 + GUARDRAIL_STEP)
                elif rule == "percentage":
                    annual_withdrawal = WITHDRAWAL_RATE * balance

            balance_at_year_start = balance
            monthly = annual_withdrawal / 12.0

            for m in range(12):
                i = year * 12 + m
                balance = balance * (1 + returns[i]) - monthly
                if balance <= 0:
                    balance = 0.0
                    broke = True
                    # the year was half-lived: count only what was actually paid
                    total_income += monthly * (m + 1)
                    break

            if not broke:
                total_income += annual_withdrawal
                fell_last_year = balance < balance_at_year_start

            lived = annual_withdrawal / WITHDRAWAL_RATE   # 1.0 = exactly as planned
            worst_year = min(worst_year, lived)
            if lived < PAIN_FLOOR:
                lean_years += 1
            series.append(float(lived))
        else:
            # portfolio at zero: no income for the rest of the horizon
            worst_year = 0.0
            lean_years += 1
            series.append(0.0)

    return {
        "survived": not broke,
        "final_balance": float(balance),
        # total income as a multiple of the plan (30 years x 4% = 1.2 of start)
        "total_income": float(total_income / (WITHDRAWAL_RATE * HORIZON_YEARS)),
        "worst_year": float(worst_year),
        "lean_years": int(lean_years),
        # year by year. NOTE: in the year the portfolio hits zero the retiree
        # still shows the full plan (they withdrew until the money ran out);
        # the zeros start the FOLLOWING year. Hence "broke in year N" =
        # first zero - 1.
        "series": series,
    }


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "ie_data.xls"
    if not os.path.exists(path):
        sys.exit(f"ERROR: could not find {path}. Download ie_data.xls from shillerdata.com")

    cpi, real_tr, rates = load_shiller(path)
    stocks = stock_returns(real_tr)
    bonds = bond_returns(rates, cpi)
    n = min(len(stocks), len(bonds))
    portfolio = 0.60 * stocks[:n] + 0.40 * bonds[:n]     # 60/40, same as video 1
    start_year = 1871 + np.arange(n) / 12.0

    rules = ["fixed", "skip_the_raise", "guardrails", "percentage"]
    out = {
        "months_of_history": int(n),
        "period": f"{start_year[0]:.2f} to {start_year[-1]:.2f}",
        "portfolio": "60/40",
        "seed": SEED,
        "rules": {},
        "window_1965": {},
        "cohort_1964_1969": {},
    }

    windows = range(n - MONTHS + 1)
    print(f"\nSeries: {n} months ({start_year[0]:.0f}-{start_year[-1]:.0f})")
    print(f"60/40 portfolio · {len(list(windows))} real 30-year retirements\n")
    print(f"{'Rule':<16} {'Failures':>9} {'Rate':>7} {'Med income':>12} "
          f"{'Worst yr':>9} {'Lean years':>11}")
    print("-" * 70)

    for rule in rules:
        results, failed_years = [], []
        for i in range(n - MONTHS + 1):
            r = simulate(portfolio[i:i + MONTHS], rule)
            results.append((start_year[i], r))
            if not r["survived"]:
                failed_years.append(int(start_year[i]))

        incomes = np.array([r["total_income"] for _, r in results])
        worsts = np.array([r["worst_year"] for _, r in results])
        leans = np.array([r["lean_years"] for _, r in results])
        rate = len(failed_years) / len(results)

        print(f"{rule:<16} {len(failed_years):>9} {rate:>6.1%} "
              f"{np.median(incomes):>11.2f}x {np.median(worsts):>8.2f} "
              f"{np.median(leans):>10.0f}")

        out["rules"][rule] = {
            "windows": len(results),
            "failures": len(failed_years),
            "failure_rate": float(rate),
            "start_years_that_failed": sorted(set(failed_years)),
            "total_income_median": float(np.median(incomes)),
            "total_income_p10": float(np.percentile(incomes, 10)),
            "worst_year_median": float(np.median(worsts)),
            "worst_year_p10": float(np.percentile(worsts, 10)),
            "lean_years_median": float(np.median(leans)),
            "lean_years_p90": float(np.percentile(leans, 90)),
        }

        # THE JANUARY 1965 RETIREMENT, on its own.
        # The cohort answers "what happened to the group"; it does not license
        # saying "the 1965 retiree". One person is one window - and the video
        # tells the story of ONE person, so that window has to exist in the
        # artefact.
        window = [(y, r) for y, r in results if abs(y - 1965.0) < 1e-6]
        if window:
            r65 = window[0][1]
            s = r65["series"]
            zeros = [i + 1 for i, v in enumerate(s) if v == 0.0]
            cuts = [i + 1 for i, v in enumerate(s) if v < 1.0]
            lean = [i + 1 for i, v in enumerate(s) if v < PAIN_FLOOR]
            out["window_1965"][rule] = {
                "survived": r65["survived"],
                "total_income": r65["total_income"],
                "worst_year": r65["worst_year"],
                "lean_years": r65["lean_years"],
                # the year the money ran out = last year paid - see note in simulate()
                "year_it_broke": (zeros[0] - 1) if zeros else None,
                "first_zero_year": zeros[0] if zeros else None,
                "first_cut": cuts[0] if cuts else None,
                "first_lean_year": lean[0] if lean else None,
                "series": [round(v, 4) for v in s],
            }

        # the cohort that broke in video 1: everyone who retired in 1964-1969
        cohort = [(y, r) for y, r in results if 1964 <= y < 1970]
        if cohort:
            ci = np.array([r["total_income"] for _, r in cohort])
            cw = np.array([r["worst_year"] for _, r in cohort])
            cl = np.array([r["lean_years"] for _, r in cohort])
            out["cohort_1964_1969"][rule] = {
                "retirements": len(cohort),
                "failures": sum(1 for _, r in cohort if not r["survived"]),
                "total_income_median": float(np.median(ci)),
                "total_income_worst": float(np.min(ci)),
                "worst_year_median": float(np.median(cw)),
                "worst_year_worst": float(np.min(cw)),
                "lean_years_median": float(np.median(cl)),
                "lean_years_max": int(np.max(cl)),
            }

    print("\n--- THE 1964-1969 COHORT (the one that broke in video 1) ---")
    print(f"{'Rule':<16} {'Failures':>8} {'Med income':>12} {'Worst yr':>9} {'Lean years':>11}")
    print("-" * 60)
    for rule in rules:
        c = out["cohort_1964_1969"].get(rule)
        if c:
            print(f"{rule:<16} {c['failures']:>8} {c['total_income_median']:>11.2f}x "
                  f"{c['worst_year_median']:>8.2f} {c['lean_years_median']:>10.0f}")

    print("\n--- THE JANUARY 1965 RETIREMENT (one person, one window) ---")
    print(f"{'Rule':<16} {'Income':>7} {'Worst yr':>9} {'Lean':>6} "
          f"{'Broke':>7} {'1st cut':>8} {'1st lean':>9}")
    print("-" * 70)
    for rule in rules:
        w = out["window_1965"].get(rule)
        if w:
            print(f"{rule:<16} {w['total_income']:>6.2f}x {w['worst_year']:>9.2f} "
                  f"{w['lean_years']:>6} {str(w['year_it_broke'] or '-'):>7} "
                  f"{str(w['first_cut'] or '-'):>8} "
                  f"{str(w['first_lean_year'] or '-'):>9}")

    with open("results.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print("\nresults.json written.")


if __name__ == "__main__":
    main()
