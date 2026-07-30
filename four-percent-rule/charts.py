#!/usr/bin/env python3
"""
charts.py - Turns the simulation output into the two charts used in the video.

  1. fan.png    - 500 of the 10,000 paths, showing how many hit zero. The
                  iconic Monte Carlo visual, and the proof the run happened.
  2. years.png  - which retirement START years failed. This is the chart that
                  carries the surprise: it was not 1929.

Rendered as HTML -> PNG through headless Chrome, so there is no plotting library
to install and the output matches the video exactly.

Run simulate.py first.
"""

import json
import os
import pathlib
import subprocess
import sys

import numpy as np

from simulate import (
    BLOCK_SIZE, MONTHS, SEED, WITHDRAWAL_RATE,
    bond_returns, load_shiller, stock_returns,
)

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]

N_LINES = 500            # paths drawn (out of the 10,000 simulated)
WIDTH, HEIGHT = 1600, 900

BG = "#111111"
TEXT = "#F0ECE5"
MUTED = "#888880"
FAINT = "#505048"
BORDER = "#282826"
ALERT = "#E85D26"        # reserved for failure, and only failure

CSS = f"""
:root {{ color-scheme: dark; }}
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{
  width:{WIDTH}px; height:{HEIGHT}px; background:{BG}; color:{TEXT};
  font-family:'Inter','Segoe UI',system-ui,sans-serif; padding:56px 64px;
  display:flex; flex-direction:column;
}}
h1 {{ font-size:44px; font-weight:700; letter-spacing:-.02em; }}
h1 em {{ font-style:normal; color:{ALERT}; }}
.sub {{ font-size:20px; color:{MUTED}; margin-top:10px; }}
.wrap {{ flex:1; margin-top:28px; position:relative; }}
svg {{ width:100%; height:100%; overflow:visible; }}
.axis {{ stroke:{BORDER}; stroke-width:1.5; }}
.tick {{ fill:{MUTED}; font-size:16px; }}
.foot {{ font-size:16px; color:{FAINT}; margin-top:14px; }}
.foot b {{ color:{MUTED}; font-weight:600; }}
.badge {{
  position:absolute; right:0; top:6px; background:#1A1A18;
  border:1px solid {BORDER}; border-radius:4px; padding:16px 22px; text-align:right;
}}
.badge .n {{ font-size:52px; font-weight:700; color:{ALERT}; line-height:1; }}
.badge .l {{ font-size:15px; color:{MUTED}; margin-top:7px; }}
"""


def find_chrome():
    for c in CHROME_CANDIDATES:
        if os.path.exists(c):
            return c
    sys.exit("ERROR: Chrome not found. Add your path to CHROME_CANDIDATES.")


def footer(text):
    return (f'<div class="foot">{text} &nbsp;&middot;&nbsp; '
            f'<b>Source:</b> Robert Shiller, Yale (1871-2025) &nbsp;&middot;&nbsp; '
            f'<b>Method:</b> 4% of initial, inflation-adjusted, 30 years</div>')


def save_png(html, name):
    page = pathlib.Path(f"_{name}.html")
    page.write_text(f"<!doctype html><meta charset=utf-8><style>{CSS}</style>{html}",
                    encoding="utf-8")
    subprocess.run([
        find_chrome(), "--headless", "--disable-gpu", "--hide-scrollbars",
        f"--window-size={WIDTH},{HEIGHT}",
        f"--screenshot={os.path.abspath(name + '.png')}",
        str(page.absolute()),
    ], check=True, capture_output=True)
    page.unlink()
    print(f"  {name}.png")


