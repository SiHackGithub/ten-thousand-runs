# Ten Thousand Runs — the code behind the videos

Every video on [Ten Thousand Runs](https://www.youtube.com/@tenthousandruns) starts
with a simulation that actually ran. This is that code.

The point of this repository is simple: **you should not have to take my word for
any number I put on screen.** Clone it, run it, get the same figures — the random
seeds are fixed. If you change an assumption and get a different answer, that is
the repository working as intended.

---

## What's here

| Folder | Video | What it measures |
|---|---|---|
| [`four-percent-rule/`](four-percent-rule/) | *The 4% Rule Didn't Break in 1929. It Broke in 1964.* | Whether the 4% retirement rule survives 150+ years of real market history |
| [`flexible-rule/`](flexible-rule/) | *Flexible Spending Fixes the 4% Rule. It Costs 20 of Your 30 Years.* | What three flexible withdrawal rules actually pay the retiree, not just whether they fail |
| [`fire-horizon/`](fire-horizon/) | *The 4% Rule Fails One Retirement in Five. If You Retire Early.* | What happens to the 4% rule when the retirement has to last 40, 45 or 50 years |

---

## Running it

**Requirements:** Python 3.10+

```bash
pip install -r requirements.txt
```

**Get the data.** The market series is Robert Shiller's, hosted free at
[shillerdata.com](https://shillerdata.com) — download `ie_data.xls` into the
folder you want to run. It is not committed here: it is his dataset, it gets
updated, and you should always pull the current version.

**Run:**

```bash
cd four-percent-rule
python simulate.py ie_data.xls     # prints the table, writes results.json
python charts.py                   # renders the charts used in the video
```

```bash
cd flexible-rule
python simulate_flexible.py ie_data.xls   # prints three tables, writes results.json
```

```bash
cd fire-horizon
python simulate_fire.py ie_data.xls       # prints two tables, writes results.json
```

`charts.py` needs Chrome installed — it renders HTML to PNG rather than pulling in
a plotting library.

---

## The method, in short

The 4% rule says you can withdraw 4% of your starting portfolio in year one,
adjust that amount for inflation every year after, and not run out of money over
a 30-year retirement.

The simulation tests it three ways, and **the disagreement between the three is
the interesting part**:

1. **Historical** — every real 30-year window since 1871, in the order events
   actually happened.
2. **Monte Carlo (iid)** — 10,000 retirements assembled by drawing individual
   months at random. This destroys sequence. Most retirement calculators do this.
3. **Monte Carlo (block)** — 10,000 retirements assembled from 12-month blocks,
   so a bad year stays a bad year instead of being scattered into noise.

Everything runs in real (inflation-adjusted) terms.

---

## The method — video 2, in short

Same data, same 60/40 portfolio, same 1,485 real 30-year retirements. The only
thing that changes is the withdrawal rule, and one thing gets added: the script
records **how much the retiree actually got to spend**, not only whether the
money lasted.

Four rules:

1. **Fixed** — 4% of the starting balance, inflation-adjusted. The rule from
   video 1.
2. **Skip the raise** — same, but skip the inflation adjustment after a down
   year. Bengen's own suggestion.
3. **Guardrails** — simplified Guyton-Klinger. Withdrawal above 4.8% of the
   current balance → cut 10%. Below 3.2% → raise 10%.
4. **Pure percentage** — 4% of the current balance every year. Cannot fail by
   construction, which is exactly why it is in here.

Three numbers per retirement: total real income across 30 years as a multiple of
the plan, the worst single year, and the count of years spent below 80% of plan.

**The finding:** all three flexible rules take the failure rate to zero, and on
average they pay *more* than the fixed rule. But the 1964-69 cohort — the
retirements the advice exists for — took a median 0.68× of plan under
guardrails, and the January 1965 retirement spent 20 of its 30 years below 80%
of plan. The shortfall did not disappear. It was rescheduled.

---

## The method — video 3, in short

Same data, same 60/40 portfolio, same withdrawal engine as the fixed rule in video
2. One thing changes: **how long the retirement has to last** — 30, 40, 45 and 50
years.

Built-in check: at 30 years the script must reproduce video 1 exactly. It does —
1,485 retirements, 58 failures.

Two tables:

1. **The 4% rule, stretched** — failure rate at each horizon: 3.9%, 10.7%, 15.8%,
   21.0%.
2. **The rate that carries the same risk** — at each horizon, the highest
   withdrawal rate (swept from 3.00% to 5.00% in 0.05-point steps) whose failure
   rate is no worse than 4% at 30 years: 4.00%, 3.60%, 3.50%, 3.40%. Plus the
   highest rate that never failed in any window.

**The finding:** the failure changes shape, not just size. At 30 years every
failure starts in one narrow window, 1964-69. At 50 years, 32 different start
years fail, spread across the whole century. And no retirement at any horizon
breaks before year 24 — the warning comes late.

---

## Caveats I want to be upfront about

**Bond returns are approximated.** I model a 10-year bond as coupon income plus a
duration-based price change (see `bond_returns()` in `simulate.py`). It captures
the 1970s and the 1980s — the periods that decide this question — but it is not a
real bond index. Swap the function if you need one.

**A failure rate is a choice, not a fact.** For 100% stocks this code produces
2.1%, 4.0% and 10.5% depending only on how history is shuffled. All three are
defensible. Anyone quoting a single number without telling you how they resampled
is showing you a decision dressed as a measurement — including me, which is why
all three are printed.

**"Skip the raise" is modelled, not literal** (video 2). Freezing a nominal
payment for a year is approximated as a 3% real haircut. It is one line in
`simulate_flexible.py` — if you think that is wrong, change it and tell me what
you get.

**The 1,485 windows overlap**, so they are not independent samples. That is a
real limitation of every study using this method, including this one. It gets
much worse at long horizons (video 3): 154 years of data hold only three
non-overlapping 50-year periods. I would defend the direction of the 50-year
result; I would not defend the precision of 21.0%.

**Past returns are not a forecast.** 150 years of US market history is one
sequence from one country that happened to win. That is a real limitation of this
entire genre of analysis, not just of this repository.

---

## About the channel

Ten Thousand Runs uses an **AI-generated voice**. The narration is synthetic.
The analysis, the code and the data are not. Nobody appears on camera — there is
no presenter, synthetic or otherwise.

Educational content only. Nothing here is investment advice.

---

## License

MIT — see [LICENSE](LICENSE). Use the code however you like. The Shiller dataset
is not mine to license; get it from the source.
