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
| [`four-percent-rule/`](four-percent-rule/) | *The 4% Rule Didn't Break in 1929. It Broke in 1965.* | Whether the 4% retirement rule survives 150+ years of real market history |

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

**Past returns are not a forecast.** 150 years of US market history is one
sequence from one country that happened to win. That is a real limitation of this
entire genre of analysis, not just of this repository.

---

## About the channel

Ten Thousand Runs uses an **AI-generated presenter** — the voice and face are
synthetic. The analysis, the code and the data are not.

Educational content only. Nothing here is investment advice.

---

## License

MIT — see [LICENSE](LICENSE). Use the code however you like. The Shiller dataset
is not mine to license; get it from the source.