def fan(monthly, rng, failure_rate):
    """500 real paths, block bootstrap - the honest resampling.

    The number on the badge comes from the FULL run (10,000 sims, read from
    results.json), not from the 500 drawn here. They differ slightly, and
    showing the sample's number would hand an attentive viewer a real
    inconsistency to point at.
    """
    paths, broke = [], 0
    for _ in range(N_LINES):
        n_blocks = MONTHS // BLOCK_SIZE
        starts = rng.integers(0, len(monthly) - BLOCK_SIZE, n_blocks)
        seq = np.concatenate([monthly[i:i + BLOCK_SIZE] for i in starts])

        balance, line = 1.0, [1.0]
        for r in seq:
            balance = max(0.0, balance * (1 + r) - WITHDRAWAL_RATE / 12.0)
            line.append(balance)
        if balance <= 0:
            broke += 1
        paths.append(line)

    top = np.percentile([max(p) for p in paths], 92)

    def px_x(i):
        return i / MONTHS * 1440

    def px_y(v):
        return 540 - min(v, top) / top * 540

    lines = []
    for p in paths:
        pts = " ".join(f"{px_x(i):.1f},{px_y(v):.1f}" for i, v in enumerate(p))
        died = p[-1] <= 0
        color, op = (ALERT, .60) if died else (MUTED, .11)
        lines.append(f'<polyline points="{pts}" fill="none" stroke="{color}" '
                     f'stroke-width="{1.6 if died else 1}" opacity="{op}"/>')

    ticks = "".join(
        f'<text class="tick" x="{px_x(y * 12):.0f}" y="570" text-anchor="middle">{y}</text>'
        for y in (0, 5, 10, 15, 20, 25, 30))

    return f"""
<h1>10,000 retirements, <em>150 years of real market data</em></h1>
<div class="sub">Each line is one 30-year retirement withdrawing 4% a year. Orange lines ran out of money.</div>
<div class="wrap">
  <div class="badge"><div class="n">{failure_rate:.1%}</div><div class="l">ran out</div></div>
  <svg viewBox="0 0 1440 600">
    {"".join(lines)}
    <line class="axis" x1="0" y1="540" x2="1440" y2="540"/>
    {ticks}
    <text class="tick" x="720" y="596" text-anchor="middle">YEARS INTO RETIREMENT</text>
  </svg>
</div>
{footer("100% stocks &middot; block bootstrap (12-month blocks)")}
"""


def years(data):
    """Which start years failed - the surprise of the video."""
    failures = set(data["portfolios"]["60/40"]["failing_start_years"])
    first, last = 1871, 1996          # last start year with a full 30 years
    width = 1440 / (last - first + 1)

    bars = []
    for year in range(first, last + 1):
        x = (year - first) * width
        failed = year in failures
        color = ALERT if failed else "#2E2E2A"
        h = 300 if failed else 44
        bars.append(f'<rect x="{x:.1f}" y="{380 - h}" width="{width - .6:.1f}" '
                    f'height="{h}" fill="{color}" rx="1"/>')

    ticks = "".join(
        f'<text class="tick" x="{(y - first) * width:.0f}" y="416" text-anchor="middle">{y}</text>'
        for y in range(1880, 2000, 20))

    span = f"{min(failures)}\u2013{max(failures)}"
    return f"""
<h1>The 4% rule didn't break in <em>1929</em>. It broke in <em>{span}</em>.</h1>
<div class="sub">Every retirement start year since 1871. Orange = the portfolio hit zero before year 30.</div>
<div class="wrap">
  <div class="badge"><div class="n">{len(failures)}</div><div class="l">start years failed</div></div>
  <svg viewBox="0 0 1440 440">
    {"".join(bars)}
    <line class="axis" x1="0" y1="380" x2="1440" y2="380"/>
    {ticks}
    <text class="tick" x="720" y="440" text-anchor="middle">RETIREMENT START YEAR</text>
  </svg>
</div>
{footer("60/40 portfolio &middot; actual historical sequences")}
"""


def main():
    if not os.path.exists("results.json"):
        sys.exit("ERROR: run simulate.py first.")
    data = json.load(open("results.json", encoding="utf-8"))

    cpi, real_total_return, rates = load_shiller("ie_data.xls")
    stocks, bonds = stock_returns(real_total_return), bond_returns(rates, cpi)
    n = min(len(stocks), len(bonds))

    rate = data["portfolios"]["100% stocks"]["mc_block_failure_rate"]

    print("Rendering:")
    save_png(fan(stocks[:n], np.random.default_rng(SEED), rate), "fan")
    save_png(years(data), "years")


if __name__ == "__main__":
    main()
